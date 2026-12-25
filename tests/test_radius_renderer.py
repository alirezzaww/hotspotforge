import argparse
import unittest

from checks.render_radius import render, valid_ip


class RadiusRendererTests(unittest.TestCase):

    def test_render_replaces_placeholder(self):
        result = render(
            "ipaddr = {{RADIUS_LISTEN_IP}}",
            {"RADIUS_LISTEN_IP": "192.0.2.10"},
        )
        self.assertEqual(result, "ipaddr = 192.0.2.10")

    def test_missing_value_rejected(self):
        with self.assertRaises(ValueError):
            render("{{NAS_IP}}", {})

    def test_unknown_placeholder_rejected(self):
        with self.assertRaises(ValueError):
            render(
                "{{UNKNOWN_IP}}",
                {"NAS_IP": "192.0.2.20"},
            )

    def test_invalid_ip_rejected(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            valid_ip("999.999.999.999")

    def test_valid_ip(self):
        self.assertEqual(valid_ip("192.0.2.10"), "192.0.2.10")


if __name__ == "__main__":
    unittest.main()
