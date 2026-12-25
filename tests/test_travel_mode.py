import copy
import runpy
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
travel = runpy.run_path(str(ROOT / "mkosi.extra/usr/libexec/astral/travel-mode"))
TPM = {"type": "systemd-tpm2", "keyslots": ["1"], "tpm2-pcrs": [7, 14]}
HEADER = {"keyslots": {"0": {}, "1": {}}, "tokens": {"0": TPM}}


class TravelMode(unittest.TestCase):
    def test_refuses_ambiguous_enrollments(self):
        for other in ("systemd-fido2", "systemd-tpm2", "clevis"):
            header = copy.deepcopy(HEADER)
            header["keyslots"]["2"] = {}
            header["tokens"]["1"] = {"type": other, "keyslots": ["2"]}
            with self.assertRaises(ValueError):
                travel["inspect"](header)

    def test_refuses_missing_recovery_and_shared_slots(self):
        for tokens in ({"0": TPM}, {"0": TPM, "1": {"type": "systemd-recovery", "keyslots": ["1"]}}):
            with self.assertRaises(ValueError):
                travel["inspect"]({"keyslots": {"1": {}}, "tokens": tokens})

    def test_rejects_stale_header_and_failed_removal(self):
        change = travel["change"]
        changed = {"keyslots": {"0": {}}, "tokens": {}}
        for snapshots, expected in (([HEADER, changed], 0), ([HEADER]*3, 1)):
            with patch.dict(change.__globals__) as scope, patch("builtins.print"), \
                 patch.object(subprocess, "run") as run, patch.object(subprocess, "check_output", return_value=b"secret"):
                scope["metadata"] = lambda disk: snapshots.pop(0)
                run.return_value.returncode = 0
                with self.assertRaises(ValueError):
                    change("fixture")
                commands = [call.args[0] for call in run.call_args_list]
                self.assertEqual(sum("--wipe-slot=tpm2" in cmd for cmd in commands), expected)
                first = next(i for i, cmd in enumerate(commands) if "--test-passphrase" in cmd)
                self.assertEqual(commands[first - 1], ["sudo", "-v"])
                for cmd in commands:
                    if "--test-passphrase" in cmd:
                        self.assertEqual(cmd[cmd.index("--key-slot")+1], "0")
                        self.assertIn("--disable-external-tokens", cmd)
                    self.assertNotIn("secret", cmd)
