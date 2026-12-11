"""EPG name keys and matching playlist channels to guide channels (epg.py)."""
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

import epg


def xmltv(channels, programmes):
    """A small XMLTV document; programmes: (channel id, start, stop, title) with aware datetimes."""
    fmt = "%Y%m%d%H%M%S %z"
    parts = ['<?xml version="1.0" encoding="UTF-8"?><tv>']
    for cid, names in channels.items():
        parts.append(f'<channel id="{cid}">' + "".join(f"<display-name>{n}</display-name>" for n in names)
                     + "</channel>")
    for cid, start, stop, title in programmes:
        parts.append(f'<programme start="{start.strftime(fmt)}" stop="{stop.strftime(fmt)}" channel="{cid}">'
                     f"<title>{title}</title></programme>")
    parts.append("</tv>")
    return "".join(parts)


class KeyTest(unittest.TestCase):
    def test_split_country(self):
        self.assertEqual(epg.split_country("BE| VRT 1 HD"), ("BE", "VRT 1 HD"))
        self.assertEqual(epg.split_country("UK - BBC One"), ("UK", "BBC One"))
        self.assertEqual(epg.split_country("CNN"), ("", "CNN"))

    def test_normalize_drops_quality_tags_and_brackets(self):
        self.assertEqual(epg.normalize("VRT 1 FHD (backup) [50fps]"), "vrt1")
        self.assertEqual(epg.normalize("Sky Sports Main Event 1080p HEVC"), "skysportmainevent")
        self.assertEqual(epg.normalize("BBC ONE ᴿᴬᵂ"), "bbc1")

    def test_channel_key(self):
        self.assertEqual(epg.channel_key("BE| VRT 1 HD"), epg.channel_key("BE - VRT One"))
        self.assertNotEqual(epg.channel_key("BE| VRT 1"), epg.channel_key("NL| VRT 1"))

    def test_parse_xmltv_time(self):
        t = epg.parse_xmltv_time("20261208200000 +0100")
        self.assertEqual(t.astimezone(timezone.utc), datetime(2026, 12, 8, 19, 0, tzinfo=timezone.utc))
        self.assertEqual(epg.parse_xmltv_time("20261208200000").tzinfo, timezone.utc)
        self.assertIsNone(epg.parse_xmltv_time("garbage"))

    def test_download_candidates_prefers_gzip(self):
        self.assertEqual(epg.download_candidates("https://x/epg.xml"), ["https://x/epg.xml.gz", "https://x/epg.xml"])
        self.assertEqual(epg.download_candidates("C:\\guide.xml"), ["C:\\guide.xml"])


class GuideTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        now = datetime.now(timezone.utc).replace(microsecond=0)
        cls.now = now
        hour = timedelta(hours=1)
        channels = {
            "vrt1.be": ["BE| VRT 1"],
            "itv1london.uk": ["UK| ITV1 London"],
            "itv1granada.uk": ["UK| ITV1 Granada Reports"],
            "cnn.us": ["CNN International"],
            "empty.be": ["BE| No Programmes"],
        }
        programmes = [
            ("vrt1.be", now - hour, now + hour, "Journaal"),
            ("vrt1.be", now + hour, now + 2 * hour, "Thuis"),
            ("vrt1.be", now - 3 * hour, now - 2 * hour, "Earlier"),
            ("itv1london.uk", now - hour, now + hour, "London News"),
            ("itv1granada.uk", now - hour, now + hour, "Granada News"),
            ("cnn.us", now - hour, now + hour, "CNN Newsroom"),
            ("cnn.us", now - hour, now + hour, "No Data"),
            ("vrt1.be", now + timedelta(days=10), now + timedelta(days=10, hours=1), "Too far ahead"),
        ]
        cls.tmp = tempfile.TemporaryDirectory()
        cls.cwd = os.getcwd()
        os.chdir(cls.tmp.name)                  # a failed load writes Logs\errors.log here
        path = os.path.join(cls.tmp.name, "guide.xml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(xmltv(channels, programmes))
        cls.guide = epg.EpgGuide()
        cls.guide._load(path)

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls.cwd)
        cls.tmp.cleanup()

    def match(self, name, tvg_id=""):
        """The matched channel's id in its own guide (without the source number)."""
        found = self.guide.match({"name": name, "tvg_id": tvg_id})
        return found.split(":", 1)[1] if found else None

    def test_loaded(self):
        self.assertEqual(self.guide.state, "ready", self.guide.error)

    def test_tvg_id_wins_case_insensitively(self):
        self.assertEqual(self.match("Something else", "VRT1.BE"), "vrt1.be")

    def test_country_and_name(self):
        self.assertEqual(self.match("BE| VRT 1 HD"), "vrt1.be")
        self.assertEqual(self.match("BE - VRT One FHD"), "vrt1.be")

    def test_other_country_does_not_match(self):
        self.assertIsNone(self.match("NL| VRT 1"))

    def test_regional_variant_takes_the_shortest(self):
        self.assertEqual(self.match("UK| ITV 1"), "itv1london.uk")

    def test_name_without_country(self):
        self.assertEqual(self.match("CNN International HD"), "cnn.us")

    def test_channels_without_programmes_are_not_indexed(self):
        self.assertIsNone(self.match("BE| No Programmes"))

    def test_now_next_and_window(self):
        current, upcoming = self.guide.now_next({"name": "BE| VRT 1"}, self.now)
        self.assertEqual((current.title, upcoming.title), ("Journaal", "Thuis"))
        titles = [p.title for p in self.guide.upcoming({"name": "BE| VRT 1"}, self.now)]
        self.assertEqual(titles, ["Journaal", "Thuis"])           # past and >3 days ahead left out

    def test_no_data_filler_is_dropped(self):
        titles = [p.title for p in self.guide.programmes({"name": "CNN International"})]
        self.assertEqual(titles, ["CNN Newsroom"])



class TwoGuidesTest(unittest.TestCase):
    """The provider's guide (an extra source, matched by tvg-id) combined with the online one."""

    def setUp(self):
        now = self.now = datetime.now(timezone.utc).replace(microsecond=0)
        hour = timedelta(hours=1)
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)
        self.provider = os.path.join(self.tmp.name, "provider.xml")
        with open(self.provider, "w", encoding="utf-8") as f:
            f.write(xmltv({"VRT1.be": ["VRT 1"], "Sporza.be": ["Sporza"]},
                          [("VRT1.be", now - hour, now + hour, "Provider Journaal"),
                           ("Sporza.be", now - hour, now + hour, "Football")]))
        self.online = os.path.join(self.tmp.name, "online.xml")
        with open(self.online, "w", encoding="utf-8") as f:
            f.write(xmltv({"vrt1.be": ["BE| VRT 1"], "een.be": ["BE| Een"]},
                          [("vrt1.be", now - hour, now + hour, "Online Journaal"),
                           ("een.be", now - hour, now + hour, "Thuis")]))

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def title(self, guide, name, tvg_id=""):
        current, _ = guide.now_next({"name": name, "tvg_id": tvg_id}, self.now)
        return current.title if current else None

    def test_both_guides_are_used(self):
        guide = epg.EpgGuide(extra_sources=lambda: [self.provider])
        guide._load(self.online)
        self.assertEqual(self.title(guide, "BE| Sporza HD", "Sporza.be"), "Football")   # provider only
        self.assertEqual(self.title(guide, "BE| Een HD"), "Thuis")                        # online only
        # same id in both: the provider's guide wins a tvg-id match
        self.assertEqual(self.title(guide, "BE| VRT 1 HD", "vrt1.BE"), "Provider Journaal")

    def test_a_failing_source_is_skipped(self):
        guide = epg.EpgGuide(extra_sources=lambda: [os.path.join(self.tmp.name, "missing.xml")])
        guide._load(self.online)
        self.assertEqual(guide.state, "ready")
        self.assertEqual(self.title(guide, "BE| Een"), "Thuis")

    def test_no_provider_login(self):
        guide = epg.EpgGuide(extra_sources=lambda: [])
        guide._load(self.provider)
        self.assertEqual(self.title(guide, "x", "Sporza.be"), "Football")


