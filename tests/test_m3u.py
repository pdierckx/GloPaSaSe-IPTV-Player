"""M3U parsing (m3u.py) and the places that rely on the same name rule."""
import os
import tempfile
import unittest

import m3u

PLAYLIST = """#EXTM3U
#EXTINF:-1 tvg-id="vrt1.be" tvg-name="BE| VRT 1" tvg-logo="http://img/vrt1.png" group-title="|BE| GENERAL",BE| VRT 1 HD
http://host/live/u/p/1.ts
#EXTINF:-1 tvg-id="" tvg-logo="" group-title="PRIME| CLASSICS",PRIME| MURDER, SHE WROTE ᴿᴬᵂ
#EXTVLCOPT:http-user-agent=Test
http://host/live/u/p/2.ts
#EXTINF:-1 group-title="EN | MOVIES, 1990s",EN - Schindler's List (1993) LIAM NEESON, STEVEN SPIELBERG
http://host/movie/u/p/3.mkv

#EXTINF:-1,No attributes at all
http://host/live/u/p/4.ts
#EXTINF:-1 tvg-id="lost",Entry without a stream URL
#EXTINF:0 TVG-LOGO="http://img/x.png" Group-Title="Mixed Case",Mixed Case Keys
http://host/live/u/p/5.ts
"""


class ParseTest(unittest.TestCase):
    def setUp(self):
        self.channels = m3u.parse(PLAYLIST.splitlines())
        self.by_name = {ch["name"]: ch for ch in self.channels}

    def test_entries_and_urls(self):
        self.assertEqual([ch["url"][-4:] for ch in self.channels], ["1.ts", "2.ts", "3.mkv"[-4:], "4.ts", "5.ts"])

    def test_attributes(self):
        vrt = self.by_name["BE| VRT 1 HD"]
        self.assertEqual(vrt["tvg_id"], "vrt1.be")
        self.assertEqual(vrt["logo"], "http://img/vrt1.png")
        self.assertEqual(vrt["group"], "|BE| GENERAL")

    def test_name_may_contain_commas(self):
        self.assertIn("PRIME| MURDER, SHE WROTE ᴿᴬᵂ", self.by_name)
        self.assertIn("EN - Schindler's List (1993) LIAM NEESON, STEVEN SPIELBERG", self.by_name)

    def test_quoted_attribute_may_contain_commas(self):
        movie = self.by_name["EN - Schindler's List (1993) LIAM NEESON, STEVEN SPIELBERG"]
        self.assertEqual(movie["group"], "EN | MOVIES, 1990s")

    def test_missing_attributes(self):
        plain = self.by_name["No attributes at all"]
        self.assertEqual((plain["logo"], plain["tvg_id"], plain["group"]), (None, None, "Uncategorized"))
        self.assertEqual(self.by_name["PRIME| MURDER, SHE WROTE ᴿᴬᵂ"]["logo"], "")

    def test_attribute_keys_are_case_insensitive(self):
        mixed = self.by_name["Mixed Case Keys"]
        self.assertEqual((mixed["logo"], mixed["group"]), ("http://img/x.png", "Mixed Case"))

    def test_entry_without_url_is_skipped(self):
        self.assertNotIn("Entry without a stream URL", self.by_name)

    def test_unusual_line_falls_back_to_last_comma(self):
        self.assertEqual(m3u.extinf_name('#EXTINF:-1 odd=unquoted,value,Name'), "Name")


class SameNameEverywhereTest(unittest.TestCase):
    """Favourites and schedules store channel names: every reader must agree."""

    def test_recorder_finds_a_channel_with_a_comma(self):
        from recording_scheduler import find_stream_url
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "Live.m3u")
            with open(path, "w", encoding="utf-8") as f:
                f.write(PLAYLIST)
            self.assertTrue(find_stream_url("PRIME| MURDER, SHE WROTE ᴿᴬᵂ", path).endswith("/2.ts"))
            self.assertIsNone(find_stream_url("SHE WROTE ᴿᴬᵂ", path))

    def test_updater_country_filter_uses_the_full_name(self):
        from playlist_updater import is_wanted
        line = '#EXTINF:-1 group-title="Films",EN - Crazy, Stupid, Love (2011)'
        self.assertTrue(is_wanted(line, {"EN"}))
        self.assertFalse(is_wanted(line, {"NL"}))

    def test_search_index_reads_full_names(self):
        import global_search
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "Movies.m3u")
            with open(path, "w", encoding="utf-8") as f:
                f.write(PLAYLIST)
            names = [e["name"] for e in global_search.SearchIndex._read("Movies", path)]
        self.assertIn("EN - Schindler's List (1993) LIAM NEESON, STEVEN SPIELBERG", names)


if __name__ == "__main__":
    unittest.main()
