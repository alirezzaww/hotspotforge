import copy
import json
import secrets
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "checks"))

from routeros_config import validate, SECRET_KEYS
from render_routeros import render


class TestRouterOSRenderer(unittest.TestCase):

    def setUp(self):
        self.config = json.loads(
            (ROOT / "routeros/config.example.json").read_text()
        )

        self.secrets = {
            key: secrets.token_hex(24)
            for key in SECRET_KEYS
        }

    def reject(self, key, value):
        config = copy.deepcopy(self.config)
        config[key] = value

        with self.assertRaises(ValueError):
            validate(config, self.secrets)

    def test_valid_configuration(self):
        values = validate(self.config, self.secrets)
        self.assertEqual(len(values), 28)

    def test_overlapping_subnets(self):
        self.reject(
            "GUEST_GATEWAY_CIDR",
            "192.168.88.2/24"
        )

    def test_pool_outside_subnet(self):
        self.reject(
            "GUEST_POOL",
            "192.168.91.20-192.168.91.100"
        )

    def test_pool_contains_gateway(self):
        self.reject(
            "GUEST_POOL",
            "192.168.90.1-192.168.90.100"
        )

    def test_interface_conflict(self):
        self.reject("WAN_INTERFACE", "wlan1")

    def test_duplicate_ssid(self):
        self.reject(
            "GUEST_SSID",
            self.config["ADMIN_SSID"]
        )

    def test_invalid_vpn_ip(self):
        self.reject("VPN_SERVER", "127.0.0.1")

    def test_vpn_local_overlap(self):
        self.reject("RADIUS_SERVER_IP", "192.168.90.10")

    def test_invalid_hostname(self):
        self.reject("HOTSPOT_DNS_NAME", "invalid hostname")

    def test_command_injection(self):
        self.reject(
            "ROUTER_NAME",
            'router"\n/system reboot'
        )

    def test_missing_secret(self):
        credentials = self.secrets.copy()
        del credentials["VPN_PASSWORD"]

        with self.assertRaises(ValueError):
            validate(self.config, credentials)

    def test_invalid_secret(self):
        credentials = self.secrets.copy()
        credentials["VPN_IPSEC_SECRET"] = "short"

        with self.assertRaises(ValueError):
            validate(self.config, credentials)

    def test_render_all_templates(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "generated"

            names = render(
                self.config,
                self.secrets,
                output
            )

            self.assertEqual(len(names), 10)

            self.assertEqual(
                output.stat().st_mode & 0o777,
                0o700
            )

            for name in names:
                p = output / name
                content = p.read_text()

                self.assertNotIn("{{", content)
                self.assertNotIn("}}", content)

                self.assertEqual(
                    p.stat().st_mode & 0o777,
                    0o600
                )

            manifest = (
                output / "IMPORT_ORDER.txt"
            ).read_text()

            for secret in self.secrets.values():
                self.assertNotIn(secret, manifest)

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "generated"
            output.mkdir()

            marker = output / "existing.txt"
            marker.write_text("preserve")

            with self.assertRaises(ValueError):
                render(
                    self.config,
                    self.secrets,
                    output
                )

            self.assertEqual(
                marker.read_text(),
                "preserve"
            )

    def test_invalid_config_creates_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "generated"

            config = copy.deepcopy(self.config)
            config["VPN_SERVER"] = "invalid"

            with self.assertRaises(ValueError):
                render(config, self.secrets, output)

            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
