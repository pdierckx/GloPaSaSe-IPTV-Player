"""Downloading movies and episodes to the disk, one at a time, in the background.

The provider serves VOD as plain files (/movie/<user>/<pass>/<id>.mkv), so a download is a
copy of that file, resumed with an HTTP Range request after a pause, a dropped connection or
a restart of the app (the data arrives in <file>.part, renamed when complete).

downloads.json (CWD) lists the jobs by stream id ("movie/123", as watch_history.watch_key)
and extension, never the URL (it holds the login): the URL is rebuilt from the provider login
when a download starts. Files go to Downloads/Movies/<title>.<ext> and
Downloads/Series/<series>/S01E03 <title>.<ext>.

Most subscriptions allow one or two connections at a time. With a limit below 2 (from the
provider's account info), downloading waits while the player streams from the provider or a
scheduled recording runs (`streaming`, `hold_checks`), and continues afterwards.
"""
import json
import os
import re
import shutil
import threading
import time
from collections import deque
from datetime import datetime

import error_log
from i18n import T
from series_catalog import parse_episode
from watch_history import item_key

STATE_FILE = "downloads.json"
DOWNLOAD_DIR = "Downloads"
CHUNK = 256 * 1024
MIN_FREE = 1 << 30                 # leave 1 GB free on the disk
RETRY_DELAYS = (5, 15, 30, 60, 120)
GIVE_UP_AFTER = 8                  # failed attempts in a row without any new data
SAVE_EVERY = 10                    # s, progress written to downloads.json while downloading
NIGHT = (1, 7)                     # hours: "only at night" downloads from 01:00 to 07:00

# Status of a job
QUEUED, DOWNLOADING, WAITING, PAUSED, DONE, FAILED = "queued", "downloading", "waiting", "paused", "done", "failed"
UNFINISHED = (QUEUED, DOWNLOADING, WAITING, PAUSED, FAILED)

_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
_NAME_PREFIX = re.compile(r"^\s*(\|?[A-Z]{2,5}\|\s*|[A-Z]{2,5}\s*[-|:]\s+)")


def safe_name(text, limit=120):
    """A file or folder name Windows accepts: no reserved characters or names, no trailing
    dots/spaces, at most `limit` characters."""
    name = _BAD_CHARS.sub(" ", text or "")
    name = re.sub(r"\s+", " ", name).strip(" .")[:limit].strip(" .")
    if not name:
        return "Untitled"
    if name.split(".")[0].upper() in _RESERVED:
        name = "_" + name
    return name


def clean_title(name):
    """'EN - The King's Speech (2010)' -> "The King's Speech (2010)"."""
    return _NAME_PREFIX.sub("", name or "", count=1).strip() or (name or "").strip()


def extension(url):
    ext = os.path.splitext(url.split("?", 1)[0])[1].lower().lstrip(".")
    return ext if ext.isalnum() and len(ext) <= 5 else "mp4"


def relative_path(channel):
    """Where a movie or episode is saved, relative to the data folder."""
    ext = extension(channel.get("url", ""))
    if (item_key(channel) or "").startswith("series/"):
        series, season, episode, rest = parse_episode(channel)
        name = f"S{season:02d}E{episode:02d}" + (f" {rest}" if rest else "") if season or episode \
            else clean_title(channel.get("name"))
        return os.path.join(DOWNLOAD_DIR, "Series", safe_name(clean_title(series)), f"{safe_name(name)}.{ext}")
    return os.path.join(DOWNLOAD_DIR, "Movies", f"{safe_name(clean_title(channel.get('name')))}.{ext}")


def stream_url(key, ext, login):
    """The provider URL of a stream id ('movie/123') for login (host, user, password)."""
    host, user, password = login
    kind, stream_id = key.split("/", 1)
    return f"{host}/{kind}/{user}/{password}/{stream_id}.{ext}"


def free_space(folder):
    try:
        return shutil.disk_usage(folder).free
    except OSError:
        return None


