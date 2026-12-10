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
        return self.guide.match({"name": name, "tvg_id": tvg_id})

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


if __name__ == "__main__":
    unittest.main()
