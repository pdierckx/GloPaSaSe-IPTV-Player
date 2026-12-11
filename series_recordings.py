"""Series recording: record every broadcast of a programme title on a channel.

A rule {channel, title, tvg_id?, url?, created} in series_recordings.json says "record all
episodes of <title> on <channel>". Nothing is written to schedules.json: the background
recorder (recording_scheduler.RecordingScheduler, via `extra_schedules`) asks `schedules()`
every 20 s for one-off schedules made from the programme guide, so new broadcasts appear as
soon as the guide lists them (it is refreshed every 6 h). Titles match ignoring case,
accents and punctuation ("Grey's Anatomy" = "GREYS ANATOMY"). Back-to-back episodes, whose
margins overlap, become one recording (one provider connection), and a broadcast already
covered by a schedule of the scheduler is left to that schedule.
"""
import json
import os
import threading
import time
import unicodedata
from datetime import datetime, timedelta, timezone

from recording_scheduler import covering_schedule, programme_schedule

RULES_FILE = "series_recordings.json"
_lock = threading.Lock()


def title_key(title):
    """Comparable form of a programme title: lower case, no accents or punctuation."""
    text = unicodedata.normalize("NFKD", title or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    return " ".join("".join(c if c.isalnum() else " " for c in text.replace("'", "")).split())


_cache = {}                          # path -> ((mtime, size), rules): the guide asks per programme


def load_rules(path=None):
    """The rules (copies: changing them changes nothing until save_rules)."""
    path = path or RULES_FILE
    try:
        stat = os.stat(path)
        stamp = (stat.st_mtime_ns, stat.st_size)
        cached = _cache.get(path)
        if cached and cached[0] == stamp:
            return [dict(r) for r in cached[1]]
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        rules = [r for r in data if isinstance(r, dict) and r.get("channel") and r.get("title")] \
            if isinstance(data, list) else []
        _cache[path] = (stamp, rules)
        return [dict(r) for r in rules]
    except (OSError, ValueError):
        return []


def save_rules(rules, path=None):
    path = path or RULES_FILE
    with _lock:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(rules, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)


def find_rule(rules, channel_name, title):
    key = title_key(title)
    return next((r for r in rules if r["channel"] == channel_name and title_key(r["title"]) == key), None)


def add_rule(channel, title, path=None):
    """Record all episodes of `title` on `channel` (a playlist channel dict). Returns the rule."""
    rules = load_rules(path)
    rule = find_rule(rules, channel["name"], title)
    if rule is None:
        rule = {"channel": channel["name"], "title": title, "created": int(time.time())}
        if channel.get("tvg_id"):
            rule["tvg_id"] = channel["tvg_id"]
        if channel.get("url"):
            rule["url"] = channel["url"]
        rules.append(rule)
        save_rules(rules, path)
    return rule


def remove_rule(channel_name, title, path=None):
    rules = load_rules(path)
    rule = find_rule(rules, channel_name, title)
    if rule is not None:
        rules.remove(rule)
        save_rules(rules, path)
    return rule


def rule_channel(rule):
    """The channel dict the guide matches the rule's channel with."""
    return {"name": rule["channel"], "tvg_id": rule.get("tvg_id", ""), "url": rule.get("url", "")}


def episodes(rule, programmes, now):
    """The rule's broadcasts among `programmes` (of its channel) that haven't ended yet."""
    key = title_key(rule["title"])
    return [p for p in programmes if p.stop > now and title_key(p.title) == key]


def rule_schedules(rule, programmes, now, existing=()):
    """One-off schedules (with "series": True) for the rule's coming broadcasts; overlapping
    ones (back-to-back episodes with their margins) are merged; broadcasts covered by an
    `existing` schedule are skipped."""
    result = []
    for p in sorted(episodes(rule, programmes, now), key=lambda p: p.start):
        if covering_schedule(existing, rule["channel"], p.start.astimezone().replace(tzinfo=None),
                             p.stop.astimezone().replace(tzinfo=None)):
            continue
        sched = programme_schedule(rule["channel"], rule.get("url"), rule["title"], p.start, p.stop)
        sched["series"] = True
        if result:
            last = result[-1]
            last_end = _end(last)
            if datetime.fromisoformat(sched["start_datetime"]) <= last_end:
                end = max(last_end, _end(sched))
                last["duration"] = int((end - datetime.fromisoformat(last["start_datetime"])).total_seconds() // 60)
                continue
        result.append(sched)
    return result


def _end(sched):
    return datetime.fromisoformat(sched["start_datetime"]) + timedelta(minutes=int(sched["duration"]))


def schedules(guide, existing=(), path=None, now=None):
    """Schedules for all rules from the guide (empty while the guide isn't loaded)."""
    rules = load_rules(path)
    if not rules or getattr(guide, "state", None) != "ready":
        return []
    now = now or datetime.now(timezone.utc)
    result = []
    for rule in rules:
        result.extend(rule_schedules(rule, guide.programmes(rule_channel(rule)), now, existing))
    return result


def next_broadcast(rule, guide, now=None):
    """The rule's next (or running) broadcast in the guide, or None."""
    if getattr(guide, "state", None) != "ready":
        return None
    found = episodes(rule, guide.programmes(rule_channel(rule)), now or datetime.now(timezone.utc))
    return min(found, key=lambda p: p.start) if found else None
