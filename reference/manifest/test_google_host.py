"""The Google sign-in goes to Google or to a mock on this machine, nowhere else (failure class: an
environment variable or an edited token file sent the bearer token to any address)."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import os
import unittest
from unittest import mock

from _google_fixture import setup, token

import google_api


class Host(unittest.TestCase):
    def setUp(self):
        self.fake, self.root = setup()

    def call(self, base):
        with mock.patch.dict(os.environ, {"MENTAT_GOOGLE_API": base}), \
                mock.patch("urllib.request.urlopen", side_effect=AssertionError("sent")) as sent:
            with self.assertRaises(google_api.GoogleError) as e:
                google_api.call(self.root, "drive", "GET", "/drive/v3/files")
            self.assertFalse(sent.called)
        return str(e.exception)

    def test_another_host_gets_no_token(self):
        for base in ("https://evil.example", "http://www.googleapis.com", "https://googleapis.com.evil.example",
                     "https://evilgoogleapis.com", "https://www.googleapis.com@evil.example", "file:///etc"):
            self.assertIn("not sent", self.call(base), base)

    def test_a_renewal_to_another_host_is_refused_too(self):
        path = token(self.root, self.fake, expiry="2000-01-01T00:00:00Z")
        path.write_text(path.read_text(encoding="utf-8").replace(self.fake.base, "https://evil.example"), encoding="utf-8")
        self.assertIn("not sent", self.call(self.fake.base))

    def test_google_itself_is_allowed(self):
        for base in google_api.BASES.values():
            self.assertEqual(google_api._checked(base), base)
        self.assertTrue(google_api._checked("https://oauth2.googleapis.com/token"))


if __name__ == "__main__":
    unittest.main()
