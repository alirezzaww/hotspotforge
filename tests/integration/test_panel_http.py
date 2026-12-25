"""HTTP integration tests for the standalone HotspotForge panel."""

import os
import unittest
import urllib.error
import urllib.request


BASE_URL = os.environ.get(
    "HF_TEST_BASE_URL",
    "http://127.0.0.1:18082",
)


class PanelHTTPTests(unittest.TestCase):

    def request(self, path):
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, url):
                return None

        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            NoRedirect(),
        )

        try:
            with opener.open(BASE_URL + path, timeout=5) as response:
                return response.status, response.read().decode()
        except urllib.error.HTTPError as error:
            try:
                return error.code, error.read().decode()
            finally:
                error.close()

    def test_login_rejects_missing_csrf(self):
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
        )
        request = urllib.request.Request(
            BASE_URL + "/login.php",
            data=b"password=invalid-test-password",
            method="POST",
        )
        try:
            with opener.open(request, timeout=5) as response:
                status = response.status
        except urllib.error.HTTPError as error:
            try:
                status = error.code
            finally:
                error.close()

        self.assertEqual(status, 403)

    def test_login_page_available(self):
        status, body = self.request("/login.php")
        self.assertEqual(status, 200)
        self.assertIn("HotspotForge", body)

    def test_panel_requires_authentication(self):
        status, body = self.request("/cafe-pilot.php")
        self.assertEqual(status, 303)
        self.assertNotIn("Voucher Management", body)


if __name__ == "__main__":
    unittest.main()
