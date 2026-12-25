import sys
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "installer")
)

from activate_services import (
    activate,
    CORE_SERVICES,
    BACKGROUND_SERVICES,
    TIMERS,
)

class ActivationTests(unittest.TestCase):

    def test_success(self):
        calls = []

        started = activate(
            calls.append,
            lambda unit: True,
            ready=True, is_active=lambda unit: False
        )

        expected = [
            *CORE_SERVICES,
            *BACKGROUND_SERVICES,
            *TIMERS
        ]

        self.assertEqual(started, expected)
        self.assertEqual(
            calls[0],
            ["systemctl", "daemon-reload"]
        )

    def test_vpn_guard_priority(self):
        self.assertEqual(
            CORE_SERVICES[0],
            "hotspotforge-vpn-guard.service"
        )

        self.assertLess(
            CORE_SERVICES.index("strongswan-starter.service"),
            CORE_SERVICES.index("xl2tpd.service")
        )

    def test_vpn_guard_failure_blocks_services(self):
        calls = []

        with self.assertRaises(RuntimeError):
            activate(
                calls.append,
                lambda unit: False,
                ready=True,
                is_active=lambda unit: False
            )

        started = [
            call[2] for call in calls
            if call[1] == "start"
        ]

        self.assertEqual(
            started,
            ["hotspotforge-vpn-guard.service"]
        )

        stopped = [
            call[2] for call in calls
            if call[1] == "stop"
        ]

        self.assertEqual(stopped, started)

    def test_prerequisites(self):
        calls = []

        with self.assertRaises(RuntimeError):
            activate(
                calls.append,
                lambda unit: True,
                ready=False, is_active=lambda unit: False
            )

        self.assertEqual(calls, [])

    def test_failed_service(self):
        calls = []

        with self.assertRaises(RuntimeError):
            activate(
                calls.append,
                lambda unit: unit != "freeradius.service",
                ready=True, is_active=lambda unit: False
            )

        stopped = [
            call[2] for call in calls
            if call[1] == "stop"
        ]

        self.assertEqual(
            stopped,
            list(reversed(CORE_SERVICES[:CORE_SERVICES.index("freeradius.service") + 1]))
        )

        self.assertNotIn(
            ["systemctl", "start", "nginx.service"],
            calls
        )

    def test_rollback_failure(self):
        def executor(command):
            if command[1] == "stop":
                raise RuntimeError("Simulated stop failure")

        with self.assertRaisesRegex(
            RuntimeError, "rollback incomplete"
        ):
            activate(
                executor,
                lambda unit: False,
                ready=True, is_active=lambda unit: False
            )

    def test_preserve_existing_service(self):
        calls = []

        existing = CORE_SERVICES[0]

        with self.assertRaises(RuntimeError):
            activate(
                calls.append,
                lambda unit: unit != "freeradius.service",
                ready=True,
                is_active=lambda unit: unit == existing
            )

        self.assertNotIn(
            ["systemctl", "start", existing], calls
        )

        self.assertNotIn(
            ["systemctl", "stop", existing], calls
        )

    def test_partial_start_failure(self):
        calls = []
        active = set()

        def executor(command):
            calls.append(command)

            if command[1] == "start":
                active.add(command[2])

                if command[2] == CORE_SERVICES[1]:
                    raise RuntimeError("Partial start failure")

            elif command[1] == "stop":
                active.discard(command[2])

        with self.assertRaises(RuntimeError):
            activate(
                executor,
                lambda unit: True,
                ready=True,
                is_active=lambda unit: unit in active
            )

        self.assertEqual(active, set())

        stopped = [
            call[2] for call in calls
            if call[1] == "stop"
        ]

        self.assertEqual(
            stopped,
            list(reversed(CORE_SERVICES[:2]))
        )

    def test_unknown_initial_state(self):
        calls = []

        with self.assertRaisesRegex(
            RuntimeError, "Unknown initial service state"
        ):
            activate(
                calls.append,
                lambda unit: True,
                ready=True,
                is_active=lambda unit: None
            )

        self.assertEqual(calls, [])

    def test_unsafe_timers_disabled(self):
        self.assertNotIn(
            "hotspotforge-recovery.timer", TIMERS
        )

        self.assertNotIn(
            "hotspotforge-cert-renew.timer", TIMERS
        )

if __name__ == "__main__":
    unittest.main()
