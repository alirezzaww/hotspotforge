import unittest
from pathlib import Path
from hotspotforge.lab import prepare, prepare_file, EXPECTED_ROLES

ROOT = Path(__file__).resolve().parents[1]

class LabTests(unittest.TestCase):
    def test_prepare_real_snapshot(self):
        sql = (ROOT / 'database/schema.sql').read_text()
        out, report = prepare(sql)
        self.assertEqual(report['removed_meta_commands'], 2)
        self.assertEqual(report['rewritten_postgres_owners'], 29)
        self.assertNotIn('\\restrict ', out)
        self.assertNotIn('OWNER TO postgres;', out)
    def test_no_overwrite_original(self):
        source = ROOT / 'database/schema.sql'
        with self.assertRaises(ValueError):
            prepare_file(source, source)
    def test_changed_source_blocked(self):
        with self.assertRaises(ValueError):
            prepare('CREATE SCHEMA cafe_core;')
    def test_hyphenated_role(self):
        self.assertEqual(len(EXPECTED_ROLES), 12)
        self.assertIn('cafe-nas-audit', EXPECTED_ROLES)
    def test_compose_no_published_ports(self):
        compose = (ROOT / 'lab/compose.yaml').read_text()
        self.assertNotIn('ports:', compose)
        self.assertIn('internal: true', compose)
        self.assertIn('hotspotforge-v04-lab', compose)
