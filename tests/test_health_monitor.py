import importlib.util
import pathlib
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]

spec = importlib.util.spec_from_file_location(
    "monitor",
    ROOT / "services/hotspotforge-health-monitor.py"
)

monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)


class MonitorTests(unittest.TestCase):

    def setUp(self):
        monitor.RESULTS.clear()

    def test_healthy_check(self):
        monitor.check("healthy", lambda: True)
        self.assertTrue(monitor.RESULTS[-1]["passed"])

    def test_failed_check(self):
        monitor.check("failed", lambda: False)
        self.assertFalse(monitor.RESULTS[-1]["passed"])

    def test_exception_is_failure(self):
        def fail():
            raise RuntimeError("Unavailable")

        monitor.check("exception", fail)
        self.assertFalse(monitor.RESULTS[-1]["passed"])

    def test_valid_peer_route(self):
        response = '[{"dst":"192.0.2.6","dev":"ppp0"}]'

        with patch.object(
            monitor, "command", return_value=response
        ):
            self.assertTrue(
                monitor.peer_route("192.0.2.6")
            )

    def test_wrong_interface(self):
        response = '[{"dst":"192.0.2.6","dev":"eth0"}]'

        with patch.object(
            monitor, "command", return_value=response
        ):
            self.assertFalse(
                monitor.peer_route("192.0.2.6")
            )

    def test_missing_peer_route(self):
        with patch.object(
            monitor, "command", return_value="[]"
        ):
            self.assertFalse(
                monitor.peer_route("192.0.2.6")
            )

    def test_radius_listeners(self):
        response = (
            "UNCONN 0 0 192.0.2.1:1812 0.0.0.0:*\n"
            "UNCONN 0 0 192.0.2.1:1813 0.0.0.0:*"
        )

        with patch.object(
            monitor, "command", return_value=response
        ):
            self.assertTrue(
                monitor.radius_listeners("192.0.2.1")
            )

    def test_missing_accounting_listener(self):
        response = (
            "UNCONN 0 0 192.0.2.1:1812 0.0.0.0:*"
        )

        with patch.object(
            monitor, "command", return_value=response
        ):
            self.assertFalse(
                monitor.radius_listeners("192.0.2.1")
            )

    def test_database_ready(self):
        with patch.object(
            monitor, "command",
            return_value="accepting connections"
        ):
            self.assertTrue(monitor.database_ready())

    def test_failed_job(self):
        response = (
            "ActiveState=failed\n"
            "Result=exit-code\n"
            "ExecMainStatus=1"
        )

        with patch.object(
            monitor, "command", return_value=response
        ):
            self.assertFalse(
                monitor.recent_job("test.service", 240)
            )

    def test_stale_job(self):
        response = (
            "ActiveState=inactive\n"
            "Result=success\n"
            "ExecMainStatus=0\n"
            "ExecMainExitTimestamp=example"
        )

        with patch.object(
            monitor, "command",
            side_effect=[response, "1000"]
        ):
            with patch.object(
                monitor.time, "time",
                return_value=2000
            ):
                self.assertFalse(
                    monitor.recent_job("test.service", 240)
                )


if __name__ == "__main__":
    unittest.main()
