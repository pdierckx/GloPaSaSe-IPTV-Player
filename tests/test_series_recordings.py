"""series_recordings.py: title matching, rules and the schedules made from the guide."""
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

import series_recordings as sr
from epg import Programme
from recording_scheduler import programme_schedule

T0 = datetime(2026, 12, 11, 19, 0, tzinfo=timezone.utc)


def prog(minutes, length, title):
    start = T0 + timedelta(minutes=minutes)
    return Programme(start, start + timedelta(minutes=length), title, "")


class FakeGuide:
    state = "ready"

    def __init__(self, programmes):
        self.list = programmes
        self.asked = []

    def programmes(self, channel):
        self.asked.append(channel)
        return self.list


class SeriesRecordingTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "series.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_title_key(self):
        self.assertEqual(sr.title_key("Grey's Anatomy"), sr.title_key("GREYS  ANATOMY"))
        self.assertEqual(sr.title_key("Thuis!"), "thuis")
        self.assertEqual(sr.title_key("Één"), "een")
        self.assertNotEqual(sr.title_key("Thuis"), sr.title_key("Thuis Extra"))

    def test_rules_add_find_remove(self):
        channel = {"name": "BE| VRT 1", "tvg_id": "VRT1.be", "url": "http://h/live/u/p/1.ts"}
        rule = sr.add_rule(channel, "Thuis", self.path)
        self.assertEqual(rule["tvg_id"], "VRT1.be")
        sr.add_rule(channel, "THUIS", self.path)                       # same series: no second rule
        self.assertEqual(len(sr.load_rules(self.path)), 1)
        self.assertIsNotNone(sr.find_rule(sr.load_rules(self.path), "BE| VRT 1", "thuis"))
        self.assertIsNone(sr.find_rule(sr.load_rules(self.path), "BE| VRT 2", "Thuis"))
        sr.remove_rule("BE| VRT 1", "Thuis", self.path)
        self.assertEqual(sr.load_rules(self.path), [])

    def test_schedules_from_guide(self):
        rule = {"channel": "BE| VRT 1", "title": "Thuis", "url": "http://x"}
        programmes = [prog(-60, 30, "Thuis"),            # over: not recorded
                      prog(0, 30, "Thuis"), prog(30, 30, "Thuis"),   # back to back: one recording
                      prog(60, 60, "Journaal"),
                      prog(24 * 60, 30, "thuis")]        # tomorrow
        result = sr.rule_schedules(rule, programmes, T0 + timedelta(minutes=5))
        self.assertEqual(len(result), 2)
        first = result[0]
        self.assertTrue(first["series"])
        self.assertEqual((first["title"], first["url"], first["repeat"]), ("Thuis", "http://x", False))
        self.assertEqual(first["duration"], 2 + 60 + 5)             # 2 min before .. 5 min after both
        self.assertEqual(result[1]["duration"], 2 + 30 + 5)

    def test_existing_schedule_wins(self):
        rule = {"channel": "BE| VRT 1", "title": "Thuis"}
        p = prog(0, 30, "Thuis")
        manual = programme_schedule("BE| VRT 1", None, "Thuis", p.start, p.stop)
        self.assertEqual(sr.rule_schedules(rule, [p], T0, existing=[manual]), [])

    def test_schedules_need_rules_and_a_guide(self):
        guide = FakeGuide([prog(0, 30, "Thuis")])
        self.assertEqual(sr.schedules(guide, path=self.path, now=T0), [])
        sr.add_rule({"name": "BE| VRT 1", "tvg_id": "VRT1.be"}, "Thuis", self.path)
        self.assertEqual(len(sr.schedules(guide, path=self.path, now=T0)), 1)
        self.assertEqual(guide.asked[-1]["tvg_id"], "VRT1.be")
        guide.state = "loading"
        self.assertEqual(sr.schedules(guide, path=self.path, now=T0), [])
        guide.state = "ready"
        rule = sr.load_rules(self.path)[0]
        self.assertEqual(sr.next_broadcast(rule, guide, now=T0).start, T0)


if __name__ == "__main__":
    unittest.main()
