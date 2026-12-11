"""Radio: which Live.m3u entries count as radio stations (radio.py)."""
import unittest

from radio import is_radio, channel_is_radio

URL = "http://host/user/pass/{}"


class RadioTest(unittest.TestCase):
    def check(self, name, group, expected, sid="1", flagged=()):
        self.assertEqual(is_radio(name, group, URL.format(sid), set(flagged)), expected, (name, group))

    def test_category_and_name(self):
        self.check("NL| QMUSIC", "NL| RADIO LIVE", True)                  # by category
        self.check("T2| NPO RADIO 1 ᴿᴬᵂ", "NL| TELE2 RADIO ᴿᴬᵂ ᴳᴼᴸᴰ", True)
        self.check("UK-BBCI| BBC RADIO 1 DANCE", "UK| BBCI", True)          # by name
        self.check("T2| ACCENT FM ᴿᴬᵂ", "NL| TELE2 VERMAAK ᴿᴬᵂ ᴳᴼᴸᴰ", True)
        self.check("BE| QMUSIC (VLAANDEREN)", "BE| ALGEMEEN", True)
        self.check("BE| Radio 2 Antwerpen", "BE| ALGEMEEN", True)

    def test_not_radio(self):
        self.check("BE| VRT 1 HD", "BE| ALGEMEEN", False)
        self.check("T2| NPO 1 ᴿᴬᵂ", "NL| TELE2 VERMAAK ᴿᴬᵂ ᴳᴼᴸᴰ", False)
        self.check("TV| FM ᴿᴬᵂ", "US| TV ᴿᴬᵂ ⁶⁰ᶠᵖˢ", False)
        self.check("LIVE EVENT 28 - ONE WORLD RADIO Live from Tomorrowland 2026", "UK| PPV EVENTS", False)
        self.check("NL| GRAND PRIX RADIO F1", "NL| VIAPLAY SPORT", False)
        self.check("FloWrestling Radio Live", "US| FLO NETWORK", False)
        self.assertFalse(is_radio("EN - Radio Days (1987)", "EN| COMEDY", "http://host/movie/u/p/5.mkv", set()))

    def test_provider_flag(self):
        self.check("NL| RTV DRENTHE", "NL| REGIONAAL", False, sid="77")
        self.check("NL| RTV DRENTHE", "NL| REGIONAAL", True, sid="77", flagged={"77"})

    def test_cached_on_channel(self):
        ch = {"name": "NL| SKY RADIO", "group": "NL| RADIO LIVE", "url": URL.format(9)}
        self.assertTrue(channel_is_radio(ch, set()))
        self.assertIs(ch["_radio"], True)


if __name__ == "__main__":
    unittest.main()
