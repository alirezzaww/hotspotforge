"""HTTPS authentication integration tests for HotspotForge."""

import http.cookiejar
import re
import ssl
import unittest
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://localhost:18443"
TEST_PASSWORD = "hotspotforge-test-password"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, url):
        return None


class PanelHTTPSTests(unittest.TestCase):

    def setUp(self):
        cookies = http.cookiejar.CookieJar()
        context = ssl._create_unverified_context()  # Local test CA only
        self.client = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(cookies),
            urllib.request.HTTPSHandler(context=context),
            NoRedirect(),
        )

    def request(self, path, data=None):
        body = None
        if data is not None:
            body = urllib.parse.urlencode(data).encode()

        req = urllib.request.Request(BASE_URL + path, data=body)
        try:
            response = self.client.open(req, timeout=5)
        except urllib.error.HTTPError as error:
            response = error

        with response:
            self.last_headers = response.headers
            return response.status, response.read().decode(
                "utf-8", errors="replace"
            )

    def test_login_and_session(self):
        status, page = self.request("/login.php")
        self.assertEqual(status, 200)

        token = re.search(
            r'name="csrf"\s+value="([^"]+)"', page
        )
        self.assertIsNotNone(token)

        status, _ = self.request("/login.php", {
            "csrf": token.group(1),
            "password": TEST_PASSWORD,
        })
        self.assertEqual(status, 303)

        status, _ = self.request("/login.php")
        self.assertEqual(status, 303)

    def test_logout_rejects_missing_csrf(self):
        status, page = self.request("/login.php")
        self.assertEqual(status, 200)

        token = re.search(
            r'name="csrf"\s+value="([^"]+)"', page
        )
        self.assertIsNotNone(token)

        status, _ = self.request("/login.php", {
            "csrf": token.group(1),
            "password": TEST_PASSWORD,
        })
        self.assertEqual(status, 303)

        status, _ = self.request("/cafe-pilot.php", {
            "action": "logout",
        })
        self.assertEqual(status, 403)

        status, _ = self.request("/login.php")
        self.assertEqual(status, 303)

    def test_successful_logout(self):
        status, page = self.request("/login.php")
        self.assertEqual(status, 200)

        token = re.search(
            r'name="csrf"\s+value="([^"]+)"', page
        )
        self.assertIsNotNone(token)

        status, _ = self.request("/login.php", {
            "csrf": token.group(1),
            "password": TEST_PASSWORD,
        })
        self.assertEqual(status, 303)

        status, panel = self.request("/cafe-pilot.php")
        self.assertEqual(status, 200)

        logout_form = re.search(
            r'<form method="post">.*?name="csrf"\s+value="([^"]+)".*?'
            r'name="action"\s+value="logout"',
            panel,
            re.DOTALL,
        )
        self.assertIsNotNone(logout_form)

        status, _ = self.request("/cafe-pilot.php", {
            "csrf": logout_form.group(1),
            "action": "logout",
        })
        self.assertEqual(status, 303)

        cookies = self.last_headers.get_all("Set-Cookie", [])
        expired = [
            value for value in cookies
            if "PHPSESSID=" in value and
            ("expires=" in value.lower() or "max-age=0" in value.lower())
        ]
        self.assertTrue(expired, "Logout did not expire session cookie")

        status, _ = self.request("/login.php")
        self.assertEqual(status, 200)

        status, _ = self.request("/cafe-pilot.php")
        self.assertEqual(status, 303)

    def test_rate_limit_after_five_failures(self):
        status, page = self.request("/login.php")
        self.assertEqual(status, 200)

        token = re.search(
            r'name="csrf"\s+value="([^"]+)"', page
        )
        self.assertIsNotNone(token)

        for attempt in range(5):
            status, body = self.request("/login.php", {
                "csrf": token.group(1),
                "password": "wrong-password",
            })
            self.assertEqual(status, 200, f"Attempt {attempt + 1}")
            self.assertIn("Invalid credentials", body)

        status, body = self.request("/login.php", {
            "csrf": token.group(1),
            "password": TEST_PASSWORD,
        })
        self.assertEqual(status, 429)
        self.assertIn("Too many attempts", body)

    def test_invalid_password(self):
        status, page = self.request("/login.php")
        self.assertEqual(status, 200)

        token = re.search(
            r'name="csrf"\s+value="([^"]+)"', page
        )
        self.assertIsNotNone(token)

        status, body = self.request("/login.php", {
            "csrf": token.group(1),
            "password": "incorrect-password",
        })
        self.assertEqual(status, 200)
        self.assertIn("Invalid credentials", body)


if __name__ == "__main__":
    unittest.main()
