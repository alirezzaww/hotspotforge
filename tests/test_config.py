import unittest
from pathlib import Path
from hotspotforge.config import ConfigError, parse_env, validate, load

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "settings.env.example"

class ConfigTests(unittest.TestCase):
    def test_example_valid_as_template(self):
        settings = load(EXAMPLE, allow_placeholders=True)
        self.assertEqual(settings.accounting_interval_seconds, 300)

    def test_example_not_accepted_as_real_secrets(self):
        with self.assertRaises(ConfigError):
            load(EXAMPLE)

    def test_duplicate_rejected(self):
        with self.assertRaises(ConfigError):
            parse_env("DB_PORT=5432\nDB_PORT=5433")

    def test_shell_interpolation_rejected(self):
        with self.assertRaises(ConfigError):
            parse_env("DB_PASSWORD=$(cat /etc/passwd)")

    def test_missing_rejected(self):
        with self.assertRaises(ConfigError):
            validate({})

    def test_port_rejected(self):
        values = parse_env(EXAMPLE.read_text())
        values["DB_PORT"] = "99999"
        with self.assertRaises(ConfigError):
            validate(values, allow_placeholders=True)

    def test_interval_rejected(self):
        values = parse_env(EXAMPLE.read_text())
        values["ACCOUNTING_INTERVAL_SECONDS"] = "0"
        with self.assertRaises(ConfigError):
            validate(values, allow_placeholders=True)

    def test_invalid_ip_rejected(self):
        values = parse_env(EXAMPLE.read_text())
        values["NAS_IP"] = "not-an-ip"
        with self.assertRaises(ConfigError):
            validate(values, allow_placeholders=True)

if __name__ == "__main__":
    unittest.main()
