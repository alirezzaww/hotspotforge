import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "installer")
)

from transaction import InstallationTransaction

from database_lifecycle import (
    DATABASE,
    ROLES,
    install_transactional,
)


class MockDatabase:

    def __init__(self):
        self.databases = {"postgres"}
        self.roles = {"postgres"}
        self.calls = []

    def database_exists(self, name):
        return name in self.databases

    def existing_roles(self):
        return self.roles.copy()

    def create_database(self, name):
        self.databases.add(name)
        self.calls.append("create_database")

    def execute_sql(self, sql):
        self.roles.update(ROLES)

    def drop_database(self, name):
        self.databases.remove(name)
        self.calls.append("drop_database")

    def drop_roles(self, roles):
        self.roles.difference_update(roles)
        self.calls.append("drop_roles")


class DatabaseLifecycleTests(unittest.TestCase):

    def setUp(self):
        self.tx = InstallationTransaction()
        self.db = MockDatabase()

    def install(self):
        with patch(
            "database_lifecycle.install_atomic",
            side_effect=lambda staging, executor:
                executor("mock SQL")
        ):
            install_transactional(
                self.tx,
                "/unused",
                self.db
            )

    def test_successful_commit(self):
        self.install()
        self.tx.commit()

        self.assertIn(DATABASE, self.db.databases)
        self.assertTrue(set(ROLES) <= self.db.roles)

    def test_rollback_after_install(self):
        self.install()
        self.tx.rollback()

        self.assertEqual(
            self.db.databases,
            {"postgres"}
        )

        self.assertEqual(
            self.db.roles,
            {"postgres"}
        )

    def test_existing_database_blocked(self):
        self.db.databases.add(DATABASE)

        with self.assertRaises(RuntimeError):
            self.install()

        self.assertEqual(self.db.calls, [])

    def test_existing_role_blocked(self):
        self.db.roles.add(ROLES[0])

        with self.assertRaises(RuntimeError):
            self.install()

        self.assertEqual(self.db.calls, [])

    def test_rollback_order(self):
        self.install()
        self.tx.rollback()

        self.assertEqual(
            self.db.calls,
            [
                "create_database",
                "drop_database",
                "drop_roles",
            ]
        )

    def test_sql_failure(self):
        with patch(
            "database_lifecycle.install_atomic",
            side_effect=RuntimeError("SQL failed")
        ):
            with self.assertRaises(RuntimeError):
                install_transactional(
                    self.tx,
                    "/unused",
                    self.db
                )

        self.assertEqual(
            self.db.databases,
            {"postgres"}
        )

        self.assertEqual(
            self.db.roles,
            {"postgres"}
        )

        self.assertEqual(
            self.tx.state,
            "rolled-back"
        )


if __name__ == "__main__":
    unittest.main()
