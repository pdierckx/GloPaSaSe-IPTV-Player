"""Schedule times (recording_scheduler.py)."""
import unittest
from datetime import datetime, timedelta, timezone

import recording_scheduler as rs


def sched(start, duration=60, repeat=False, channel="BE| VRT 1"):
    return {"channel": channel, "start_datetime": start.isoformat(), "duration": duration, "repeat": repeat}


class OccurrenceTest(unittest.TestCase):
    start = datetime(2026, 12, 1, 20, 0)

    def test_one_off(self):
        self.assertEqual(rs.current_occurrence(sched(self.start), datetime(2026, 12, 5)),
                         (self.start, self.start + timedelta(minutes=60)))

    def test_daily_moves_to_today(self):
        now = datetime(2026, 12, 5, 20, 30)
        start, end = rs.current_occurrence(sched(self.start, repeat=True), now)
        self.assertEqual((start, end), (datetime(2026, 12, 5, 20, 0), datetime(2026, 12, 5, 21, 0)))

    def test_daily_before_todays_start_is_yesterdays(self):
        start, _ = rs.current_occurrence(sched(self.start, repeat=True), datetime(2026, 12, 5, 9, 0))
        self.assertEqual(start, datetime(2026, 12, 4, 20, 0))

    def test_daily_before_its_first_date(self):
        start, _ = rs.current_occurrence(sched(self.start, repeat=True), datetime(2026, 11, 20))
        self.assertEqual(start, self.start)

    def test_daily_across_midnight(self):
        late = datetime(2026, 12, 1, 23, 30)
        start, end = rs.current_occurrence(sched(late, duration=90, repeat=True), datetime(2026, 12, 5, 0, 30))
        self.assertEqual((start, end), (datetime(2026, 12, 4, 23, 30), datetime(2026, 12, 5, 1, 0)))


class SchedulerDueTest(unittest.TestCase):
    def test_check_due_starts_running_occurrences_once(self):
        now = datetime(2026, 12, 5, 20, 30)
        started = []

        class Recorder(rs.RecordingScheduler):
            def load_schedules(self):
                return [sched(datetime(2026, 12, 5, 20, 0)),                      # running: start
                        sched(datetime(2026, 12, 5, 21, 0)),                      # later
                        sched(datetime(2026, 12, 5, 18, 0)),                      # over
                        sched(datetime(2026, 12, 1, 20, 15), repeat=True, channel="daily"),
                        {"channel": "broken"}]

            def _start_recording(self, sched, key, end):
                started.append((sched["channel"], end))

        recorder = Recorder()
        recorder.check_due(now)
        recorder.check_due(now + timedelta(minutes=1))                            # not started twice
        self.assertEqual(started, [("BE| VRT 1", datetime(2026, 12, 5, 21, 0)),
                                   ("daily", datetime(2026, 12, 5, 21, 15))])


class DialogTimesTest(unittest.TestCase):
    def test_next_five_minutes(self):
        self.assertEqual(rs.next_five_minutes(datetime(2026, 12, 5, 14, 38, 30)), datetime(2026, 12, 5, 14, 40))
        self.assertEqual(rs.next_five_minutes(datetime(2026, 12, 5, 14, 39, 10)), datetime(2026, 12, 5, 14, 40))
        self.assertEqual(rs.next_five_minutes(datetime(2026, 12, 5, 14, 40, 0)), datetime(2026, 12, 5, 14, 45))
        self.assertEqual(rs.next_five_minutes(datetime(2026, 12, 5, 23, 58)), datetime(2026, 12, 6, 0, 0))

    def test_is_over(self):
        now = datetime(2026, 12, 5, 15, 0)
        self.assertTrue(rs.is_over(datetime(2026, 12, 5, 13, 0), 60, False, now))
        self.assertFalse(rs.is_over(datetime(2026, 12, 5, 14, 30), 60, False, now))     # still running
        self.assertFalse(rs.is_over(datetime(2026, 12, 5, 13, 0), 60, True, now))       # daily

    def test_afternoon_instead(self):
        now = datetime(2026, 12, 5, 14, 0)
        self.assertEqual(rs.afternoon_instead(datetime(2026, 12, 5, 2, 40), 30, now), datetime(2026, 12, 5, 14, 40))
        self.assertIsNone(rs.afternoon_instead(datetime(2026, 12, 5, 13, 0), 30, now))  # not a morning time
        self.assertIsNone(rs.afternoon_instead(datetime(2026, 12, 5, 1, 0), 30, now))   # 13:00 is over too


class GuideScheduleTest(unittest.TestCase):
    def test_programme_schedule_adds_margins(self):
        local = datetime(2026, 12, 5, 20, 0).astimezone()           # aware, local time zone
        start, stop = local.astimezone(timezone.utc), (local + timedelta(minutes=45)).astimezone(timezone.utc)
        s = rs.programme_schedule("BE| VRT 1", "http://x/1.ts", "Journaal", start, stop)
        self.assertEqual(datetime.fromisoformat(s["start_datetime"]),
                         datetime(2026, 12, 5, 20, 0) - timedelta(minutes=rs.GUIDE_MARGIN_BEFORE))
        self.assertEqual(s["duration"], 45 + rs.GUIDE_MARGIN_BEFORE + rs.GUIDE_MARGIN_AFTER)
        self.assertEqual((s["title"], s["url"], s["repeat"]), ("Journaal", "http://x/1.ts", False))

    def test_programme_schedule_rounds_odd_seconds_up(self):
        local = datetime(2026, 12, 5, 20, 0, 30).astimezone()
        s = rs.programme_schedule("C", None, "T", local, local + timedelta(minutes=10))
        self.assertEqual(datetime.fromisoformat(s["start_datetime"]).second, 0)
        self.assertNotIn("url", s)
        begin = datetime.fromisoformat(s["start_datetime"])
        self.assertGreaterEqual(begin + timedelta(minutes=s["duration"]),
                                (local + timedelta(minutes=10 + rs.GUIDE_MARGIN_AFTER)).replace(tzinfo=None))

    def test_covering_schedule(self):
        schedules = [sched(datetime(2026, 12, 5, 19, 0), duration=180), sched(datetime(2026, 12, 5, 19, 0), channel="other")]
        self.assertIs(rs.covering_schedule(schedules, "BE| VRT 1", datetime(2026, 12, 5, 20, 0),
                                           datetime(2026, 12, 5, 21, 0)), schedules[0])
        self.assertIsNone(rs.covering_schedule(schedules, "BE| VRT 1", datetime(2026, 12, 5, 21, 30),
                                               datetime(2026, 12, 5, 22, 30)))
        self.assertIsNone(rs.covering_schedule(schedules, "missing", datetime(2026, 12, 5, 20, 0),
                                               datetime(2026, 12, 5, 21, 0)))


class SoutTest(unittest.TestCase):
    def test_recording_sout_reencodes_audio_and_uses_forward_slashes(self):
        chain = rs.recording_sout("C:\\Rec\\a b.ts")
        self.assertIn("acodec=mp4a", chain)
        self.assertIn('dst="C:/Rec/a b.ts"', chain)


if __name__ == "__main__":
    unittest.main()
