import ast
import datetime as dt
import pathlib
import unittest

SOURCE = (
    pathlib.Path(__file__).resolve().parents[1]
    / "services/hotspotforge-recovery.py"
)


def load_recovery_proof():
    tree = ast.parse(SOURCE.read_text())

    functions = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name in ("stamp", "proof")
    ]

    if len(functions) != 2:
        raise RuntimeError("Missing recovery functions")

    module = ast.Module(body=functions, type_ignores=[])
    ast.fix_missing_locations(module)

    namespace = {
        "dt": dt,
        "UTC": dt.timezone.utc,
    }

    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace["proof"]


class RecoveryVPNSafetyTests(unittest.TestCase):

    def test_no_router_evidence_does_not_release_voucher(self):
        proof = load_recovery_proof()

        now = dt.datetime.now(dt.timezone.utc)

        row = {
            "username": "TEST-VOUCHER-VPN",
            "client_ip": "192.0.2.10",
            "started_at": (
                now - dt.timedelta(minutes=5)
            ).isoformat(),
            "updated_at": (
                now - dt.timedelta(minutes=2)
            ).isoformat(),
            "reconnected_at": (
                now - dt.timedelta(minutes=5)
            ).isoformat(),
        }

        # Simulates no active-session or event evidence
        # being available. It does not simulate a real VPN.
        snapshot = (
            set(),
            [],
            now,
            now - dt.timedelta(minutes=10),
        )

        self.assertIsNone(proof(row, snapshot))


if __name__ == "__main__":
    unittest.main()
