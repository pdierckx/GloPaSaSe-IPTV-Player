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


    def test_series_schedules_join_and_skip_a_recording_channel(self):
        now = datetime(2026, 12, 5, 20, 30)
        started = []

        class Recorder(rs.RecordingScheduler):
            def load_schedules(self):
                return [sched(datetime(2026, 12, 5, 20, 0))]                      # BE| VRT 1, running

            def _start_recording(self, sched, key, end):
                started.append(sched.get("title") or sched["channel"])
                self._active[key] = {"sched": sched}

        recorder = Recorder()
        seen = []

        def extra(existing):
            seen.append(len(existing))
            return [dict(sched(datetime(2026, 12, 5, 20, 10)), series=True, title="Same channel"),
                    dict(sched(datetime(2026, 12, 5, 20, 10), channel="BE| VRT 2"), series=True, title="Thuis")]

        recorder.extra_schedules = extra
        recorder.check_due(now)
        self.assertEqual(started, ["BE| VRT 1", "Thuis"])     # VRT 1 records already: no second recorder
        self.assertEqual(seen, [1])
        recorder.extra_schedules = lambda existing: 1 / 0      # an error is logged, schedules go on
        import error_log
        logged = []
        real = error_log.error
        error_log.error = lambda *a, **k: logged.append(a)
        try:
            recorder.check_due(now)
        finally:
            error_log.error = real
        self.assertEqual(len(logged), 1)


class ManualRecordingTest(unittest.TestCase):
    def test_start_and_stop(self):
        import os
        import tempfile
        messages = []

        class Recorder(rs.RecordingScheduler):
            def _launch(self, key, rec):              # no VLC: write a file as it would
                with open(rec["filepath"], "wb") as f:
                    f.write(b"\x47" * 20000)
                rec.update(process=None, segment=rec["filepath"])
                rec["segments"].append(rec["filepath"])
                return True

        old_cwd, real_vlc = os.getcwd(), rs.get_vlc_path
        with tempfile.TemporaryDirectory() as folder:
            os.chdir(folder)
            rs.get_vlc_path = lambda: "vlc.exe"
            try:
                recorder = Recorder()
                recorder.notify = lambda title, message: messages.append(title)
                now = datetime(2026, 12, 11, 20, 0, 5)
                key = recorder.start_manual("BE| VRT 1", "http://x/1.ts", now=now)
                self.assertEqual(recorder.manual_recordings(), [(key, "BE| VRT 1", now)])
                rec = recorder._active[key]
                self.assertEqual(rec["end"], now + timedelta(hours=rs.MANUAL_MAX_HOURS))
                recorder.check_due(now + timedelta(minutes=1))      # schedules don't touch it
                self.assertEqual(len(recorder._active), 1)
                recorder._finish(key)                                # what stop_manual runs
                self.assertEqual(recorder.manual_recordings(), [])
                self.assertEqual(messages, ["Recording Started", "Recording Finished"])
                self.assertTrue(rec["timer"].finished.is_set() or not rec["timer"].is_alive())
                rs.get_vlc_path = lambda: None                       # no VLC: no recording
                self.assertIsNone(recorder.start_manual("BE| VRT 1", "http://x/1.ts"))
                self.assertEqual(messages[-1], "Recording Failed")
            finally:
                rs.get_vlc_path = real_vlc
                os.chdir(old_cwd)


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
