"""Verify the CPU package sampler without accessing the host's RAPL counter."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from desktop.noctalia.power import cpu_power


class PackagePowerTests(unittest.TestCase):
    def test_microjoules_over_actual_elapsed_time(self):
        self.assertEqual(cpu_power.average_watts(100, 30_000_100, 2.5, 10**11), 12)
        self.assertEqual(cpu_power.average_watts(42, 42, 2, 10**11), 0)

    def test_wrap(self):
        self.assertEqual(cpu_power.average_watts(990_000_000, 6_000_000, 2, 10**9), 8)

    def test_reset_and_suspend_are_discarded(self):
        self.assertIsNone(cpu_power.average_watts(70_000_000, 0, 2, 10**11))
        for seconds in (0, -1, 120):
            self.assertIsNone(cpu_power.average_watts(0, 100, seconds, 10**11))

    def test_only_rounded_watts_are_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "name").write_text("package-0")
            (path / "max_energy_range_uj").write_text("1000000000")
            env = {"RUNTIME_DIRECTORY": tmp, "LISTEN_FDS": "1", "LISTEN_FDNAMES": "package"}
            with patch.dict(os.environ, env), patch.object(cpu_power, "PACKAGE", tmp), \
                    patch.object(cpu_power.time, "sleep", side_effect=[None, StopIteration]), \
                    patch.object(cpu_power.time, "clock_gettime", side_effect=[5, 7]), \
                    patch.object(os, "pread", side_effect=[b"500\n", b"22160500\n"]) as read:
                with self.assertRaises(StopIteration):
                    cpu_power.main()
            self.assertEqual(read.call_count, 2)
            read.assert_called_with(3, 64, 0)
            self.assertEqual((path / "watts").read_text(), "11.1\n")
            self.assertFalse((path / "watts.tmp").exists())
