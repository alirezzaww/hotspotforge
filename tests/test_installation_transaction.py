import sys
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "installer")
)

from transaction import InstallationTransaction, RollbackError


class TransactionTests(unittest.TestCase):

    def fail(self):
        raise RuntimeError("Simulated failure")

    def test_successful_commit(self):
        tx = InstallationTransaction()
        calls = []

        tx.execute(
            "first",
            lambda: calls.append("apply"),
            lambda: calls.append("undo")
        )

        tx.commit()

        self.assertEqual(calls, ["apply"])
        self.assertEqual(tx.state, "committed")

    def test_reverse_rollback(self):
        tx = InstallationTransaction()
        calls = []

        for name in ("accounts", "files", "database"):
            tx.execute(
                name,
                lambda n=name: calls.append("apply:" + n),
                lambda n=name: calls.append("undo:" + n)
            )

        tx.rollback()

        self.assertEqual(
            calls[-3:],
            ["undo:database", "undo:files", "undo:accounts"]
        )

        self.assertEqual(tx.state, "rolled-back")

    def test_partial_failure(self):
        tx = InstallationTransaction()
        resources = set()

        def apply():
            resources.add("file")
            self.fail()

        with self.assertRaises(RuntimeError):
            tx.execute(
                "file",
                apply,
                lambda: resources.discard("file")
            )

        self.assertEqual(resources, set())
        self.assertEqual(tx.state, "rolled-back")

    def test_rollback_continues_after_failure(self):
        tx = InstallationTransaction()
        calls = []

        tx.execute(
            "accounts",
            lambda: None,
            lambda: calls.append("accounts restored")
        )

        tx.execute(
            "files",
            lambda: None,
            self.fail
        )

        with self.assertRaises(RollbackError):
            tx.rollback()

        self.assertEqual(calls, ["accounts restored"])
        self.assertEqual(tx.state, "rollback-failed")

    def test_committed_transaction_cannot_rollback(self):
        tx = InstallationTransaction()
        tx.commit()

        with self.assertRaises(RuntimeError):
            tx.rollback()

    def test_closed_transaction_rejects_operations(self):
        tx = InstallationTransaction()
        tx.rollback()

        with self.assertRaises(RuntimeError):
            tx.execute(
                "unexpected",
                lambda: None,
                lambda: None
            )


if __name__ == "__main__":
    unittest.main()
