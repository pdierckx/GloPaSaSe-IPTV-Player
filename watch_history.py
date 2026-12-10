"""Where each movie and episode was left off, for "continue watching" and watched marks.

Stored in watch_history.json (CWD) per stream id ("movie/123", "series/456"): the stream
URL itself contains the provider login, so it is not used as the key. Live channels are
not tracked. An item counts as watched once less than FINISH_MARGIN of it remains (end
credits), and positions in the first MIN_POSITION are not worth resuming.
"""
import json
import os
import time
from urllib.parse import urlparse

HISTORY_FILE = "watch_history.json"
MIN_POSITION = 60_000            # ms: shorter than this starts from the beginning again
FINISH_FRACTION = 0.05           # less than 5% left (at least FINISH_MIN_LEFT) = watched
FINISH_MIN_LEFT = 60_000
MAX_ENTRIES = 1000               # oldest entries are dropped beyond this


def watch_key(url):
    """'movie/123' or 'series/456' from a VOD stream URL; None for live channels."""
    parts = [p for p in urlparse(url or "").path.split("/") if p]
    if len(parts) >= 4 and parts[-4] in ("movie", "series"):
        return f"{parts[-4]}/{os.path.splitext(parts[-1])[0]}"
    return None


def item_key(channel):
    """watch_key of a channel dict, cached on it (lists hold 265k episodes)."""
    key = channel.get("_wkey", False)
    if key is False:
        key = channel["_wkey"] = watch_key(channel.get("url"))
    return key


class WatchHistory:
    def __init__(self, path=HISTORY_FILE):
        self.path = path
        try:
            with open(path, "r", encoding="utf-8") as f:
                self.entries = json.load(f)
            if not isinstance(self.entries, dict):
                self.entries = {}
        except (OSError, ValueError):
            self.entries = {}

    def get(self, url):
        """{position, length, finished, name, updated} or None."""
        key = watch_key(url)
        return self.entries.get(key) if key else None

    def resume_position(self, url):
        """Milliseconds to continue from, or 0 (never played, barely started or watched)."""
        entry = self.get(url)
        if not entry or entry.get("finished"):
            return 0
        position = int(entry.get("position") or 0)
        return position if position >= MIN_POSITION else 0

    def is_finished(self, url):
        entry = self.get(url)
        return bool(entry and entry.get("finished"))

    def update(self, url, name, position, length):
        """Record the position; marks the item watched when (nearly) at the end. Returns the entry."""
        key = watch_key(url)
        if not key or position is None or position < 0:
            return None
        length = max(0, int(length or 0))
        finished = False
        if length:
            left = length - position
            finished = left < max(FINISH_MIN_LEFT, length * FINISH_FRACTION)
        entry = self.entries.get(key, {})
        if position < MIN_POSITION and not finished and not entry.get("finished"):
            return entry or None             # barely started: nothing worth remembering yet
        entry.update(name=name, position=0 if finished else int(position), length=length,
                     updated=int(time.time()))
        entry["finished"] = finished or (entry.get("finished", False) and position < MIN_POSITION)
        self.entries[key] = entry
        return entry

    def mark_finished(self, url, name):
        key = watch_key(url)
        if key:
            entry = self.entries.setdefault(key, {})
            entry.update(name=name, position=0, finished=True, updated=int(time.time()))

    def mark_unwatched(self, url):
        """Forget an item: no watched mark and no position to continue from."""
        key = watch_key(url)
        if key:
            self.entries.pop(key, None)

    def state(self, channel):
        """("watched" | "started" | None, fraction played 0..1) of a movie or episode dict."""
        entry = self.entries.get(item_key(channel)) if self.entries else None
        if not entry:
            return None, 0.0
        if entry.get("finished"):
            return "watched", 1.0
        position, length = int(entry.get("position") or 0), int(entry.get("length") or 0)
        if position >= MIN_POSITION:
            return "started", min(1.0, position / length) if length else 0.0
        return None, 0.0

    def series_state(self, episodes):
        """(watched episodes, started episodes, total) of a series."""
        watched = started = 0
        if self.entries:
            for ep in episodes:
                state, _ = self.state(ep)
                if state == "watched":
                    watched += 1
                elif state == "started":
                    started += 1
        return watched, started, len(episodes)

    def save(self):
        if len(self.entries) > MAX_ENTRIES:
            newest = sorted(self.entries.items(), key=lambda kv: kv[1].get("updated", 0), reverse=True)
            self.entries = dict(newest[:MAX_ENTRIES])
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.entries, f, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass
