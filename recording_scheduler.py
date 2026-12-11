"""Background recorder for schedules.json.

Runs for the whole lifetime of the app (start screen and player alike), so scheduled
recordings fire no matter which window is open. It only *reads* schedules.json; the
player's scheduler dialog is what adds and deletes entries.
"""
import m3u
import error_log
import json
import math
import os
import subprocess
import threading
import time

from i18n import T
from datetime import datetime, timedelta

SCHEDULES_FILE = "schedules.json"
RECORDINGS_DIR = "Recordings"
LIVE_PLAYLIST = "Live.m3u"
# Minutes recorded before and after a programme chosen in the guide: broadcasts often
# start or end a little later than listed.
GUIDE_MARGIN_BEFORE = 2
GUIDE_MARGIN_AFTER = 5
# A recording whose stream drops is restarted (appending to the same file) until its end
# time: after these waits (seconds), the last one repeating. A file that stops growing for
# STALL_AFTER seconds counts as dropped; a recorder that ran HEALTHY_AFTER s starts at 2 s again.
RETRY_DELAYS = (2, 4, 8, 15, 30)
STALL_AFTER = 60
HEALTHY_AFTER = 60
# VLC log level for recordings: 0 errors, 1 + warnings, 2 + debug
MANUAL_MAX_HOURS = 6          # a recording started with ⏺ Record stops by itself after this
RUNNING = None                # the app's RecordingScheduler (set by start), for the player's ⏺ Record
VLC_LOG_LEVEL = 1
VLC_CANDIDATES = [
    r"C:\Program Files\VideoLAN\VLC\vlc.exe",
    r"C:\Program Files (x86)\VideoLAN\VLC\vlc.exe",
]


def get_vlc_path():
    for path in VLC_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


def recording_sout(filepath):
    """VLC --sout chain for a recording: video copied as is, audio re-encoded to AAC-LC.

    Some channels (e.g. CNN from this provider) label their AAC audio as 'AAC Main', which
    VLC plays fine but Windows' own players (Media Player, Films & TV) can't decode: the
    recording then plays without sound there. Re-encoding the audio gives a standard track."""
    dst = filepath.replace(os.sep, "/")
    return ('#transcode{acodec=mp4a,ab=192,channels=2,samplerate=48000}'
            f':std{{access=file,mux=ts,dst="{dst}"}}')


def safe_filename(name):
    return "".join(c for c in name if c.isalnum() or c in " -_").strip()


def current_occurrence(sched, now):
    """(start, end) of the latest occurrence that started at or before `now` (its first one
    when it hasn't started yet). A daily schedule at 20:00 asked at 09:00 gives yesterday's
    20:00, so `start <= now < end` tells whether one is running."""
    start = datetime.fromisoformat(sched["start_datetime"])
    if sched.get("repeat") and now >= start:
        start += timedelta(days=(now - start).days)
    end = start + timedelta(minutes=int(sched["duration"]))
    return start, end


def next_five_minutes(now):
    """Time pre-filled in the scheduler: the next 5-minute mark at least a minute away."""
    soon = now + timedelta(minutes=1)
    return (soon + timedelta(minutes=-soon.minute % 5)).replace(second=0, microsecond=0)


def is_over(start, duration, repeat, now):
    """A one-off schedule whose end has passed would never be recorded."""
    return not repeat and start + timedelta(minutes=duration) <= now


def afternoon_instead(start, duration, now):
    """For a morning time that is already over: the same time +12 h if that is still to come
    (02:40 typed for 14:40), else None."""
    afternoon = start + timedelta(hours=12)
    if start.hour < 12 and afternoon + timedelta(minutes=duration) > now:
        return afternoon
    return None


def programme_schedule(channel_name, url, title, start, stop):
    """Schedule entry that records a guide programme (start/stop: aware datetimes) with the
    GUIDE_MARGIN_* margins. One already running is recorded from now (see check_due)."""
    begin = start.astimezone().replace(tzinfo=None, second=0, microsecond=0)
    begin -= timedelta(minutes=GUIDE_MARGIN_BEFORE)
    end = stop.astimezone().replace(tzinfo=None) + timedelta(minutes=GUIDE_MARGIN_AFTER)
    schedule = {"channel": channel_name, "start_datetime": begin.isoformat(),
                "duration": math.ceil((end - begin).total_seconds() / 60), "repeat": False, "title": title}
    if url:
        schedule["url"] = url
    return schedule


def covering_schedule(schedules, channel_name, start, stop):
    """The schedule on this channel whose current occurrence covers start..stop (naive local), or None."""
    for sched in schedules:
        if sched.get("channel") != channel_name:
            continue
        try:
            begin, end = current_occurrence(sched, start)
        except (KeyError, ValueError, TypeError):
            continue
        if begin <= start and end >= stop:
            return sched
    return None


def find_stream_url(channel_name, playlist=None):
    """Stream URL of a channel by its display name (same name rule as the player's M3U parser)."""
    playlist = playlist or LIVE_PLAYLIST
    try:
        with open(playlist, encoding="utf-8", errors="ignore") as f:
            match = False
            for line in f:
                line = line.strip()
                if line.startswith("#EXTINF:"):
                    match = m3u.extinf_name(line) == channel_name
                elif match and line and not line.startswith("#"):
                    return line
    except OSError:
        pass
    return None


class RecordingScheduler:
    def __init__(self, poll_seconds=20):
        self.poll_seconds = poll_seconds
        self.notify = None          # optional callable(title, message); set while a window can show it
        # optional callable(schedules) -> more one-off schedules (series recording from the guide)
        self.extra_schedules = None
        self._active = {}           # occurrence key -> recording state (see _start_recording)
        self._handled = set()       # occurrence keys already started (or failed), never retried
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None

    # ---------- lifecycle ----------
    def start(self):
        global RUNNING
        RUNNING = self
        self._thread = threading.Thread(target=self._run, name="RecordingScheduler", daemon=True)
        self._thread.start()

    def shutdown(self):
        """Stop polling and end any recording still running (the VLC processes would outlive the app)."""
        self._stop.set()
        with self._lock:
            keys = list(self._active)
        for key in keys:
            self._finish(key)

    def _run(self):
        while not self._stop.is_set():
            try:
                self.check_due(datetime.now())
            except Exception as e:
                error_log.error("Scheduler error", e)
            self._stop.wait(self.poll_seconds)

    # ---------- scheduling ----------
    def load_schedules(self):
        try:
            with open(SCHEDULES_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    def check_due(self, now):
        """Start every schedule whose current occurrence is in progress and not yet handled.
        A recording whose start was missed (app not running) still records the remaining time.
        Extra schedules (series recordings) are skipped while their channel already records:
        a guide refresh that moves a running episode by a minute must not start it twice."""
        schedules = self.load_schedules()
        extra = []
        if self.extra_schedules:
            try:
                extra = self.extra_schedules(schedules)
            except Exception as e:
                error_log.error("Series recording error", e)
        for sched in schedules + extra:
            try:
                start, end = current_occurrence(sched, now)
                key = (sched["channel"], start.isoformat())
            except (KeyError, ValueError, TypeError):
                continue
            if start <= now < end and key not in self._handled:
                self._handled.add(key)
                if sched.get("series") and self._recording_channel(sched["channel"]):
                    continue
                self._start_recording(sched, key, end)

    def _recording_channel(self, channel):
        with self._lock:
            return any(rec["sched"].get("channel") == channel for rec in self._active.values())

    # ---------- recording ----------
    def _start_recording(self, sched, key, end):
        channel = sched["channel"]
        url = sched.get("url") or find_stream_url(channel)
        if not url:
            self._message("Recording Failed", T("Channel not found in {playlist}:\n{channel}", playlist=LIVE_PLAYLIST, channel=channel))
            return
        vlc_path = get_vlc_path()
        if not vlc_path:
            self._message("Recording Failed", T("VLC executable not found."))
            return

        recordings_dir = os.path.join(os.getcwd(), RECORDINGS_DIR)
        os.makedirs(recordings_dir, exist_ok=True)
        name = safe_filename(channel)
        if sched.get("title"):              # chosen in the guide: name the file after the programme
            name = f"{safe_filename(sched['title'])} - {name}"
        filename = f"{name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.ts"
        os.makedirs(error_log.log_dir(), exist_ok=True)
        rec = {
            "sched": sched, "url": url, "vlc_path": vlc_path, "end": end,
            "filepath": os.path.join(recordings_dir, filename),
            # VLC's own messages; on a drop or failure their tail is copied into errors.log
            # (that is where the reason is: HTTP 403/404, connection reset, codec trouble)
            "vlc_log": os.path.join(error_log.log_dir(), os.path.splitext(filename)[0] + ".vlc.log"),
            "process": None, "launched": 0.0, "retry": None, "attempt": 0, "drops": 0,
            "stalled": False, "segments": [], "segment": None,
        }
        seconds = max(1.0, (end - datetime.now()).total_seconds())
        rec["timer"] = threading.Timer(seconds, self._finish, args=[key])
        rec["timer"].daemon = True
        with self._lock:
            self._active[key] = rec
        if not self._launch(key, rec):
            with self._lock:
                self._active.pop(key, None)
            rec["timer"].cancel()
            return
        rec["timer"].start()
        if sched.get("manual"):
            self._message("Recording Started",
                          T("📼 {channel}\nuntil you stop it (at the latest {time})\n{file}",
                            channel=self._label(sched), time=end.strftime("%H:%M"), file=rec["filepath"]))
        else:
            self._message("Recording Started",
                          T("📼 {channel}\nuntil {time}\n{file}", channel=self._label(sched), time=end.strftime("%H:%M"), file=rec["filepath"]))

    # ---------- ⏺ Record in the player: from now until stopped ----------
    def start_manual(self, channel_name, url, title=None, now=None):
        """Record a channel from now until stop_manual (at most MANUAL_MAX_HOURS), in the
        background like a scheduled recording (restart after drops included). Returns the
        recording's key, or None if it could not start (the reason went to notify)."""
        now = (now or datetime.now()).replace(microsecond=0)
        sched = {"channel": channel_name, "url": url, "start_datetime": now.isoformat(),
                 "duration": MANUAL_MAX_HOURS * 60, "repeat": False, "manual": True}
        if title:
            sched["title"] = title
        key = ("manual", channel_name, now.isoformat())
        self._handled.add(key)
        self._start_recording(sched, key, now + timedelta(hours=MANUAL_MAX_HOURS))
        with self._lock:
            return key if key in self._active else None

    def stop_manual(self, key):
        """Stop a recording started with start_manual (in a thread: VLC gets 5 s to close the file)."""
        threading.Thread(target=self._finish, args=[key], daemon=True, name="RecordingStop").start()

    def manual_recordings(self):
        """[(key, channel name, started datetime)] of the recordings started with start_manual."""
        with self._lock:
            return [(key, rec["sched"]["channel"], datetime.fromisoformat(rec["sched"]["start_datetime"]))
                    for key, rec in self._active.items() if rec["sched"].get("manual")]

    @staticmethod
    def _label(sched):
        return " · ".join(filter(None, (sched.get("title"), sched.get("channel"))))

    def _launch(self, key, rec):
        """Start a VLC recorder for rec. The first one writes the recording itself; one started
        after a drop writes a part file (<file>.part2, …) that _finish joins onto it: VLC 3 on
        Windows ignores --sout-file-append and would overwrite the file."""
        part = len(rec["segments"]) + 1
        segment = rec["filepath"] if part == 1 else f"{rec['filepath']}.part{part}"
        rec["segments"].append(segment)
        try:
            os.remove(rec["vlc_log"])          # only this attempt's messages
        except OSError:
            pass
        cmd = [rec["vlc_path"], rec["url"],
               "--intf", "dummy",  # record in the background, no VLC window
               "--sout", recording_sout(segment),
               "--sout-keep", "--no-video-title-show", "--quiet",
               "--play-and-exit", "--no-loop", "--no-repeat",  # quit when the stream ends or fails
               "--no-media-library",
               "--file-logging", "--logfile", rec["vlc_log"], "--logmode", "text",
               "--log-verbose", str(VLC_LOG_LEVEL)]
        try:
            process = subprocess.Popen(cmd)
        except OSError as e:
            self._message("Recording Failed", T("Could not start VLC:\n{error}", error=e))
            return False
        rec.update(process=process, segment=segment, launched=time.time(), retry=None, stalled=False)
        threading.Thread(target=self._watch_process, args=(key, rec, process), daemon=True,
                         name="RecordingWatch").start()
        return True

    def _watch_process(self, key, rec, process):
        """Waits for this VLC to quit (stream refused, connection lost) and kills it when the
        file stops growing for STALL_AFTER (stream frozen while connected); then retries."""
        last_size, last_growth = -1, time.time()
        while True:
            try:
                process.wait(timeout=5)
                break
            except subprocess.TimeoutExpired:
                pass
            if rec.get("process") is not process or self._stop.is_set():
                return
            size = os.path.getsize(rec["segment"]) if os.path.exists(rec["segment"]) else 0
            if size != last_size:
                last_size, last_growth = size, time.time()
            elif time.time() - last_growth > STALL_AFTER:
                rec["stalled"] = True
                process.terminate()
        with self._lock:
            current = self._active.get(key) is rec and rec["process"] is process
        if current and not self._stop.is_set():
            self._dropped(key, rec, process)

    def _dropped(self, key, rec, process):
        """VLC quit before the end time: log why and start it again after a short wait."""
        ran = time.time() - rec["launched"]
        if ran >= HEALTHY_AFTER:
            rec["attempt"] = 0                 # it had been working: start again quickly
        rec["drops"] += 1
        delay = RETRY_DELAYS[min(rec["attempt"], len(RETRY_DELAYS) - 1)]
        rec["attempt"] += 1
        left = (rec["end"] - datetime.now()).total_seconds()
        reason = (f"no data for {STALL_AFTER} s" if rec["stalled"]
                  else f"VLC quit (exit code {process.returncode})")
        retrying = left > delay + 5
        self._log_entry(rec, f"Recording interrupted ({reason}) after {ran:.0f} s"
                        + (f"; retry {rec['attempt']} in {delay} s" if retrying else "; too close to the end, not retried"))
        if not retrying:
            return                              # the end timer finishes it
        if rec["attempt"] == 1:                 # tell once per outage, not on every retry
            self._message("Recording Interrupted",
                          T("{channel}: the stream dropped. Retrying until {time}…",
                            channel=self._label(rec["sched"]), time=rec["end"].strftime("%H:%M")), log=False)
        timer = threading.Timer(delay, self._retry, args=[key, rec])
        timer.daemon = True
        rec["retry"] = timer
        timer.start()

    def _retry(self, key, rec):
        with self._lock:              # held while launching: _finish can't slip in between
            if self._active.get(key) is rec and not self._stop.is_set():
                self._launch(key, rec)

    def _finish(self, key):
        with self._lock:
            rec = self._active.pop(key, None)
        if not rec:
            return
        rec["timer"].cancel()
        if rec["retry"]:
            rec["retry"].cancel()
        process = rec["process"]
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()

        filepath = rec["filepath"]
        self._join_parts(rec)
        size = os.path.getsize(filepath) if os.path.exists(filepath) else 0
        size_text = f"{size / (1024 * 1024):.1f}"
        details = "\n\n" + T("Details: {file}", file=error_log.log_path())
        if size <= 10000:
            self._log_entry(rec, "Recording failed: no usable file")
            self._message("Recording Failed", T("File empty or missing:\n{file}", file=filepath) + details, log=False)
        elif rec["drops"]:
            self._log_entry(rec, f"Recording finished with {rec['drops']} interruption(s), {size} bytes",
                            vlc_messages=False)
            self._message("Recording Finished",
                          T("✅ Recording saved!\n{file}\nSize: {size} MB", file=filepath, size=size_text)
                          + "\n" + T("The stream dropped {count}×; those moments are missing.", count=rec["drops"]))
        else:
            self._message("Recording Finished", T("✅ Recording saved!\n{file}\nSize: {size} MB", file=filepath, size=size_text))
        try:
            os.remove(rec["vlc_log"])
        except OSError:
            pass

    @staticmethod
    def _join_parts(rec):
        """Append the part files of later attempts to the recording (MPEG-TS can simply be
        concatenated; players see a timestamp jump at each join)."""
        filepath = rec["filepath"]
        for part in rec["segments"][1:]:
            if not os.path.exists(part):
                continue
            try:
                if os.path.getsize(part) > 0:
                    with open(filepath, "ab") as out, open(part, "rb") as src:
                        while chunk := src.read(4 * 1024 * 1024):
                            out.write(chunk)
                os.remove(part)
            except OSError as e:
                error_log.error(f"Could not join {os.path.basename(part)} to the recording", e)

    def _log_entry(self, rec, what, vlc_messages=True):
        """A recording event with its details for errors.log (the login is masked there)."""
        sched = rec["sched"]
        size = os.path.getsize(rec["filepath"]) if os.path.exists(rec["filepath"]) else 0
        lines = [f"{what}: {self._label(sched)}",
                 f"  file: {os.path.basename(rec['filepath'])} ({size} bytes)",
                 f"  schedule: start {sched.get('start_datetime')}, {sched.get('duration')} min"
                 + (", daily" if sched.get("repeat") else ""),
                 f"  stream: {rec['url']}"]
        if vlc_messages:
            tail = error_log.tail_of(rec["vlc_log"])
            lines.append("  VLC messages:" if tail else "  VLC messages: (none)")
            lines += ["    " + line for line in tail.splitlines()]
        error_log.write("\n".join(lines) + "\n")

    def active_recordings(self):
        with self._lock:
            return [(key[0], rec["filepath"]) for key, rec in self._active.items()]

    def _message(self, title, message, log=True):
        if log and ("fail" in title.lower() or "error" in title.lower()):
            error_log.error(f"[{title}] {message}")     # kept in Logs\errors.log
        notify = self.notify
        if not notify:
            return
        try:
            notify(title, message)
        except Exception:
            pass
