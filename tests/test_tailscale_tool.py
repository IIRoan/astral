import unittest
from unittest.mock import patch

from desktop.noctalia.astral import tailscale_tool


class TailscaleToolTests(unittest.TestCase):
    @patch("builtins.print")
    @patch("subprocess.run")
    def test_text_value_stays_one_argument(self, run, _print):
        run.return_value.returncode = 0
        with patch("builtins.input", side_effect=["work laptop", "y"]):
            tailscale_tool.main("set", "nickname")
        run.assert_called_with(["tailscale", "set", "--nickname=work laptop"])

    @patch("builtins.print")
    @patch("subprocess.run")
    def test_command_requires_confirmation(self, run, _print):
        with patch("builtins.input", side_effect=["", ""]):
            tailscale_tool.main("cli", "logout")
        run.assert_called_once_with(["tailscale", "logout", "--help"])

    @patch("subprocess.run")
    def test_empty_destination_cancels(self, run):
        with patch("builtins.input", return_value=""):
            tailscale_tool.main("receive")
        run.assert_not_called()
