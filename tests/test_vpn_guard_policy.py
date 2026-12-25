import sys
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

from services.vpn_guard_policy import (
    canonical_chain,
    classify_guard,
    ensure_guard,
    render_restore,
)


class VPNGuardTests(unittest.TestCase):

    def setUp(self):
        self.router = "192.0.2.6"
        self.server = "192.0.2.1"

        self.expected = canonical_chain(
            self.router, self.server
        )

        self.base = "-P INPUT ACCEPT\n"
        self.jump = "-A INPUT -j HF-VPN-GUARD\n"
        self.ssh = (
            "-A INPUT -p tcp -m tcp --dport 22 -j ACCEPT\n"
        )

        self.valid = (
            self.base
            + "-N HF-VPN-GUARD\n"
            + self.jump
            + self.ssh
            + "\n".join(self.expected)
            + "\n"
        )

    def test_absent(self):
        self.assertEqual(
            classify_guard(self.base + self.ssh, self.expected),
            "absent"
        )

    def test_ready(self):
        self.assertEqual(
            classify_guard(self.valid, self.expected),
            "ready"
        )

    def test_conflicts(self):
        cases = [
            self.valid + self.jump,
            self.valid.replace(
                self.jump + self.ssh,
                self.ssh + self.jump
            ),
            self.valid.replace(self.expected[0] + "\n", ""),
            self.valid + self.expected[0] + "\n",
            self.valid + "-A OUTPUT -j HF-VPN-GUARD\n",
        ]

        for snapshot in cases:
            with self.subTest(snapshot=snapshot):
                self.assertEqual(
                    classify_guard(snapshot, self.expected),
                    "conflict"
                )

    def test_atomic_payload(self):
        payload = render_restore(self.router, self.server)

        self.assertTrue(
            payload.startswith("*filter\n-N HF-VPN-GUARD\n")
        )

        self.assertTrue(payload.endswith("COMMIT\n"))
        self.assertEqual(payload.count("COMMIT"), 1)

    def test_installation(self):
        states = iter([self.base, self.valid])
        calls = []

        result = ensure_guard(
            lambda: next(states),
            calls.append,
            self.router,
            self.server
        )

        self.assertEqual(result, "installed")
        self.assertEqual(len(calls), 1)

    def test_idempotency(self):
        calls = []

        result = ensure_guard(
            lambda: self.valid,
            calls.append,
            self.router,
            self.server
        )

        self.assertEqual(result, "unchanged")
        self.assertEqual(calls, [])

    def test_conflict_without_mutation(self):
        calls = []

        with self.assertRaises(RuntimeError):
            ensure_guard(
                lambda: self.valid + self.jump,
                calls.append,
                self.router,
                self.server
            )

        self.assertEqual(calls, [])

    def test_invalid_addresses(self):
        for router, server in [
            ("invalid", self.server),
            (self.router, self.router),
            ("::1", self.server),
        ]:
            with self.assertRaises(ValueError):
                render_restore(router, server)

    def test_failed_verification(self):
        calls = []

        with self.assertRaisesRegex(
            RuntimeError, "verification failed"
        ):
            ensure_guard(
                lambda: self.base,
                calls.append,
                self.router,
                self.server
            )

        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
