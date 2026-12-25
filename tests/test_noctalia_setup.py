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

from desktop.noctalia.solace import defaults, layout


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
        self.profile = self.config / "astral/desktop"
        self.share = self.home / "share"
        self.plugin = self.home / ".local/share/astral/desktop/noctalia/plugins/astral"
        shutil.copytree(DESKTOP / "solace", self.share / "noctalia")
        (self.share / "noctalia/astral").symlink_to(DESKTOP / "astral")
        self.env = {"HOME": str(self.home), "PATH": f"{self.home}:/usr/bin:/bin"}
        self.init = (HELPERS / "desktop-profile").read_text().replace("/usr/share/astral", str(self.share))

    def run_init(self, **env):
        return subprocess.run(["bash", "-c", self.init], env=dict(self.env, **env),
                              check=True, capture_output=True)

    def test_application_defaults_follow_the_solace_palette(self):
        palette = json.loads((self.share / "noctalia/Solace.json").read_text())["dark"]
        foot = defaults.foot_config(palette)
        self.assertIn("background=" + palette["terminal"]["background"][1:], foot)
        self.assertIn("regular1=" + palette["terminal"]["normal"]["red"][1:], foot)
        for version in (3, 4):
            css = defaults.gtk_css(palette, version)
            self.assertIn("@define-color window_bg_color " + palette["surface"] + ";", css)
            self.assertIn("@define-color accent_bg_color " + palette["primary"] + ";", css)

    @unittest.skipUnless(shutil.which("glib-compile-schemas") and shutil.which("gsettings")
                         and Path("/usr/share/glib-2.0/schemas/org.gnome.desktop.interface.gschema.xml").exists(),
                         "requires the desktop image's GLib schemas")
    def test_dark_preference_is_scoped_and_user_settings_win(self):
        defaults.build(self.share)
        ordinary = dict(self.env, GSETTINGS_BACKEND="keyfile", XDG_DATA_DIRS="/usr/share")
        astral = dict(ordinary, XDG_DATA_DIRS=f"{self.share}/share:/usr/share")

        def setting(env, operation, *args):
            return subprocess.check_output(["gsettings", operation, "org.gnome.desktop.interface", *args],
                                           env=env, text=True).strip()

        self.assertEqual(setting(astral, "get", "color-scheme"), "'prefer-dark'")
        self.assertEqual(setting(astral, "get", "gtk-theme"), "'Solace'")
        self.assertNotEqual(setting(ordinary, "get", "gtk-theme"), "'Solace'")
        setting(ordinary, "set", "color-scheme", "'prefer-light'")
        setting(ordinary, "set", "gtk-theme", "'Custom'")
        self.assertEqual(setting(astral, "get", "color-scheme"), "'prefer-light'")
        self.assertEqual(setting(astral, "get", "gtk-theme"), "'Custom'")

    def test_isolated_profile_on_clean_home(self):
        self.run_init()
        self.assertFalse((self.config / "niri").exists())
        self.assertFalse((self.config / "noctalia").exists())
        niri = self.profile / "niri/config.kdl"
        self.assertIn('ASTRAL_SESSION "1"', niri.read_text())
        self.assertIn('include optional=true "local.kdl"', niri.read_text())
        profile = self.profile / "noctalia/config.toml"
        settings = tomllib.loads(profile.read_text())
        plugin = tomllib.loads((self.plugin / "plugin.toml").read_text())
        self.assertEqual(settings["plugins"]["enabled"], [plugin["id"]])
        self.assertEqual(settings["include"]["files"], ["/usr/share/astral/noctalia/focus.toml"])
        self.assertTrue((profile.parent / "palettes/Solace.json").is_file())
        self.assertEqual(settings["theme"]["custom_palette"], "Solace")
        self.assertFalse(settings["theme"]["sync_color_scheme"])
        self.assertFalse(settings["theme"]["templates"]["enable_builtin_templates"])
        self.assertFalse(settings["theme"]["templates"]["enable_community_templates"])
        self.assertNotIn("user", settings["theme"]["templates"])
        self.assertFalse(settings["shell"]["setup_wizard_enabled"])
        self.assertTrue(settings["wallpaper"]["default"]["path"].endswith("/wallpaper-ruins.jpg"))

    def test_clean_sessions_delegate_only_the_lid_switch(self):
        self.run_init()
        for entry in (self.profile / "niri/config.kdl", USR / "share/factory/etc/niri/config.kdl"):
            self.assertIn('include "/usr/share/astral/dotfiles/system/niri/astral.kdl"', entry.read_text())
        niri = USR / "share/astral/dotfiles/system/niri"
        self.assertIn('include "includes/noctalia-base.kdl"', (niri / "astral.kdl").read_text())
        config = (niri / "includes/noctalia-base.kdl").read_text()
        self.assertIn('spawn-at-startup "systemctl" "--user" "start" "astral-lid.service"', config)
        self.assertIn('lid-close { spawn "/usr/libexec/astral/lid-close"; }', config)
        self.assertIn('lid-open { spawn "niri" "msg" "action" "power-on-monitors"; }', config)
        service = (USR / "lib/systemd/user/astral-lid.service").read_text()
        self.assertIn("PartOf=graphical-session.target", service)
        self.assertIn("--what=handle-lid-switch ", service)

    def test_lid_close_locks_and_only_blanks_an_undocked_closed_laptop(self):
        script(self.home / "noctalia", 'echo "$*" >&2')
        script(self.home / "sleep", "exit 0")
        script(self.home / "busctl", 'echo "$LID"')
        script(self.home / "niri", """
if [ "$*" = "msg -j outputs" ]; then
    echo "$OUTPUTS"
else
    echo "$*"
fi
""")
        for lid, modes, blank in [
            ("b true", {"eDP-2": 0}, True),
            ("b true", {"LVDS-1": 1, "HDMI-A-1": None}, True),
            ("b false", {"eDP-1": 0}, False),
            ("b true", {"eDP-1": 0, "DP-1": 0}, False),
            ("b true", {"eDP-1": None, "DP-1": 0}, False),
            ("b true", {}, False),
            ("", {"eDP-1": 0}, False),
        ]:
            with self.subTest(lid=lid, modes=modes):
                outputs = {k: {"name": k, "current_mode": v} for k, v in modes.items()}
                env = dict(self.env, LID=lid, OUTPUTS=json.dumps(outputs))
                calls = subprocess.check_output([HELPERS / "lid-close"], env=env, text=True, stderr=subprocess.STDOUT)
                expected = ["msg session lock"]
                if blank:
                    expected.append("msg action power-off-monitors")
                self.assertEqual(calls.splitlines(), expected)

    def test_lid_close_waits_for_a_restarting_shell(self):
        script(self.home / "noctalia", """
echo x >> "$HOME/tries"
echo "$REPLY"
[ "$(wc -l < "$HOME/tries")" -ge "$READY" ]
""")
        for name in ("sleep", "niri", "busctl"):
            script(self.home / name, "exit 0")
        for ready, reply, tries, failed in ((3, "", 3, False), (99, "", 5, True),
                                            (99, "error: lock screen disabled", 1, False)):
            with self.subTest(ready=ready, reply=reply):
                (self.home / "tries").unlink(missing_ok=True)
                result = subprocess.run([HELPERS / "lid-close"], env=dict(self.env, READY=str(ready), REPLY=reply),
                                        capture_output=True, text=True)
                self.assertEqual("could not lock" in result.stderr, failed)
                self.assertEqual(len((self.home / "tries").read_text().splitlines()), tries)

    def test_shell_defaults_follow_image_updates_without_replacing_saved_choices(self):
        self.run_init()
        profile = self.profile / "noctalia/config.toml"
        settings = tomllib.loads(profile.read_text())
        shell = settings["shell"]
        self.assertEqual(shell["launcher"]["layout"], "simple")
        self.assertFalse(shell["launcher"]["categories"])
        self.assertTrue(shell["niri_overview_type_to_launch_enabled"])
        self.assertFalse(shell["panel"]["borders"])
        self.assertFalse(shell["panel"]["shadow"])
        self.assertNotIn("pinned", shell["launcher"])
        self.assertNotIn("location", settings)

        saved = self.home / ".local/state/astral/desktop/noctalia/settings.toml"
        override = '[shell.launcher]\nlayout = "full"\n'
        saved.write_text(override)
        source = self.share / "noctalia/solace.toml"
        source.write_text(source.read_text().replace("width = 760", "width = 700"))
        self.run_init()
        self.assertEqual(tomllib.loads(profile.read_text())["shell"]["launcher"]["width"], 700)
        self.assertEqual(saved.read_text(), override)

    def test_switching_preserves_all_existing_files_with_or_without_old_stamp(self):
        files = [".config/niri/config.kdl", ".config/niri/local.kdl", ".config/noctalia/config.toml",
                 ".config/noctalia/palettes/Solace.json", ".config/gtk-3.0/settings.ini",
                 ".config/gtk-4.0/gtk.css", ".config/foot/foot.ini", ".config/qt6ct/qt6ct.conf",
                 ".config/kdeglobals", ".config/dconf/user", ".local/state/noctalia/settings.toml"]
        for file in files:
            path = self.home / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(file)
        previous = self.home / ".local/share/noctalia/plugins/astral"
        previous.parent.mkdir(parents=True)
        previous.symlink_to(self.home / "old-checkout")
        self.run_init()
        self.assertTrue(self.plugin.is_dir())
        stamp = self.config / "astral/chezmoi/applied"
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.touch()
        self.run_init()
        for file in files:
            self.assertEqual((self.home / file).read_text(), file)
        self.assertEqual(previous.readlink(), self.home / "old-checkout")
        self.assertEqual(list(self.home.rglob("*.pre-astral*")), [])

    def test_preserves_local_overrides_and_does_not_follow_redirected_profile_dirs(self):
        self.run_init()
        niri = self.profile / "niri/config.kdl"
        niri.unlink()
        niri.write_text("// my own config\n")
        self.plugin.unlink()
        self.plugin.symlink_to(self.home / "my-project")
        self.run_init()
        self.assertEqual(self.plugin.readlink(), self.home / "my-project")
        self.assertEqual(niri.read_text(), "// my own config\n")
        other = self.home / "other"
        other.mkdir()
        (other / "astral").symlink_to(self.config)
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_init(XDG_CONFIG_HOME=str(other))
        self.assertFalse((self.config / "desktop").exists())

    def test_private_paths_for_custom_xdg_and_unavailable_monitors(self):
        env = dict(XDG_CONFIG_HOME=str(self.home / "prefs"), XDG_DATA_HOME=str(self.home / "apps"),
                   XDG_STATE_HOME=str(self.home / "state"))
        self.run_init(**env)
        self.assertTrue((self.home / "prefs/astral/desktop/niri/config.kdl").is_file())
        self.assertTrue((self.home / "apps/astral/desktop/noctalia/plugins/astral").is_dir())
        script(self.home / "niri", 'touch "$HOME/queried"; exit 1')
        shell = script(self.home / "shell", 'echo "$NOCTALIA_CONFIG_HOME|$NOCTALIA_DATA_HOME|$NOCTALIA_STATE_HOME|$XDG_CONFIG_HOME"')
        wrapper = (HELPERS / "start-noctalia").read_text().replace("/usr/share/astral", str(self.share))
        wrapper = wrapper.replace("/usr/bin/noctalia", str(shell))

        def launch(**options):
            return subprocess.run(["bash", "-c", wrapper], env=dict(self.env, **env, **options),
                                  capture_output=True, text=True, check=True).stdout.strip()

        self.assertEqual(launch(), "|||" + env["XDG_CONFIG_HOME"])
        self.assertFalse((self.home / "queried").exists())
        self.assertEqual(launch(ASTRAL_SESSION="1"), "|".join(
            [str(self.home / folder / "astral/desktop") for folder in ("prefs", "apps", "state")]
            + [env["XDG_CONFIG_HOME"]]))
        self.assertTrue((self.home / "queried").exists())

    def test_shell_restarts_after_a_crash_and_locks_again(self):
        # The third start stays up. Each start and lock request leaves a line.
        shell = script(self.home / "shell", """
echo start >> "$HOME/calls"
[ "$(grep -c start "$HOME/calls")" -ge 3 ] || exit "$CODE"
while [ "$LOCKED" = yes ] && ! grep -q lock "$HOME/calls"; do /usr/bin/sleep .01; done
""")
        script(self.home / "noctalia", 'echo "$*" >> "$HOME/calls"')
        script(self.home / "loginctl", 'echo "$LOCKED"')
        script(self.home / "niri", 'exit "$GONE"')
        script(self.home / "sleep", "exit 0")
        wrapper = (HELPERS / "start-noctalia").read_text().replace("/usr/bin/noctalia", str(shell))
        for code, gone, locked, starts in (("139", "0", "no", 3), ("139", "0", "yes", 3),
                                           ("143", "0", "no", 1), ("1", "1", "no", 1)):
            with self.subTest(code=code, gone=gone, locked=locked):
                (self.home / "calls").unlink(missing_ok=True)
                subprocess.run(["bash", "-c", wrapper], timeout=10, check=True, capture_output=True,
                               env=dict(self.env, CODE=code, GONE=gone, LOCKED=locked))
                calls = (self.home / "calls").read_text().splitlines()
                self.assertEqual(calls.count("start"), starts)
                self.assertEqual("msg session lock" in calls, locked == "yes")

    def test_login_starts_only_the_selected_unit_and_leaves_other_sessions_alone(self):
        script(self.home / "systemctl", """
echo "$*" >> "$HOME/calls"
case "$2" in
    is-active) exit "$inactive";;
    --wait) test "$XDG_SESSION_DESKTOP" = astral && test "$XDG_CURRENT_DESKTOP" = niri;;
esac
""")
        calls = self.home / "calls"
        launcher = [HELPERS / "session", "--login"]
        result = subprocess.run(launcher, env=dict(self.env, inactive="0"), capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(calls.read_text().splitlines()), 1)
        script(self.home / "dbus-update-activation-environment", """
echo "$*" >> "$HOME/dbus"
echo "$XDG_DATA_DIRS|$XDG_CONFIG_DIRS" >> "$HOME/search-paths"
""")
        env = dict(self.env, inactive="1", QT_IM_MODULE="fcitx", GTK_IM_MODULE="",
                   XDG_DATA_DIRS="/local/share:/usr/share", XDG_CONFIG_DIRS="/local/xdg:/etc/xdg",
                   XMODIFIERS="@im=fcitx", FREETYPE_PROPERTIES="cff:no-stem-darkening=0",
                   DOCKER_HOST="unix:///run/user/1000/podman/podman.sock", EDITOR="vim", LC_TIME="C",
                   NIRI_CONFIG="/other", NOCTALIA_CONFIG_HOME="/other", UNRELATED="ignore")
        subprocess.run(launcher, env=env, check=True)
        actions = calls.read_text()
        imported = next(line for line in actions.splitlines() if "import-environment" in line).split()[2:]
        dbus = (self.home / "dbus").read_text().splitlines()
        self.assertEqual(imported, dbus[0].split())
        self.assertEqual(dbus[1:], ["XDG_DATA_DIRS XDG_CONFIG_DIRS"])
        self.assertIn("import-environment XDG_DATA_DIRS XDG_CONFIG_DIRS\n", actions)
        self.assertTrue({"XDG_DATA_DIRS", "XDG_CONFIG_DIRS"}.issubset(imported))
        self.assertEqual((self.home / "search-paths").read_text().splitlines(), [
            "/usr/share/astral/noctalia/share:/local/share:/usr/share|"
            "/usr/share/astral/noctalia/xdg:/local/xdg:/etc/xdg",
            "/local/share:/usr/share|/local/xdg:/etc/xdg",
        ])
        self.assertTrue({"QT_IM_MODULE", "GTK_IM_MODULE", "XMODIFIERS", "FREETYPE_PROPERTIES",
                         "DOCKER_HOST", "LC_TIME", "EDITOR"}.issubset(imported))
        self.assertFalse({"NIRI_CONFIG", "NOCTALIA_CONFIG_HOME", "UNRELATED"}.intersection(imported))
        self.assertIn("--wait start astral-niri.service", actions)
        self.assertNotIn("start niri.service", actions)
        self.assertNotIn("NIRI_CONFIG", actions)
        self.assertIn("niri-shutdown.target", actions)
        self.assertIn("unset-environment", actions)
        unit = (USR / "lib/systemd/user/astral-niri.service").read_text()
        self.assertIn("ExecStartPre=/usr/libexec/astral/desktop-profile", unit)
        self.assertNotIn("chezmoi", unit)
        self.assertFalse((USR / "lib/systemd/user/chezmoi-init.service").exists())
        for file in ["chezmoi-update.timer", "chezmoi-update.service"]:
            self.assertIn("ConditionPathExists=%h/.config/astral/chezmoi/automatic",
                          (USR / "lib/systemd/user" / file).read_text())

    def test_start_niri_selects_private_profile_even_with_existing_config(self):
        niri = script(self.home / "niri", 'printf "%s\\n" "$@"')
        wrapper = (HELPERS / "start-niri").read_text().replace("/usr/bin/niri", str(niri))
        custom = self.home / "custom config"
        result = subprocess.check_output(["bash", "-c", wrapper], text=True,
                                         env=dict(self.env, XDG_CONFIG_HOME=str(custom), NIRI_CONFIG="/other"))
        self.assertEqual(result.splitlines(), ["--session", "--config",
                                                str(custom / "astral/desktop/niri/config.kdl")])

    def test_failed_start_offers_recovery_and_still_cleans_up(self):
        script(self.home / "systemctl", """
echo "$*" >> "$HOME/calls"
case "$2" in
    is-active|--wait) exit 1;;
    is-failed) exit "$failed";;
esac
""")
        script(self.home / "dbus-update-activation-environment", "exit 0")
        compositor = script(self.home / "compositor", 'echo "$GREETER_BIN $*"')
        launcher = (HELPERS / "session").read_text().replace("/usr/bin/noctalia-greeter-compositor",
                                                           str(compositor))
        for failed, expected in [("0", True), ("1", False)]:
            result = subprocess.run(["bash", "-c", launcher, "session", "--login"], text=True,
                                    env=dict(self.env, failed=failed), capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual("Choose Niri at login" in result.stdout, expected)
            self.assertEqual("journalctl --user" in result.stdout, expected)
            self.assertIn("unset-environment", (self.home / "calls").read_text().splitlines()[-1])

    def test_shared_updates_require_consent_and_skip_unmanaged_files(self):
        unit = (USR / "lib/systemd/user/chezmoi-update.service").read_text()
        self.assertIn("yes s | chezmoi apply --less-interactive --no-tty", unit)
        self.assertNotIn("--force", unit)
        preset = (USR / "lib/systemd/user-preset/01-astral.preset").read_text()
        self.assertIn("disable chezmoi-update.timer", preset)
        self.assertNotIn("enable chezmoi-init.service", preset)

    def test_existing_login_and_compositor_files_are_not_replaced_at_boot(self):
        rules = (USR / "lib/tmpfiles.d/99-astral-factory.conf").read_text().splitlines()
        for name in ("/etc/greetd/config.toml", "/etc/niri/config.kdl"):
            self.assertIn(f"L {name}", rules)
            self.assertNotIn(f"L+ {name}", rules)
        self.assertTrue(any(line.startswith("C /var/lib/noctalia-greeter/greeter.toml ") for line in rules))
        desktop = (USR / "share/wayland-sessions/astral.desktop").read_text()
        self.assertIn("Exec=/usr/libexec/astral/session", desktop)
        self.assertFalse((USR / "share/wayland-sessions/niri.desktop").exists())
        self.assertIn("--session Astral", (USR / "share/factory/etc/greetd/config.toml").read_text())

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
    sessions) echo Niri; echo Astral; echo Plasma;;
    --version) echo "noctalia-greeter $version";;
    *) echo "$0 $*";;
