import unittest
from pathlib import Path
from hotspotforge.db_audit import inspect_file, inspect_schema, EXPECTED_SCHEMAS

class DatabaseAuditTests(unittest.TestCase):
    def test_inventory(self):
        report = inspect_file(Path("database/schema.sql"))
        self.assertEqual(set(report["schemas"]), EXPECTED_SCHEMAS)
        self.assertEqual(len(report["tables"]), 14)
        self.assertFalse(report["safe_to_bootstrap"])
    def test_detect_unsafe_definer(self):
        sql = "CREATE FUNCTION x.f() RETURNS integer LANGUAGE sql SECURITY DEFINER AS $$ SELECT 1 $$;"
        report = inspect_schema(sql)
        self.assertEqual(len(report["security_definer_functions"]), 1)
        self.assertFalse(report["security_definer_functions"][0]["search_path_declared"])
    def test_detect_search_path(self):
        sql = "CREATE FUNCTION x.f() RETURNS integer LANGUAGE sql SECURITY DEFINER SET search_path TO 'pg_catalog', 'pg_temp' AS $$ SELECT 1 $$;"
        report = inspect_schema(sql)
        self.assertTrue(report["security_definer_functions"][0]["search_path_declared"])
    def test_no_execution(self):
        report = inspect_schema("CREATE SCHEMA demo;")
        self.assertFalse(report["safe_to_bootstrap"])
