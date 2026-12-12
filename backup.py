"""Backup and restore (Settings → Backup and restore): the personal data files in one JSON file,
for a new PC or a reinstall.

A backup holds the parsed contents of FILES under "data", plus who made it and when. Two
things are left out on purpose: the provider login (it stays in Windows Credential Manager;
enter it again on the new PC) and every stream URL, which embeds that login: schedules and
series recording rules lose their `url` (the recorder then looks the channel up by name in
Live.m3u). Downloads, recordings and playlists are files of this PC and aren't included.

`restore` first saves the current data as Backups/before-restore-<time>.json, then writes
each file of the backup (via .tmp + os.replace). For filter_settings.json only the chosen
countries are restored: which countries the playlists on this PC were built for stays.
"""
import json
import os
import time
from datetime import datetime

from error_log import APP_VERSION

APP = "GloPaSaSe"
FORMAT = 1
SAFETY_FOLDER = "Backups"

# file -> (label, how to count its entries for the summary)
FILES = {
    "favorites.json": ("Live favourites", lambda d: len(d.get("favorites", []))),
    "my_list.json": ("My list", len),
    "watch_history.json": ("Watch history", len),
    "schedules.json": ("Scheduled recordings", len),
    "series_recordings.json": ("Series recordings", len),
    "app_settings.json": ("Settings", len),
    "filter_settings.json": ("Countries", lambda d: len(d.get("countries") or [])),
    "parental_lock.json": ("Parental lock", lambda d: sum(len(v) for v in (d.get("locked") or {}).values())),
    "channel_prefs.json": ("Hidden categories and channels",
                           lambda d: sum(len(v) for v in (d.get("hidden_categories") or {}).values())
                           + len(d.get("hidden_channels") or [])),
    "reminders.json": ("Reminders", len),
    "volume_levels.json": ("Channel volume levels", len),
}
TYPES = {"favorites.json": dict, "my_list.json": dict, "watch_history.json": dict,
         "schedules.json": list, "series_recordings.json": list, "app_settings.json": dict,
         "filter_settings.json": dict, "parental_lock.json": dict,
         "channel_prefs.json": dict, "reminders.json": list,
         "volume_levels.json": dict}


def _strip_urls(items):
    """Schedules / series rules without their stream URL (it holds the provider login)."""
    return [{k: v for k, v in item.items() if k != "url"} if isinstance(item, dict) else item
            for item in items]


def _clean(name, data):
    if name in ("schedules.json", "series_recordings.json"):
        return _strip_urls(data)
    if name == "filter_settings.json":
        return {"countries": data.get("countries")} if data.get("countries") else {}
    return data


def collect(folder="."):
    """{file: contents} of the data files present in folder, cleaned for a backup."""
    data = {}
    for name in FILES:
        path = os.path.join(folder, name)
        try:
            with open(path, encoding="utf-8") as f:
                content = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(content, TYPES[name]):
            content = _clean(name, content)
            if content not in ({}, None) or name != "filter_settings.json":
                data[name] = content
    return data


def create_backup(path, folder=".", now=None):
    """Write a backup of folder's data to path; returns the backup dict."""
    backup = {"app": APP, "format": FORMAT, "version": APP_VERSION,
              "created": (now or datetime.now()).isoformat(timespec="seconds"),
              "computer": os.environ.get("COMPUTERNAME", ""), "data": collect(folder)}
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(backup, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)
    return backup


def read_backup(path):
    """The backup in path; raises ValueError when it isn't a (usable) GloPaSaSe backup."""
    try:
        with open(path, encoding="utf-8") as f:
            backup = json.load(f)
    except (OSError, UnicodeDecodeError, ValueError) as e:
        raise ValueError("not readable") from e
    if not isinstance(backup, dict) or backup.get("app") != APP or not isinstance(backup.get("data"), dict):
        raise ValueError("not a GloPaSaSe backup")
    if backup.get("format", 0) > FORMAT:
        raise ValueError("made by a newer version of GloPaSaSe")
    data = {name: content for name, content in backup["data"].items()
            if name in FILES and isinstance(content, TYPES[name])}
    if not data:
        raise ValueError("the backup is empty")
    return dict(backup, data=data)


def summary(backup):
    """[(label, count)] of what the backup holds, in FILES order."""
    result = []
    for name, (label, count) in FILES.items():
        if name in backup["data"]:
            try:
                result.append((label, count(backup["data"][name])))
            except (TypeError, AttributeError):
                result.append((label, 0))
    return result


def _write(path, content):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(content, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def restore(backup, folder=".", now=None):
    """Replace the data files in folder by the backup's; returns the path of the safety backup
    of what was there before."""
    stamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
    safety_dir = os.path.join(folder, SAFETY_FOLDER)
    os.makedirs(safety_dir, exist_ok=True)
    safety = os.path.join(safety_dir, f"before-restore-{stamp}.json")
    create_backup(safety, folder, now)
    for name, content in backup["data"].items():
        path = os.path.join(folder, name)
        content = _clean(name, content)
        if name == "filter_settings.json":   # keep what this PC's playlists were built for
            try:
                with open(path, encoding="utf-8") as f:
                    current = json.load(f)
            except (OSError, ValueError):
                current = {}
            if not isinstance(current, dict):
                current = {}
            content = {**current, **content}
        for attempt in range(5):             # the player may have the file open a moment
            try:
                _write(path, content)
                break
            except PermissionError:
                if attempt == 4:
                    raise
                time.sleep(0.3)
    return safety


def default_name(now=None):
    return f"GloPaSaSe-backup-{(now or datetime.now()):%Y-%m-%d}.json"
