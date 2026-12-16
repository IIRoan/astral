"""Exercise the image's first login in a temporary home without a live desktop."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from desktop.noctalia.solace import layout


ROOT = Path(__file__).resolve().parents[1]
USR = ROOT / "mkosi.extra/usr"
HELPERS = USR / "libexec/astral"
DESKTOP = ROOT / "desktop/noctalia"


def script(path, body):
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(0o755)
    return path


class InitialSetupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.config = self.home / ".config"
        self.share = self.home / "share"
        self.plugin = self.home / ".local/share/noctalia/plugins/astral"
        self.share.mkdir()
        (self.share / "dotfiles").symlink_to(USR / "share/astral/dotfiles")
        shutil.copytree(DESKTOP / "solace", self.share / "noctalia")
        (self.share / "noctalia/astral").symlink_to(DESKTOP / "astral")
        self.env = {"HOME": str(self.home), "PATH": f"{self.home}:/usr/bin:/bin"}
        self.init = (HELPERS / "chezmoi-init").read_text().replace("/usr/share/astral", str(self.share))
        script(self.home / "chezmoi", 'echo apply >> "$HOME/calls"')

    def run_init(self):
        subprocess.run(["bash", "-c", self.init], env=self.env, check=True, capture_output=True)

    def test_clean_home_and_subsequent_login(self):
        self.run_init()
        niri = self.config / "niri/config.kdl"
        self.assertIn('include optional=true "solace.kdl"', niri.read_text())
        self.assertTrue((niri.parent / "solace.kdl").is_file())
        profile = self.config / "noctalia/solace.toml"
        settings = tomllib.loads(profile.read_text())
        plugin = tomllib.loads((self.plugin / "plugin.toml").read_text())
        self.assertEqual(settings["plugins"]["enabled"], [plugin["id"]])
        self.assertEqual(settings["include"]["files"], ["/usr/share/astral/noctalia/focus.toml"])
        self.assertEqual(settings["theme"]["custom_palette"], "Solace")
        self.assertTrue((profile.parent / "palettes/Solace.json").is_file())
        self.assertFalse(settings["shell"]["setup_wizard_enabled"])
        self.assertTrue(settings["wallpaper"]["default"]["path"].endswith("/wallpaper-ruins.jpg"))
        niri.write_text("// my own config\n")
        profile.unlink()
        self.run_init()
        self.assertEqual((self.home / "calls").read_text(), "apply\n")
        self.assertFalse(profile.exists())
        self.assertEqual(niri.read_text(), "// my own config\n")

    def test_existing_settings_do_not_get_new_profile(self):
        state = self.home / ".local/state/noctalia/settings.toml"
        state.parent.mkdir(parents=True)
        state.write_text('[plugins]\nenabled = ["my/plugin"]\n')
        self.run_init()
        self.assertIn("my/plugin", state.read_text())
        self.assertFalse(self.plugin.exists())
        self.assertFalse((self.config / "noctalia/solace.toml").exists())
        self.assertFalse((self.config / "niri/solace.kdl").exists())

    def test_existing_plugin_link_including_missing_target_is_respected(self):
        self.plugin.parent.mkdir(parents=True)
        self.plugin.symlink_to(self.home / "my-project")
        self.run_init()
        self.assertEqual(self.plugin.readlink(), self.home / "my-project")
        self.assertFalse((self.config / "noctalia/solace.toml").exists())

    def test_shell_starts_even_when_niri_query_fails(self):
        self.run_init()
        script(self.home / "niri", 'touch "$HOME/queried"; exit 1')
        shell = script(self.home / "shell", 'echo started')
        wrapper = (HELPERS / "start-noctalia").read_text().replace("/usr/share/astral", str(self.share))
        wrapper = wrapper.replace("/usr/bin/noctalia", str(shell))
        result = subprocess.run(["bash", "-c", wrapper], env=self.env, text=True,
                                capture_output=True, check=True)
        self.assertTrue((self.home / "queried").exists())
        self.assertEqual(result.stdout.strip(), "started")

    def test_frame_uses_niri_and_falls_back_to_stock(self):
        frame = self.home / "frame"
        frame.mkdir()
        (frame / "assets/fonts").mkdir(parents=True)
        (frame / "assets/fonts/tabler.ttf").touch()
        (frame / "assets/fonts/tabler.json").touch()
        (frame / "assets/noctalia.svg").touch()
        paper = frame / "assets/wallpaper-ruins.jpg"
        paper.touch()
        for directory in (self.home, frame):
            script(directory / "noctalia-greeter", """
