"""Background recorder for schedules.json.

Runs for the whole lifetime of the app (start screen and player alike), so scheduled
recordings fire no matter which window is open. It only *reads* schedules.json; the
player's scheduler dialog is what adds and deletes entries.
"""
import json
import math
import os
import subprocess
import threading

from i18n import T
from datetime import datetime, timedelta

SCHEDULES_FILE = "schedules.json"
RECORDINGS_DIR = "Recordings"
LIVE_PLAYLIST = "Live.m3u"
# Minutes recorded before and after a programme chosen in the guide: broadcasts often
# start or end a little later than listed.
GUIDE_MARGIN_BEFORE = 2
GUIDE_MARGIN_AFTER = 5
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
    """(start, end) of the occurrence of a schedule that is current or next as of `now`.
    Daily-repeating schedules move forward to today's occurrence once their first date has passed."""
    start = datetime.fromisoformat(sched["start_datetime"])
    if sched.get("repeat") and now >= start:
        start += timedelta(days=(now - start).days)
    end = start + timedelta(minutes=int(sched["duration"]))
    return start, end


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
                    match = line.split(",")[-1].strip() == channel_name
                elif match and line and not line.startswith("#"):
                    return line
    except OSError:
        pass
    return None


class RecordingScheduler:
    def __init__(self, poll_seconds=20):
        self.poll_seconds = poll_seconds
        self.notify = None          # optional callable(title, message); set while a window can show it
        self._active = {}           # occurrence key -> (process, filepath, timer)
        self._handled = set()       # occurrence keys already started (or failed), never retried
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None

    # ---------- lifecycle ----------
    def start(self):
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
                print(f"Scheduler error: {e}")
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
        A recording whose start was missed (app not running) still records the remaining time."""
        for sched in self.load_schedules():
            try:
                start, end = current_occurrence(sched, now)
                key = (sched["channel"], start.isoformat())
            except (KeyError, ValueError, TypeError):
                continue
            if start <= now < end and key not in self._handled:
                self._handled.add(key)
                self._start_recording(sched, key, end)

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
        filepath = os.path.join(recordings_dir, filename)
        cmd = [vlc_path, url,
               "--intf", "dummy",  # record in the background, no VLC window
               "--sout", recording_sout(filepath),
               "--sout-keep", "--no-video-title-show", "--quiet"]
        try:
            process = subprocess.Popen(cmd)
        except OSError as e:
            self._message("Recording Failed", T("Could not start VLC:\n{error}", error=e))
            return

        seconds = max(1.0, (end - datetime.now()).total_seconds())
        timer = threading.Timer(seconds, self._finish, args=[key])
        timer.daemon = True
        with self._lock:
            self._active[key] = (process, filepath, timer)
        timer.start()
        self._message("Recording Started",
                      T("📼 {channel}\nuntil {time}\n{file}", channel=" · ".join(filter(None, (sched.get("title"), channel))), time=end.strftime("%H:%M"), file=filepath))

    def _finish(self, key):
        with self._lock:
            entry = self._active.pop(key, None)
        if not entry:
            return
        process, filepath, timer = entry
        timer.cancel()
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()

        if os.path.exists(filepath) and os.path.getsize(filepath) > 10000:
            size_mb = os.path.getsize(filepath) / (1024 * 1024)
            self._message("Recording Finished", T("✅ Recording saved!\n{file}\nSize: {size} MB", file=filepath, size=f"{size_mb:.1f}"))
        else:
            self._message("Recording Failed", T("File empty or missing:\n{file}", file=filepath))

    def active_recordings(self):
        with self._lock:
            return [(key[0], path) for key, (_, path, _) in self._active.items()]

    def _message(self, title, message):
        notify = self.notify
        if not notify:
            # No player window open: only failures go to the console
            if "fail" in title.lower() or "error" in title.lower():
                print(f"[{title}] {message}")
            return
        try:
            notify(title, message)
        except Exception:
            pass
