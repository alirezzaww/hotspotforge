import ast
import os
import pathlib
import sys
import types
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
SERVICES = ROOT / "services"
sys.path.insert(0, str(SERVICES))

from postgres_connection import connection_args
from postgres_auth import authentication_env


def load_sql():
    source = SERVICES / "hotspotforge-recovery.py"
    tree = ast.parse(source.read_text())

    function = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "sql"
    )

    module = ast.Module(body=[function], type_ignores=[])
    ast.fix_missing_locations(module)

    import subprocess
    namespace = {
        "os": os,
        "subprocess": subprocess,
        "connection_args": connection_args,
        "authentication_env": authentication_env,
    }

    exec(compile(module, str(source), "exec"), namespace)
    return namespace["sql"]


class RecoverySqlMockTests(unittest.TestCase):

    def test_sql_uses_hotspotforge_database_settings(self):
        sql = load_sql()

        env = {
            "HF_DB_HOST": "192.0.2.20",
            "HF_DB_PORT": "5544",
            "HF_DB_NAME": "hotspotforge_test",
            "HF_DB_USER": "hf_test",
        }

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)

        passfile = pathlib.Path(temp.name) / "pgpass"
        passfile.write_text(
            "192.0.2.20:5544:hotspotforge_test:"
            "hf_test:disposable-test-secret\n"
        )
        passfile.chmod(0o600)

        env["HF_DB_PASSFILE"] = str(passfile)
        env["PGPASSWORD"] = "external-password"

        fake_result = types.SimpleNamespace(stdout="OK\n")

        with patch.dict(os.environ, env):
            with patch("subprocess.run", return_value=fake_result) as mock_run:
                result = sql("SELECT 1;")

        self.assertEqual(result, "OK")
        mock_run.assert_called_once()

        kwargs = mock_run.call_args.kwargs
        child_env = kwargs["env"]

        self.assertEqual(
            child_env["PGPASSFILE"],
            str(passfile)
        )

        self.assertNotIn("PGPASSWORD", child_env)

        self.assertEqual(
            child_env["PGCONNECT_TIMEOUT"], "5"
        )

        self.assertEqual(
            child_env["PGOPTIONS"],
            "-c statement_timeout=5000 -c lock_timeout=1500"
        )

        self.assertEqual(kwargs["timeout"], 12)
        self.assertTrue(kwargs["check"])

        command = " ".join(mock_run.call_args.args[0])

        self.assertNotIn("disposable-test-secret", command)
        self.assertNotIn("external-password", command)

        cmd = mock_run.call_args.args[0]

        for flag in ("-X", "-w", "-qAt"):
            self.assertIn(flag, cmd)

        for expected in (
            "192.0.2.20",
            "5544",
            "hotspotforge_test",
            "hf_test",
        ):
            self.assertIn(expected, cmd)

        self.assertEqual(
            mock_run.call_args.kwargs["input"],
            "SELECT 1;",
        )


if __name__ == "__main__":
    unittest.main()
