import ast
import pathlib
import unittest

SOURCE = pathlib.Path(
    "services/hotspotforge-recovery.py"
)


class RecoveryGuardTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        tree = ast.parse(SOURCE.read_text())

        functions = {
            node.name: node
            for node in tree.body
            if isinstance(node, ast.FunctionDef)
        }

        cls.main = functions["main"]

    def test_proof_precedes_recovery_sql(self):
        calls = [
            (node.lineno, node.func.id)
            for node in ast.walk(self.main)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in ("proof", "sql")
        ]

        proof_lines = [
            line for line, name in calls if name == "proof"
        ]

        recovery_sql_lines = [
            line for line, name in calls
            if name == "sql" and line > self.main.lineno + 20
        ]

        self.assertTrue(proof_lines)
        self.assertTrue(recovery_sql_lines)
        self.assertLess(
            min(proof_lines),
            min(recovery_sql_lines),
        )

    def test_apply_guard_exists(self):
        conditions = [
            ast.unparse(node.test)
            for node in ast.walk(self.main)
            if isinstance(node, ast.If)
        ]

        self.assertIn("args.apply", conditions)

    def test_missing_evidence_guard_exists(self):
        conditions = [
            ast.unparse(node.test)
            for node in ast.walk(self.main)
            if isinstance(node, ast.If)
        ]

        self.assertIn("evidence is None", conditions)


if __name__ == "__main__":
    unittest.main()
