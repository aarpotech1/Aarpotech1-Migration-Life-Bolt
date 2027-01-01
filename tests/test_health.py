import unittest
from unittest import mock

from aarpotech1 import health

FIXTURE = {
    "device": "/dev/sdz", "model": "TestDrive 100G", "serial": "TD-1",
    "protocol": "nvme", "healthy": True, "temp_c": 34,
    "power_on_hours": 1200, "errors": 0, "wear_pct": 3,
    "degraded": False, "error_delta": 0,
}


class HealthTests(unittest.TestCase):
    def test_report_formats_a_snapshot(self):
        with mock.patch.object(health, "probe", return_value=dict(FIXTURE)):
            text = health.report("/dev/sdz")
        self.assertIn("TestDrive 100G", text)
        self.assertIn("HEALTHY", text)
        self.assertIn("Wear: 3%", text)

    def test_report_flags_an_unhealthy_drive(self):
        bad = dict(FIXTURE, healthy=False)
        with mock.patch.object(health, "probe", return_value=bad):
            text = health.report("/dev/sdz")
        self.assertIn("ATTENTION", text)

    def test_missing_tool_is_a_plain_error(self):
        with mock.patch.object(health, "find_tool", return_value=None):
            with self.assertRaises(health.HealthError):
                health.probe("/dev/sdz")

    def test_selftest_mode_is_validated(self):
        with self.assertRaises(health.HealthError):
            health.start_selftest("/dev/sdz", "overnight")


if __name__ == "__main__":
    unittest.main()
