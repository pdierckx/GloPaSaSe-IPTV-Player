"""Parental lock: PIN storage and checks, which items are locked, unlocking and relocking."""
import json
import os
import tempfile
import unittest

import parental_lock as pl

LIVE = {"name": "XX| Late", "group": "XX| NIGHT", "url": "http://h/u/p/1"}
OTHER = {"name": "BE| VRT 1", "group": "BE| GENERAL", "url": "http://h/u/p/2"}
MOVIE = {"name": "Horror", "group": "EN| HORROR", "url": "http://h/movie/u/p/3.mkv"}
EPISODE = {"name": "Show S01 E01", "group": "EN| ADULT SERIES", "url": "http://h/series/u/p/4.mkv"}
SERIES = {"name": "Show", "group": "EN| ADULT SERIES", "episodes": [EPISODE]}


class ParentalLockTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "parental_lock.json")
        self.lock = pl.ParentalLock(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_pin_is_hashed_and_checked(self):
        self.assertFalse(self.lock.has_pin)
        for bad in ("123", "123456789", "12a4", ""):
            with self.assertRaises(ValueError):
                self.lock.set_pin(bad)
        self.lock.set_pin("4321")
        with open(self.path, encoding="utf-8") as f:
            self.assertNotIn("4321", f.read())
        again = pl.ParentalLock(self.path)               # survives a restart
        self.assertTrue(again.check_pin("4321"))
        self.assertFalse(again.check_pin("1234"))
        self.assertEqual(again.failures, 1)

    def test_locked_items(self):
        self.lock.set_locked_groups("Live", ["XX| NIGHT"])
        self.assertFalse(self.lock.is_locked(LIVE))          # no PIN yet: not active
        self.lock.set_pin("0000")
        self.lock.set_locked_groups("Movies", ["EN| HORROR"])
        self.lock.set_locked_groups("Series", ["EN| ADULT SERIES"])
        self.assertTrue(self.lock.active)
        for item in (LIVE, MOVIE, EPISODE, SERIES):
            self.assertTrue(self.lock.is_locked(item), item["name"])
        self.assertFalse(self.lock.is_locked(OTHER))
        self.assertTrue(self.lock.is_locked({"catchup": True, "live_channel": LIVE, "url": "http://h/timeshift/x"}))
        self.assertFalse(self.lock.is_locked(dict(LIVE, recording=True)))
        # the same group name in another kind isn't locked
        self.assertFalse(self.lock.is_locked({"group": "XX| NIGHT", "url": "http://h/movie/u/p/9.mkv"}))
        self.assertTrue(self.lock.group_locked("Live", "XX| NIGHT"))

    def test_unlock_relock_remove(self):
        self.lock.set_pin("2468")
        self.lock.set_locked_groups("Live", ["XX| NIGHT"])
        self.assertFalse(self.lock.unlock("1111"))
        self.assertTrue(self.lock.is_locked(LIVE))
        self.assertTrue(self.lock.unlock("2468"))
        self.assertFalse(self.lock.is_locked(LIVE))
        self.lock.relock()
        self.assertTrue(self.lock.is_locked(LIVE))
        self.lock.remove()
        self.assertFalse(self.lock.enabled)
        with open(self.path, encoding="utf-8") as f:
            self.assertNotIn("pin_hash", json.load(f))

    def test_kind_of(self):
        self.assertEqual([pl.kind_of(x) for x in (LIVE, MOVIE, EPISODE, SERIES)],
                         ["Live", "Movies", "Series", "Series"])


if __name__ == "__main__":
    unittest.main()
