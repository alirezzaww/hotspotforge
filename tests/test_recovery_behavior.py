from pathlib import Path
import ast
import pathlib
import unittest

SOURCE = pathlib.Path(
    "services/hotspotforge-recovery.py"
)


def load_proof():
    tree = ast.parse(SOURCE.read_text())

    proof = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "proof"
    )

    module = ast.Module(body=[proof], type_ignores=[])
    ast.fix_missing_locations(module)

    namespace = {}
    exec(compile(module, str(SOURCE), "exec"), namespace)

    return namespace["proof"]


class RecoveryBehaviorTests(unittest.TestCase):

    def test_proof_function_loads(self):
        proof = load_proof()
        self.assertTrue(callable(proof))

    def test_active_session_is_not_verified_logout(self):
        proof = load_proof()

        row = {
            "username": "TEST-VOUCHER-001",
            "client_ip": "192.0.2.10",
        }

        snapshot = (
            {"TEST-VOUCHER-001"},  # active users
            [],                    # router events
            __import__("datetime").datetime.now(
                __import__("datetime").timezone.utc
            ),                     # observation time
            None,                  # router boot time
        )

        self.assertIsNone(proof(row, snapshot))

    def test_proof_has_two_arguments(self):
        proof = load_proof()
        self.assertEqual(proof.__code__.co_argcount, 2)



    def test_no_evidence_does_not_authorize_recovery(self):
        import datetime

        proof = load_proof()

        import inspect

        recovery_source = Path(
            __file__
        ).resolve().parents[1] / "services/hotspotforge-recovery.py"

        tree = ast.parse(recovery_source.read_text())

        stamp_node = next(
            n for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name == "stamp"
        )

        module = ast.Module(body=[stamp_node], type_ignores=[])
        ast.fix_missing_locations(module)

        namespace = {"dt": datetime, "UTC": datetime.timezone.utc}
        exec(compile(module, str(recovery_source), "exec"), namespace)

        proof.__globals__["stamp"] = namespace["stamp"]
        proof.__globals__["dt"] = datetime
        proof.__globals__["UTC"] = datetime.timezone.utc

        now = datetime.datetime.now(datetime.timezone.utc)

        row = {
            "username": "TEST-VOUCHER-001",
            "client_ip": "192.0.2.10",
            "started_at": now.isoformat(),
            "updated_at": now.isoformat(),
            "reconnected_at": now.isoformat(),
        }

        snapshot = (
            set(),
            [],
            now,
            now - datetime.timedelta(minutes=10),
        )

        self.assertIsNone(proof(row, snapshot))

if __name__ == "__main__":
    unittest.main()
