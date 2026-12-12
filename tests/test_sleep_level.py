"""Sleep timer and even volume (sleep_timer.py, volume_level.py)."""
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

import sleep_timer
import volume_level as vl

NOW = datetime(2026, 12, 12, 22, 0, tzinfo=timezone.utc)
S = timedelta(seconds=1)


class SleepTimerTest(unittest.TestCase):
    def test_deadline(self):
        self.assertEqual(sleep_timer.deadline(30, NOW), NOW + timedelta(minutes=30))
        end = NOW + timedelta(minutes=40)
        self.assertEqual(sleep_timer.deadline(sleep_timer.END, NOW, programme_end=end), end)
        self.assertEqual(sleep_timer.deadline(sleep_timer.END, NOW, end, remaining_ms=600000),
                         NOW + timedelta(minutes=10))              # a video's time left wins
        self.assertIsNone(sleep_timer.deadline(sleep_timer.END, NOW))
        self.assertIsNone(sleep_timer.deadline(sleep_timer.END, NOW, programme_end=NOW - S))

    def test_minutes_left(self):
        self.assertEqual(sleep_timer.minutes_left(NOW + 61 * S, NOW), 2)
        self.assertEqual(sleep_timer.minutes_left(NOW + 5 * S, NOW), 1)
        self.assertEqual(sleep_timer.minutes_left(NOW - S, NOW), 0)

    def test_tick_warns_once_fades_and_stops(self):
        timer = sleep_timer.SleepTimer()
        self.assertIsNone(timer.tick(NOW))
        timer.set(NOW + timedelta(minutes=2))
        self.assertIsNone(timer.tick(NOW))
        self.assertEqual(timer.tick(NOW + 61 * S), "warn")
        self.assertIsNone(timer.tick(NOW + 62 * S))
        self.assertEqual(timer.tick(NOW + 110 * S), "fade")
        self.assertAlmostEqual(timer.fade(NOW + 110 * S), 0.5)
        self.assertEqual(timer.fade(NOW), 1.0)
        self.assertEqual(timer.tick(NOW + 120 * S), "stop")
        self.assertFalse(timer.on)
        self.assertEqual(timer.fade(NOW + 200 * S), 1.0)             # off: full volume again

    def test_extend(self):
        timer = sleep_timer.SleepTimer()
        timer.set(NOW + 30 * S)
        timer.tick(NOW)                                               # warned
        timer.extend(NOW)
        self.assertEqual(timer.at, NOW + 30 * S + sleep_timer.EXTEND)
        self.assertFalse(timer.warned)                                # warns again later


class LevelTest(unittest.TestCase):
    def test_scaled_volume(self):
        self.assertEqual(vl.scaled_volume(80, 0), 80)
        self.assertEqual(vl.scaled_volume(100, -12), 63)             # amplitude (v/100)³: -12 dB
        self.assertEqual(vl.scaled_volume(0, 6), 0)
        self.assertEqual(vl.scaled_volume(100, 60, maximum=200), 200)

    def test_wanted_gain_limits(self):
        self.assertEqual(vl.wanted_gain(vl.TARGET_DB), 0)
        self.assertEqual(vl.wanted_gain(0), -vl.MAX_CUT + 2)          # -10 dB target: 10 dB down
        self.assertEqual(vl.wanted_gain(-60), vl.MAX_BOOST)

    def feed(self, leveller, db, seconds):
        for _ in range(int(seconds * 10)):
            leveller.add(10 ** (db / 20))

    def test_new_loud_channel_goes_down_quickly(self):
        lev = vl.Leveller()
        self.feed(lev, -2, 2)
        self.assertEqual(lev.update(), 0.0)                          # too little sound yet
        self.feed(lev, -2, 2)
        for _ in range(6):
            lev.update()
        self.assertAlmostEqual(lev.gain, -8, places=5)               # 1.5 dB/s to the 8 dB it needs

    def test_known_channel_starts_at_its_level_and_moves_slowly(self):
        lev = vl.Leveller(gain=-8)
        self.assertEqual(lev.gain, -8)
        self.feed(lev, -10, 10)                                      # a quiet scene: wants 0 dB
        lev.update()
        lev.update()
        self.assertAlmostEqual(lev.gain, -5.0, places=5)             # > 6 dB off: fast, then …
        lev.update()
        self.assertAlmostEqual(lev.gain, -4.75, places=5)            # … slow steps

    def test_silence_is_ignored(self):
        lev = vl.Leveller()
        self.feed(lev, -80, 20)
        self.assertIsNone(lev.level())
        self.assertEqual(lev.update(), 0.0)

    def test_store(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "levels.json")
            store = vl.LevelStore(path)
            self.assertIsNone(store.get("NL| RADIO 538"))
            store.set("NL| RADIO 538", -7.04)
            store.save()
            self.assertEqual(vl.LevelStore(path).get("NL| RADIO 538"), -7.0)
            with open(path, "w") as f:
                f.write("not json")
            self.assertEqual(vl.LevelStore(path).levels, {})


if __name__ == "__main__":
    unittest.main()
