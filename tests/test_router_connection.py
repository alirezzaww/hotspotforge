import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "services")
)

from router_connection import ssh_command, ssh_target


class RouterConnectionTests(unittest.TestCase):

    def test_target(self):
        with patch.dict(os.environ, {
            "HF_ROUTER_HOST": "192.0.2.1",
            "HF_ROUTER_SSH_USER": "hfadmin",
        }):
            self.assertEqual(
                ssh_target(), "hfadmin@192.0.2.1"
            )

    def test_command(self):
        with patch.dict(os.environ, {
            "HF_ROUTER_HOST": "192.0.2.1",
            "HF_ROUTER_SSH_USER": "hfadmin",
        }):
            command = ssh_command("/system identity print")

        self.assertIn("hfadmin@192.0.2.1", command)
        self.assertIn("StrictHostKeyChecking=yes", command)

    def test_missing_configuration(self):
        with patch.dict(os.environ, {
            "HF_ROUTER_HOST": "",
            "HF_ROUTER_SSH_USER": "",
        }):
            with self.assertRaises(ValueError):
                ssh_target()


if __name__ == "__main__":
    unittest.main()