def size_text(size):
    size = float(size or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit in ("B", "KB") else f"{size:.1f} {unit}"
        size /= 1024


def content_total(response, have):
    """Total file size from a 200/206 response (None if the server doesn't say)."""
    content_range = response.headers.get("Content-Range", "")
    match = re.match(r"bytes \d+-\d+/(\d+)", content_range)
    if match:
        return int(match.group(1))
    length = response.headers.get("Content-Length")
    if length and length.isdigit():
        return int(length) + (have if response.status_code == 206 else 0)
    return None


def in_night(now=None):
    """True between NIGHT[0]:00 and NIGHT[1]:00 (local time)."""
    hour = (now or datetime.now()).hour
    return NIGHT[0] <= hour < NIGHT[1]


def _default_login():
    from playlist_updater import read_provider_login
    return read_provider_login()


def _default_limit():
    """Connections the subscription allows (1 when unknown, the safe choice)."""
    try:
        from playlist_updater import fetch_account_info
        return int(fetch_account_info()["max_connections"])
    except Exception:
        return 1


class DownloadManager:
    def __init__(self, state_file=STATE_FILE, login=_default_login, connection_limit=_default_limit):
        self.state_file = state_file
        self.login = login                       # () -> (host, user, password)
        self.connection_limit = connection_limit  # () -> int, read once per download
        self.notify = None                       # (title, message): finished / failed (any thread)
        self.streaming = False                   # the player streams from the provider (set by it)
        self.hold_checks = []                    # more reasons to wait, e.g. a recording runs
        self.jobs = []                           # dicts, in queue order
        self._lock = threading.RLock()
        self._wake = threading.Event()
        self._stop = False
        self._thread = None
        self._limit = None
        self.held = False                        # waiting: for the connection, or for the night
        self.held_reason = ""                    # "connection" or "night"
        self.night_only = False                  # download only during NIGHT (Downloads page switch)
        self.changes = 0                         # +1 when a download finishes or is removed (marks to redraw)
        self.speed = 0.0                         # bytes/s of the running download
        self._samples = deque(maxlen=20)
        self.load()

    # ---------- state ----------
    def load(self):
        try:
            with open(self.state_file, "r", encoding="utf-8") as f:
                jobs = json.load(f).get("jobs", [])
        except (OSError, ValueError):
            jobs = []
        for job in jobs:
            if job.get("status") in (DOWNLOADING, WAITING):
                job["status"] = QUEUED
            if job.get("status") == DONE and not os.path.exists(job["path"]):
                continue                         # deleted outside the app
            job["done"] = job.get("done", 0)
            if job.get("status") != DONE:
                part = job["path"] + ".part"
                job["done"] = os.path.getsize(part) if os.path.exists(part) else 0
            self.jobs.append(job)

    def save(self):
        keep = ("key", "ext", "name", "title", "series", "logo", "path", "size", "done", "status", "error", "added")
        with self._lock:
            data = {"jobs": [{k: job.get(k) for k in keep} for job in self.jobs]}
        try:
            tmp = self.state_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.state_file)
        except OSError as e:
            error_log.error("Could not save the download list", e)

    # ---------- queries ----------
    def get(self, channel_or_key):
        key = channel_or_key if isinstance(channel_or_key, str) else item_key(channel_or_key)
        with self._lock:
            return next((job for job in self.jobs if job["key"] == key), None)

    def local_path(self, channel_or_key):
        """The downloaded file of a movie/episode (channel dict or stream id), else None."""
        job = self.get(channel_or_key)
        if job and job["status"] == DONE and os.path.exists(job["path"]):
            return job["path"]
        return None

    def done_keys(self):
        with self._lock:
            return {job["key"] for job in self.jobs if job["status"] == DONE}

    def active(self):
        with self._lock:
            return [job for job in self.jobs if job["status"] in UNFINISHED and job["status"] != PAUSED]

    def channel(self, job):
        """A channel dict to play a downloaded item with (its URL keys the watch history)."""
        try:
            url = stream_url(job["key"], job["ext"], self.login())
        except Exception:
            url = stream_url(job["key"], job["ext"], ("http://offline", "-", "-"))
        return {"name": job["name"], "url": url, "logo": job.get("logo") or "", "group": ""}

    # ---------- changes (UI thread) ----------
    def add(self, channel):
        """Queue a movie or episode; returns its job (the existing one if already listed)."""
        key = item_key(channel)
        if not key:
            return None
        with self._lock:
            job = self.get(key)
            if job:
                if job["status"] in (PAUSED, FAILED):
                    job.update(status=QUEUED, error="", failures=0)
            else:
                series = parse_episode(channel)[0] if key.startswith("series/") else ""
                job = {"key": key, "ext": extension(channel["url"]), "name": channel["name"],
                       "title": clean_title(channel["name"]), "series": clean_title(series),
                       "logo": channel.get("logo") or "", "path": relative_path(channel), "size": 0,
                       "done": 0, "status": QUEUED, "error": "", "added": time.time()}
                self.jobs.append(job)
        self.save()
        self._wake.set()
        return job

    def add_many(self, channels):
        """Queue several; returns how many were new or restarted."""
        before = {job["key"]: job["status"] for job in self.jobs}
        for channel in channels:
            self.add(channel)
        return sum(1 for job in self.jobs if before.get(job["key"]) in (None, PAUSED, FAILED)
                   and job["status"] == QUEUED)

    def pause(self, key):
        job = self.get(key)
        if job and job["status"] in (QUEUED, DOWNLOADING, WAITING, FAILED):
            job["status"] = PAUSED           # the worker notices it between two chunks
            self.save()

    def resume(self, key):
        job = self.get(key)
        if job and job["status"] in (PAUSED, FAILED):
            job.update(status=QUEUED, error="", failures=0, retry_at=0)
            self.save()
            self._wake.set()

    def remove(self, key, delete_part=True):
        """Take a job off the list (cancel); an unfinished download's .part file is deleted."""
        with self._lock:
            job = self.get(key)
            if not job:
                return
            self.jobs.remove(job)
            self.changes += 1
            running = job["status"] == DOWNLOADING
            job["status"] = "removed"
        if delete_part and not running:
            self._delete_part(job)
        elif running:
            job["_delete_part"] = delete_part  # the worker deletes it once the file is closed
        self.save()

    def delete(self, key):
        """Move a finished download's file to the Recycle Bin and take it off the list."""
        job = self.get(key)
        if not job:
            return False
        try:
            if os.path.exists(job["path"]):
                from recordings_view import move_to_recycle_bin
                move_to_recycle_bin(job["path"])
        except OSError as e:
            error_log.error(f"Could not delete the download {job['name']}", e)
            return False
        self.remove(key, delete_part=False)
        self.save()
        return True

    def _delete_part(self, job):
        try:
            os.remove(job["path"] + ".part")
        except OSError:
            pass

    # ---------- worker ----------
    def start(self):
        if not self._thread:
            self._thread = threading.Thread(target=self._run, name="downloads", daemon=True)
            self._thread.start()

    def stop(self):
        self._stop = True
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=5)

    def must_wait(self):
        """True while the one allowed connection is used by playback or a recording, or outside
        the night when downloading only at night (held_reason says which)."""
        if self.night_only and not in_night():
            self.held_reason = "night"
            return True
        self.held_reason = "connection"
        busy = self.streaming or any(check() for check in self.hold_checks)
        if not busy:
            return False
        if self._limit is None:
            self._limit = self.connection_limit()
        return self._limit < 2

    def _next_job(self):
        now = time.time()
        with self._lock:
            for job in self.jobs:
                if job["status"] in (QUEUED, WAITING) and job.get("retry_at", 0) <= now:
                    return job
        return None

    def _run(self):
        while not self._stop:
            job = self._next_job()
            if not job:
                self.held = False
                self._wake.wait(2)
                self._wake.clear()
                continue
            if self.must_wait():
                self.held = True
                job["status"] = WAITING
                self._wake.wait(2)
                self._wake.clear()
                continue
            self.held = False
            self._download(job)

    def _download(self, job):
        import requests
        job["status"] = DOWNLOADING
        part = job["path"] + ".part"
        os.makedirs(os.path.dirname(job["path"]), exist_ok=True)
        have = os.path.getsize(part) if os.path.exists(part) else 0
        self._samples.clear()
        self.speed = 0.0
        received = 0
        try:
            url = stream_url(job["key"], job["ext"], self.login())
            headers = {"User-Agent": "IPTV-Player"}
            if have:
                headers["Range"] = f"bytes={have}-"
            with requests.get(url, stream=True, timeout=(15, 60), headers=headers) as response:
                if response.status_code == 416 and have and have >= (job.get("size") or 0) > 0:
                    return self._finish(job, part)           # everything was already there
                if response.status_code not in (200, 206):
                    raise IOError(f"HTTP {response.status_code}")
                if response.status_code == 200:
                    have = 0                                 # the server ignored Range: start over
                total = content_total(response, have)
                job["size"] = total or 0
                job["done"] = have
                free = free_space(os.path.dirname(job["path"]))
                if total and free is not None and total - have > free - MIN_FREE:
                    job.update(status=FAILED, error="disk full")
                    self._tell(job, "Not enough disk space")
                    return
                last_save = time.monotonic()
                with open(part, "ab" if have else "wb") as f:
                    for chunk in response.iter_content(CHUNK):
                        if self._stop or job["status"] != DOWNLOADING:
                            break
                        if self.must_wait():                 # playback started: free the connection
                            job["status"] = QUEUED
                            break
                        f.write(chunk)
                        received += len(chunk)
                        job["done"] += len(chunk)
                        self._sample(job["done"])
                        if time.monotonic() - last_save > SAVE_EVERY:
                            last_save = time.monotonic()
                            self.save()
            if job["status"] == "removed":
                if job.get("_delete_part"):
                    self._delete_part(job)
                return
            if job["status"] != DOWNLOADING or self._stop:
                if job["status"] == DOWNLOADING:
                    job["status"] = QUEUED                   # app closing: resume next time
                return
            if total and job["done"] < total:
                raise IOError(f"connection ended at {job['done']} of {total} bytes")
            self._finish(job, part)
        except Exception as e:
            if job["status"] == "removed":
                return
            failures = 0 if received else job.get("failures", 0) + 1
            job["failures"] = failures
            job["error"] = str(e)
            if failures >= GIVE_UP_AFTER:
                job["status"] = FAILED
                error_log.error(f"Download failed: {job['name']}", e)
                self._tell(job, "Download failed")
            else:
                job["status"] = QUEUED
                job["retry_at"] = time.time() + RETRY_DELAYS[min(failures, len(RETRY_DELAYS) - 1)]
        finally:
            self.speed = 0.0
            self.save()

    def _finish(self, job, part):
        path = job["path"]
        base, ext = os.path.splitext(path)
        number = 2
        while os.path.exists(path):                          # never overwrite another file
            path = f"{base} ({number}){ext}"
            number += 1
        os.replace(part, path)
        job.update(path=path, status=DONE, error="", failures=0, done=os.path.getsize(path))
        job["size"] = job["done"]
        self.changes += 1
        self._tell(job, "Download finished")

    def _sample(self, done):
        now = time.monotonic()
        self._samples.append((now, done))
        first_time, first_done = self._samples[0]
        if now - first_time > 0.5:
            self.speed = (done - first_done) / (now - first_time)

    def _tell(self, job, title):
        if self.notify:
            try:
                self.notify(T(title), job["title"] if not job.get("series") else
                            f"{job['series']} · {os.path.splitext(os.path.basename(job['path']))[0]}")
            except Exception:
                pass


MANAGER = None


def get():
    """The app's one DownloadManager, started on first use (main() does that at start-up)."""
    global MANAGER
    if MANAGER is None:
        MANAGER = DownloadManager()
        MANAGER.start()
    return MANAGER
