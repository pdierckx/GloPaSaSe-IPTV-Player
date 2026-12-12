"""First start (player_welcome.py): reading a login from an M3U link, suggested countries."""
import unittest

import playlist_updater as pu


class WelcomeTest(unittest.TestCase):
    def test_login_from_link(self):
        self.assertEqual(pu.login_from_link("http://tv.example.com:8080/get.php?username=ann&password=x1&type=m3u_plus"),
                         ("http://tv.example.com:8080", "ann", "x1"))
        self.assertEqual(pu.login_from_link(" https://h/get.php "), ("https://h", "", ""))
        self.assertEqual(pu.login_from_link("not a link"), ("", "", ""))
        self.assertEqual(pu.login_from_link(""), ("", "", ""))

    def test_suggested_countries(self):
        available = {"NL", "BE", "UK", "US", "EN", "DE"}
        self.assertEqual(pu.suggested_countries("nl", available), {"NL", "BE", "EN"})
        self.assertEqual(pu.suggested_countries("de", available), {"DE", "EN"})       # no AT/CH here
        self.assertEqual(pu.suggested_countries("es", {"UK", "US"}), {"UK", "US"})    # defaults
        self.assertEqual(pu.suggested_countries("xx", {"FR"}), pu.COUNTRIES)          # nothing fits


if __name__ == "__main__":
    unittest.main()
