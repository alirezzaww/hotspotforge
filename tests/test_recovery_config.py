import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services"))

from recovery_config import load_config


class RecoveryConfigTests(unittest.TestCase):

    def test_missing_router_host(self):
        with patch.dict(os.environ, {
            "HF_ROUTER_HOST": "",
            "HF_ROUTER_SSH_USER": "test"
        }):
            with self.assertRaises(ValueError):
                load_config()

    def test_missing_ssh_user(self):
        with patch.dict(os.environ, {
            "HF_ROUTER_HOST": "192.0.2.1",
            "HF_ROUTER_SSH_USER": ""
        }):
            with self.assertRaises(ValueError):
                load_config()

    def test_invalid_database_port(self):
        with patch.dict(os.environ, {
            "HF_ROUTER_HOST": "192.0.2.1",
            "HF_ROUTER_SSH_USER": "test",
            "HF_DB_PORT": "70000"
        }):
            with self.assertRaises(ValueError):
                load_config()

    def test_apply_disabled_by_default(self):
        with patch.dict(os.environ, {
            "HF_ROUTER_HOST": "192.0.2.1",
            "HF_ROUTER_SSH_USER": "test"
        }):
            with patch.dict(os.environ, {
                "HF_RECOVERY_APPLY": ""
            }):
                config = load_config()
                self.assertFalse(config.apply_enabled)


if __name__ == "__main__":
    unittest.main()
