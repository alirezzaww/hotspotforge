import sys
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "installer")
)

from transaction import InstallationTransaction

from activate_services import (
    CORE_SERVICES,
    BACKGROUND_SERVICES,
    TIMERS,
    activate_transactional,
)


class TransactionalActivationTests(unittest.TestCase):

    def setUp(self):
        self.units = (
            *CORE_SERVICES,
            *BACKGROUND_SERVICES,
            *TIMERS,
        )

        self.active = {self.units[0]}
        self.initial = self.active.copy()
        self.calls = []
        self.tx = InstallationTransaction()

    def executor(self, command):
        self.calls.append(command)

        if command[1] == "start":
            self.active.add(command[2])

        elif command[1] == "stop":
            self.active.discard(command[2])

    def activate(self):
        activate_transactional(
            self.tx,
            self.executor,
            lambda unit: unit in self.active,
            True,
            lambda unit: unit in self.active,
        )

    def test_guard_failure_rolls_back(self):
        self.active.clear()

        with self.assertRaises(RuntimeError):
            activate_transactional(
                self.tx,
                self.executor,
                lambda unit: False,
                True,
                lambda unit: unit in self.active
            )

        self.assertEqual(self.active, set())
        self.assertEqual(self.tx.state, "rolled-back")

        started = [
            command[2]
            for command in self.calls
            if command[1] == "start"
        ]

        self.assertEqual(
            started,
            ["hotspotforge-vpn-guard.service"]
        )

    def test_commit(self):
        self.activate()
        self.tx.commit()

        self.assertEqual(
            self.active,
            set(self.units)
        )

    def test_later_failure(self):
        self.activate()

        def fail():
            raise RuntimeError("Verification failed")

        with self.assertRaises(RuntimeError):
            self.tx.execute(
                "Final verification",
                fail,
                lambda: None
            )

        self.assertEqual(
            self.active,
            self.initial
        )

        self.assertEqual(
            self.tx.state,
            "rolled-back"
        )

    def test_existing_service_preserved(self):
        self.activate()
        self.tx.rollback()

        self.assertNotIn(
            ["systemctl", "stop", self.units[0]],
            self.calls
        )

    def test_reverse_stop_order(self):
        self.activate()
        self.tx.rollback()

        stopped = [
            command[2]
            for command in self.calls
            if command[1] == "stop"
        ]

        self.assertEqual(
            stopped,
            list(reversed(self.units[1:]))
        )


if __name__ == "__main__":
    unittest.main()