esac
""")
        script(self.home / "logger", "exit 0")
        guard = (HELPERS / "noctalia-greeter-guard").read_text()
        guard = guard.replace("/usr/bin/noctalia-greeter", str(self.home / "noctalia-greeter"))
        guard = guard.replace("/usr/libexec/astral/frame", str(frame))

        def launch(version="1.7.3", session="Niri"):
            return subprocess.check_output(["sh", "-c", guard, "guard", "--session", session],
                                           env=dict(self.env, version=version), text=True)

        def check(version="1.7.3"):
            result = subprocess.run(["sh", "-c", guard, "guard", "--check"],
                                    env=dict(self.env, version=version), capture_output=True)
            self.assertEqual(result.stdout, b"")  # Never launch a client during a build.
            return result.returncode

        self.assertEqual(check(), 0)
        self.assertEqual(check("1.8.0"), 2)  # The build warns and ships the stock greeter.
        stock = f"{self.home}/noctalia-greeter --session Niri\n"
        self.assertEqual(launch(), f"{frame}/noctalia-greeter --session Niri\n")
        for name in ("Astral", "Plasma"):
            self.assertEqual(launch(session=name), f"{frame}/noctalia-greeter --session {name}\n")
        self.assertEqual(launch("1.8.0"), stock)
        paper.unlink()
        self.assertEqual(check(), 1)
        self.assertEqual(check("1.8.0"), 1)
        self.assertEqual(launch(), stock)
        paper.touch()
        script(frame / "noctalia-greeter", 'if [ "$1" = sessions ]; then echo Niri; else exit 2; fi')
        self.assertEqual(launch(), stock)
        script(self.home / "noctalia-greeter", 'if [ "$1" = sessions ]; then echo Niri; else echo "$0 $*"; fi')
        self.assertEqual(launch(session="Astral"), stock)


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
                self.assertIn(">Astral</text>", svg)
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
