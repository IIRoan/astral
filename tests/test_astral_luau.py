"""Run the bar's Luau scripts with scripted shell and compositor replies."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "desktop/noctalia/astral"
CACHED = ROOT / "cache/luau"
LUAU = shutil.which("luau") or (str(CACHED) if CACHED.is_file() else None)


@unittest.skipUnless(LUAU, "Luau is required: SRCDIR=$PWD build-scripts/ensure-tool luau")
class LuauWidgetTests(unittest.TestCase):
    def check(self, name):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(ROOT / "tests/astral_widgets.luau", tmp)
            # The Luau command line has no file access, so hand it the sources.
            sources = "".join(f'["{path.name}"] = [==[\n{path.read_text()}]==],\n' for path in PLUGIN.glob("*.luau"))
            Path(tmp, "sources.luau").write_text(f"return {{\n{sources}}}\n")
            result = subprocess.run([LUAU, "astral_widgets.luau", "-a", name], cwd=tmp, timeout=30,
                                    capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_focus_bar(self):
        self.check("focus")

    def test_window_menu(self):
        self.check("windows")

    def test_launcher_providers(self):
        self.check("provider")

    def test_power_panel(self):
        self.check("power")


if __name__ == "__main__":
    unittest.main()
