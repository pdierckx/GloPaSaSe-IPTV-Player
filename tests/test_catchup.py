"""catchup.py: archive URLs, server time, listings and the cached archive list."""
import base64
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

import catchup
from catchup import ArchivedProgramme, catchup_url, parse_listings, server_offset, stream_id, to_server_time


def b64(text):
    return base64.b64encode(text.encode()).decode()


class CatchupTest(unittest.TestCase):
    def test_stream_id(self):
        self.assertEqual(stream_id("http://h:80/live/u/p/12345.ts"), "12345")
        self.assertEqual(stream_id("http://h/u/p/678"), "678")

    def test_server_offset_rounds_to_quarter_hours(self):
        utc = datetime(2026, 12, 11, 16, 13, 10, tzinfo=timezone.utc)
        self.assertEqual(server_offset("2026-12-11 17:13:53", utc), timedelta(hours=1))
        self.assertEqual(server_offset("2026-12-11 21:43:00", utc), timedelta(hours=5, minutes=30))
        self.assertEqual(server_offset(None, utc), timedelta(0))

    def test_to_server_time(self):
        utc = datetime(2026, 12, 11, 23, 30, tzinfo=timezone.utc)
        self.assertEqual(to_server_time(utc, timedelta(hours=1)), "2026-12-12 00:30")

    def test_url(self):
        self.assertEqual(catchup_url(("http://h:80", "u", "p"), "42", "2026-12-11 15:00", 61),
                         "http://h:80/timeshift/u/p/61/2026-12-11:15-00/42.ts")

    def test_parse_listings(self):
        data = {"epg_listings": [
            {"start": "2026-12-11 16:00:00", "start_timestamp": "1796655600", "stop_timestamp": "1796659200",
             "title": b64("Later"), "description": b64("Second"), "has_archive": 0},
            {"start": "2026-12-11 15:00:00", "start_timestamp": "1796652000", "stop_timestamp": "1796655600",
             "title": b64("News"), "description": b64("First"), "has_archive": 1},
            {"start": "x", "start_timestamp": "bad", "stop_timestamp": "1", "title": b64("Broken")},
        ]}
        items = parse_listings(data)
        self.assertEqual([p.title for p in items], ["News", "Later"])
        self.assertEqual((items[0].server_start, items[0].archived, items[0].desc), ("2026-12-11 15:00", True, "First"))
        self.assertFalse(items[1].archived)

    def test_archive_days_from_cache_and_play_channel(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = os.path.join(folder, "catchup.json")
            with open(cache, "w", encoding="utf-8") as f:
                json.dump({"days": {"42": 3}, "offset_minutes": 60, "fetched": 0}, f)
            archive = catchup.Archive(cache_file=cache, login=lambda: ("http://h", "u", "p"))
            channel = {"name": "UK| BBC 1", "url": "http://h/live/u/p/42.ts"}
            self.assertEqual(archive.archive_days(channel), 3)
            self.assertEqual(archive.archive_days({"name": "x", "url": "http://h/live/u/p/7.ts"}), 0)
            start = datetime(2026, 12, 11, 14, 0, tzinfo=timezone.utc)
            programme = ArchivedProgramme(start, start + timedelta(hours=1), "News", "", "2026-12-11 15:00", True)
            played = archive.play_channel(channel, programme)
            self.assertEqual(played["url"], "http://h/timeshift/u/p/61/2026-12-11:15-00/42.ts")
            self.assertTrue(played["catchup"])
            self.assertEqual(archive.archive_days(played), 0)          # no catch-up of a catch-up
            # a guide programme (no server time): converted with the offset
            from epg import Programme
            running = Programme(start, start + timedelta(minutes=30), "Now on", "")
            self.assertIn("/31/2026-12-11:15-00/42.ts", archive.play_channel(channel, running)["url"])


if __name__ == "__main__":
    unittest.main()
