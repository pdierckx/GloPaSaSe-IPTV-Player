"""Programme reminders: "remind me" on a programme in the guide or the guide search.

reminders.json (git-ignored, in backups): [{channel, title, start, stop, fired?}], times as
ISO UTC. The channel is kept by name (as schedules are): its stream URL holds the login.
ReminderWatcher (started in main(), so it also runs in the tray) checks every POLL seconds
and calls notify(reminder) once per reminder from REMIND_BEFORE before the start until the
programme ends; main() points notify at the open window (a card with ▶ Watch) or at a
Windows notification from the tray. Without a notify target nothing is marked, so a
reminder that comes due while no window and no tray exist fires when one appears.
Reminders of programmes that have ended are dropped.
"""
import json
import os
import threading
from datetime import datetime, timedelta, timezone

REMINDERS_FILE = "reminders.json"
REMIND_BEFORE = timedelta(minutes=5)
POLL = 15                                   # seconds


def _time(value):
    try:
        moment = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def load(path=REMINDERS_FILE):
    """The valid reminders of the file ([] when missing or unreadable)."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    return [r for r in data if isinstance(r, dict) and isinstance(r.get("channel"), str)
            and isinstance(r.get("title"), str) and _time(r.get("start")) and _time(r.get("stop"))] \
        if isinstance(data, list) else []


def save(items, path=REMINDERS_FILE):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def _same(reminder, channel, start):
    return reminder["channel"] == channel and _time(reminder["start"]) == start


def find(items, channel, start):
    """The reminder for this channel's programme starting at start (aware datetime), or None."""
    return next((r for r in items if _same(r, channel, start)), None)


def add(channel, title, start, stop, path=REMINDERS_FILE):
    items = load(path)
    if not find(items, channel, start):
        items.append({"channel": channel, "title": title,
                      "start": start.astimezone(timezone.utc).isoformat(),
                      "stop": stop.astimezone(timezone.utc).isoformat()})
        items.sort(key=lambda r: r["start"])
        save(items, path)


def remove(channel, start, path=REMINDERS_FILE):
    items = load(path)
    kept = [r for r in items if not _same(r, channel, start)]
    if len(kept) != len(items):
        save(kept, path)


def start_of(reminder):
    return _time(reminder["start"])


def due(items, now, before=REMIND_BEFORE):
    """Reminders to give now: not given yet, from `before` the start until the end."""
    return [r for r in items if not r.get("fired")
            and _time(r["start"]) - before <= now < _time(r["stop"])]


def prune(items, now):
    """Without the reminders of programmes that have ended."""
    return [r for r in items if _time(r["stop"]) > now]


class ReminderWatcher(threading.Thread):
    def __init__(self, path=REMINDERS_FILE):
        super().__init__(name="Reminders", daemon=True)
        self.path = path
        self.notify = None                  # callable(reminder) or None
        self._stop = threading.Event()

    def run(self):
        while not self._stop.wait(POLL):
            self.check()

    def check(self, now=None):
        now = now or datetime.now(timezone.utc)
        items = load(self.path)
        if not items:
            return
        notify = self.notify
        changed = False
        if notify:
            for reminder in due(items, now):
                reminder["fired"] = True
                changed = True
                try:
                    notify(dict(reminder))
                except Exception:
                    pass
        kept = prune(items, now)
        if changed or len(kept) != len(items):
            save(kept, self.path)

    def stop(self):
        self._stop.set()


RUNNING = None                               # the watcher main() started