class OpenEpgTest(unittest.TestCase):
    """open-epg guides: names ending in the country, kept a day (daily_copy)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def test_suffix_to_prefix(self):
        self.assertEqual(epg.suffix_to_prefix("AB3.be"), "BE| AB3")
        self.assertEqual(epg.suffix_to_prefix("5USA +1.uk"), "UK| 5USA +1")
        self.assertEqual(epg.suffix_to_prefix("Sky News.gb"), "UK| Sky News")
        self.assertEqual(epg.suffix_to_prefix("BBC One"), "BBC One")

    def test_daily_source_matches_by_country(self):
        now = datetime.now(timezone.utc).replace(microsecond=0)
        hour = timedelta(hours=1)
        kept = os.path.join(epg.CACHE_DIR, "belgium.xml.gz")
        os.makedirs(epg.CACHE_DIR)
        import gzip
        with gzip.open(kept, "wt", encoding="utf-8") as f:     # a fresh copy: nothing is downloaded
            f.write(xmltv({"AB3.be": ["AB3.be"]}, [("AB3.be", now - hour, now + hour, "Film")]))
        online = os.path.join(self.tmp.name, "online.xml")
        with open(online, "w", encoding="utf-8") as f:
            f.write(xmltv({"een.be": ["BE| Een"]}, [("een.be", now - hour, now + hour, "Thuis")]))
        guide = epg.EpgGuide(daily=lambda: ["http://127.0.0.1:9/files/belgium.xml.gz"])
        guide._load(online)
        current, _ = guide.now_next({"name": "BE| AB3 HD"}, now)
        self.assertEqual(current.title, "Film")
        self.assertEqual(guide.now_next({"name": "NL| AB3"}, now)[0], None)

    def test_only_channels_the_playlist_can_use(self):
        now = datetime.now(timezone.utc).replace(microsecond=0)
        hour = timedelta(hours=1)
        with open("Live.m3u", "w", encoding="utf-8") as f:
            f.write('#EXTM3U\n#EXTINF:-1 tvg-id="x.us" group-title="US| NEWS",US| CNN HD\nhttp://h/1\n'
                    '#EXTINF:-1 group-title="UK| GENERAL",UK| ITV 1\nhttp://h/2\n')
        keys = epg.PlaylistKeys("Live.m3u")
        self.assertTrue(keys.load())
        self.assertTrue(keys.wanted("CNN.us", ["US| CNN"]))
        self.assertTrue(keys.wanted("X.US", ["US| Something else"]))            # by tvg-id
        self.assertTrue(keys.wanted("ITV1London.uk", ["UK| ITV1 London"]))      # regional variant
        self.assertFalse(keys.wanted("KXYZ.us", ["US| KXYZ Local"]))
        self.assertFalse(keys.wanted("CNN.uk", ["BE| CNN"]))
        self.assertFalse(epg.PlaylistKeys("missing.m3u").load())
        path = os.path.join(self.tmp.name, "us.xml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(xmltv({"CNN.us": ["CNN.us"], "KXYZ.us": ["KXYZ Local.us"]},
                          [("CNN.us", now - hour, now + hour, "Newsroom"),
                           ("KXYZ.us", now - hour, now + hour, "Local news")]))
        names, programmes = epg.EpgGuide()._parse(path, now, rename=epg.suffix_to_prefix, wanted=keys.wanted)
        self.assertEqual(list(programmes), ["CNN.us"])
        self.assertEqual(names["CNN.us"], ["US| CNN"])

    def test_daily_copy_age(self):
        url = "http://127.0.0.1:9/files/netherlands.xml.gz"      # nothing listens there
        with self.assertRaises(Exception):
            epg.daily_copy(url)                                  # no copy yet, download fails
        os.makedirs(epg.CACHE_DIR, exist_ok=True)
        path = os.path.join(epg.CACHE_DIR, "netherlands.xml.gz")
        with open(path, "wb") as f:
            f.write(b"old")
        self.assertEqual(epg.daily_copy(url), path)              # fresh: no download tried
        later = os.path.getmtime(path) + 2 * epg.DAILY_EVERY.total_seconds()
        import error_log
        logged = []
        original, error_log.error = error_log.error, lambda message, exc=None: logged.append(message)
        try:
            self.assertEqual(epg.daily_copy(url, now=later), path)   # stale, download fails: old copy
        finally:
            error_log.error = original
        self.assertEqual(len(logged), 1)


if __name__ == "__main__":
    unittest.main()
