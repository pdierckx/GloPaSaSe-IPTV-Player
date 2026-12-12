"""Smaller fiddly pieces: log masking, MPEG-TS CRC, episode names, search ranking, recording names."""
import os
import tempfile
import time
import unittest

import error_log
import global_search
import series_catalog
import stream_share


class RedactTest(unittest.TestCase):
    def setUp(self):
        self.saved = error_log._secrets
        error_log._secrets = ["alice123", "s3cretpw"]

    def tearDown(self):
        error_log._secrets = self.saved

    def test_masks_logins(self):
        r = error_log.redact
        self.assertEqual(r("http://h:80/live/alice123/s3cretpw/1.ts"), "http://h:80/live/***/***/1.ts")
        self.assertEqual(r("http://h/movie/a/b/2.mkv"), "http://h/movie/***/***/2.mkv")
        self.assertEqual(r("get.php?username=x&password=y&type=m3u"), "get.php?username=***&password=***&type=m3u")
        self.assertEqual(r("http://u:p@h/x"), "http://***:***@h/x")
        self.assertEqual(r("bad password s3cretpw given"), "bad password *** given")


class TsTest(unittest.TestCase):
    def test_crc32_mpeg_check_value(self):
        self.assertEqual(stream_share._crc32_mpeg(b"123456789"), 0x0376E6E7)

    def test_timestamp_round_trip(self):
        buffer = bytearray(5)
        for value in (0, 1, 90000, (1 << 33) - 1):
            stream_share._write_ts(buffer, 0, value)
            self.assertEqual(stream_share._read_ts(buffer, 0), value)


class EpisodeTest(unittest.TestCase):
    def test_parse_episode(self):
        p = series_catalog.parse_episode
        self.assertEqual(p({"name": "EN - The Bear (2022) S02 E05"})[:3], ("EN - The Bear (2022)", 2, 5))
        self.assertEqual(p({"name": "EN - Bunt, The Riot (2026) S01 E01"})[0], "EN - Bunt, The Riot (2026)")
        self.assertEqual(p({"name": "A Documentary"}), ("A Documentary", 0, 0, ""))

    def test_group_series(self):
        eps = [{"name": f"EN - Show S01 E0{i}", "url": f"u{i}", "logo": ""} for i in (2, 1)]
        groups = series_catalog.group_series(eps + [{"name": "EN - Other S01 E01", "url": "x", "logo": ""}])
        self.assertEqual(len(groups), 2)


class SearchTest(unittest.TestCase):
    def setUp(self):
        self.index = global_search.SearchIndex()
        names = ["BE| Star Wars Docs", "EN - Star Wars (1977)", "EN - The Star Wars Holiday Special",
                 "EN - Wars of the Stars", "NL| Café Noir", "EN - Rogue One: A Star Wars Story"]
        entries = [{"kind": "Movies", "name": n, "group": "", "key": n, "episodes": 0} for n in names]
        self.index.entries = [(global_search.normalise(e["name"]),
                               global_search.normalise(global_search.bare_name(e["name"])), e) for e in entries]
        self.index.state = "ready"

    def names(self, query):
        return [e["name"] for e in self.index.search(query)["Movies"][0]]

    def test_prefix_first_then_word_starts_then_rest(self):
        found = self.names("star wars")
        self.assertEqual(found[:2], ["BE| Star Wars Docs", "EN - Star Wars (1977)"])  # shorter first
        self.assertEqual(set(found[2:]), {"EN - The Star Wars Holiday Special", "EN - Wars of the Stars",
                                          "EN - Rogue One: A Star Wars Story"})

    def test_accents_and_case_are_ignored(self):
        self.assertEqual(self.names("CAFE"), ["NL| Café Noir"])

    def test_all_words_must_match(self):
        self.assertEqual(self.names("star noir"), [])
        self.assertEqual(self.index.search("star", per_kind=2)["Movies"][1], 5)


class RecordingNamesTest(unittest.TestCase):
    def test_scan_parses_recorder_names(self):
        import recordings_view
        cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "Recordings"))
            for name in ("Journaal - BE VRT 1_20261205_200000.ts", "US CNN HD_20261204_150316.ts", "holiday.mp4",
                         "notes.txt"):
                with open(os.path.join(tmp, "Recordings", name), "wb") as f:
                    f.write(b"x")
            old = time.time() - 3600
            for name in os.listdir(os.path.join(tmp, "Recordings")):
                os.utime(os.path.join(tmp, "Recordings", name), (old, old))
            os.chdir(tmp)
            try:
                items = {r["file"]: r for r in recordings_view.scan()}
            finally:
                os.chdir(cwd)
        self.assertEqual(set(items), {"Journaal - BE VRT 1_20261205_200000.ts", "US CNN HD_20261204_150316.ts",
                                      "holiday.mp4"})
        guide = items["Journaal - BE VRT 1_20261205_200000.ts"]
        self.assertEqual((guide["title"], guide["channel"], guide["stamp"]),
                         ("Journaal", "BE VRT 1", "_20261205_200000"))
        self.assertEqual(items["US CNN HD_20261204_150316.ts"]["channel"], "US CNN HD")
        self.assertFalse(any(r["active"] for r in items.values()))



class TrackEntriesTest(unittest.TestCase):
    def test_audio_and_subtitles(self):
        from playback_overlay import track_entries
        tracks = [(-1, b"Disable"), (1, b"Track 1 - [English]"), (2, "Track 2 - [Dutch]")]
        self.assertEqual(track_entries(tracks, 2, allow_off=False),
                         [(1, "Track 1 - [English]", False), (2, "Track 2 - [Dutch]", True)])
        self.assertEqual(track_entries(tracks, -1, allow_off=True)[0], (-1, None, True))
        self.assertEqual(track_entries(None, -1, allow_off=True), [])


if __name__ == "__main__":
    unittest.main()
