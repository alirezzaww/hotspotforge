import ast
import os
import pathlib
import sys
import types
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
SERVICES = ROOT / "services"
sys.path.insert(0, str(SERVICES))

from router_connection import ssh_command


class RecoverySSHTests(unittest.TestCase):

    def test_collect_uses_portable_ssh_builder(self):
        source = SERVICES / "hotspotforge-recovery.py"
        tree = ast.parse(source.read_text())

        collect = next(
            n for n in tree.body
            if isinstance(n, ast.FunctionDef)
            and n.name == "collect"
        )

        ssh_calls = [
            n for n in ast.walk(collect)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == "ssh_command"
        ]

        self.assertEqual(len(ssh_calls), 1)

        env = {
            "HF_ROUTER_HOST": "192.0.2.1",
            "HF_ROUTER_SSH_USER": "hfadmin",
        }

        with patch.dict(os.environ, env):
            command = ssh_command("/system identity print")

        self.assertEqual(command[0], "ssh")
        self.assertIn("hfadmin@192.0.2.1", command)
        self.assertIn("StrictHostKeyChecking=yes", command)
        self.assertEqual(command[-1], "/system identity print")


if __name__ == "__main__":
    unittest.main()