case "$1" in
    sessions) echo Niri;;
    --version) echo "noctalia-greeter $version";;
    *) echo "$0 $*";;
esac
""")
        script(self.home / "logger", "exit 0")
        guard = (HELPERS / "noctalia-greeter-guard").read_text()
        guard = guard.replace("/usr/bin/noctalia-greeter", str(self.home / "noctalia-greeter"))
        guard = guard.replace("/usr/libexec/astral/frame", str(frame))

        def launch(version="1.7.3"):
            return subprocess.check_output(["sh", "-c", guard, "guard", "--session", "Niri"],
                                           env=dict(self.env, version=version), text=True)

        stock = f"{self.home}/noctalia-greeter --session Niri\n"
        self.assertEqual(launch(), f"{frame}/noctalia-greeter --session Niri\n")
        self.assertEqual(launch("1.8.0"), stock)
        paper.unlink()
        self.assertEqual(launch(), stock)
        paper.touch()
        script(frame / "noctalia-greeter", 'if [ "$1" = sessions ]; then echo Niri; else exit 2; fi')
        self.assertEqual(launch(), stock)


class FrameLayoutTests(unittest.TestCase):
    def test_each_enabled_display_has_its_own_widgets(self):
        outputs = {"HDMI-A-1": {"logical": None},
                   "eDP-1": {"logical": {"width": 1280, "height": 800}},
                   "DP-7": {"logical": {"width": 1920, "height": 1080}}}
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            paper = home / "ruins.jpg"
            paper.write_bytes(b"test")
            with patch.dict(os.environ, {"HOME": tmp}, clear=True), \
                    patch.object(layout, "PAPER", paper), \
                    patch.object(layout, "LOGO", ROOT / "assets/logos/logo-astral.svg"), \
                    patch.object(subprocess, "check_output", return_value=json.dumps(outputs)):
                layout.main()
                config = home / ".config/noctalia/zz-astral-frame.toml"
                data = tomllib.loads(config.read_text())
                wallpaper = Path(data["lockscreen"]["wallpaper"])
                self.assertEqual(wallpaper.stat().st_mode & 0o777, 0o600)
                svg = layout.artwork("A&B", home / "absent")
                ElementTree.fromstring(svg)
                self.assertIn("A&amp;B", svg)
                self.assertNotIn("{{", svg)
                widgets = data["lockscreen_widgets"]
                self.assertEqual(len(widgets["widget_order"]), 6)
                self.assertEqual(set(widgets["widget_order"]), set(widgets["widget"]))
                self.assertEqual({w["output"] for w in widgets["widget"].values()}, {"eDP-1", "DP-7"})
                login = widgets["widget"]["lockscreen-login-box@eDP-1"]
                self.assertEqual(login["type"], "login_box")
                self.assertLess(login["box_width"], 400)
                config.write_text("# User-managed\n")
                layout.main()
                self.assertEqual(config.read_text(), "# User-managed\n")

    def test_unusable_layout_keeps_native_lock(self):
        for outputs in ({}, {"DP-1": {"logical": {"width": 1080, "height": 1920}}},
                        {'DP-"': {"logical": {"width": 1920, "height": 1080}}}):
            self.assertEqual(layout.layout(outputs, "/image.svg"), "")
