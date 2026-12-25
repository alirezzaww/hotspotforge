import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "services")
)

from postgres_connection import connection_args


class PostgresConnectionTests(unittest.TestCase):

    def test_connection_args(self):
        with patch.dict(os.environ, {
            "HF_DB_HOST": "127.0.0.1",
            "HF_DB_PORT": "5432",
            "HF_DB_NAME": "hotspotforge_test",
            "HF_DB_USER": "test_user",
        }):
            args = connection_args()

        self.assertEqual(args, [
            "--host", "127.0.0.1",
            "--port", "5432",
            "--username", "test_user",
            "--dbname", "hotspotforge_test",
        ])

    def test_invalid_port(self):
        with patch.dict(os.environ, {
            "HF_DB_PORT": "70000",
        }):
            with self.assertRaises(ValueError):
                connection_args()


if __name__ == "__main__":
    unittest.main()
