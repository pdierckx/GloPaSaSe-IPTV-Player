"""Catch-up TV: programmes from the provider's archive (Xtream "tv_archive").

About 450 of the live channels keep an archive of 1-3 days. Which ones (and how many days) comes
from player_api.php?action=get_live_streams (~20 MB), fetched in the background and cached in
catchup.json (stream id -> days, plus the server's offset from UTC; no login) for a day.
The past programmes of one channel, with a per-programme "has_archive" flag, come from
action=get_simple_data_table when its guide page opens. An archived programme is played from
    <host>/timeshift/<user>/<password>/<minutes>/<YYYY-MM-DD:HH-MM>/<stream id>.ts
with the start in the server's local time (Europe/Amsterdam for this provider): a seekable
MPEG-TS file (the server supports Range requests).
"""
import base64
import json
import os
import threading
import time
from collections import namedtuple
from datetime import datetime, timedelta, timezone

import error_log

CACHE_FILE = "catchup.json"
MAX_AGE = 24 * 3600                  # s: re-fetch the archive list daily
TIMEOUT = 120

# start/stop: aware UTC datetimes; server_start: 'YYYY-MM-DD HH:MM' in the server's time
ArchivedProgramme = namedtuple("ArchivedProgramme", "start stop title desc server_start archived")


def stream_id(url):
    """'.../live/user/pass/12345.ts' or '.../user/pass/12345' -> '12345'."""
    last = (url or "").split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1]
    return os.path.splitext(last)[0]


def server_offset(server_time_now, utc_now):
    """The server's offset from UTC, rounded to 15 minutes ('2026-12-11 17:13:53' vs 16:13 -> +1 h)."""
    try:
        server = datetime.strptime(server_time_now[:19], "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return timedelta(0)
    minutes = (server - utc_now.replace(tzinfo=None)).total_seconds() / 60
    return timedelta(minutes=round(minutes / 15) * 15)


def to_server_time(utc, offset):
    """An aware UTC datetime as 'YYYY-MM-DD HH:MM' in the server's time."""
    return (utc.astimezone(timezone.utc) + offset).strftime("%Y-%m-%d %H:%M")


def catchup_url(login, sid, server_start, minutes):
    """URL of an archived programme: login (host, user, password), the server-time start."""
    host, user, password = login
    day, clock = server_start[:10], server_start[11:16].replace(":", "-")
    return f"{host}/timeshift/{user}/{password}/{max(1, int(minutes))}/{day}:{clock}/{sid}.ts"


def _text(value):
    """get_simple_data_table sends titles/descriptions in base64."""
    try:
        return base64.b64decode(value or "").decode("utf-8", "replace").strip()
    except (ValueError, TypeError):
        return str(value or "").strip()


def parse_listings(data):
    """ArchivedProgramme list (sorted) from a get_simple_data_table response."""
    result = []
    for item in (data or {}).get("epg_listings", []) or []:
        try:
            start = datetime.fromtimestamp(int(item["start_timestamp"]), timezone.utc)
            stop = datetime.fromtimestamp(int(item["stop_timestamp"]), timezone.utc)
        except (KeyError, TypeError, ValueError):
            continue
        title = _text(item.get("title"))
        if not title or stop <= start:
            continue
        result.append(ArchivedProgramme(start, stop, title, _text(item.get("description"))[:400],
                                        str(item.get("start", ""))[:16], str(item.get("has_archive")) == "1"))
    result.sort(key=lambda p: p.start)
    return result


def _default_login():
    from playlist_updater import read_provider_login
    return read_provider_login()


class Archive:
    def __init__(self, cache_file=CACHE_FILE, login=_default_login):
        self.cache_file = cache_file
        self.login = login
        self.days = {}                       # stream id -> archive days
        self.radio = set()                   # stream ids the provider flags as radio (radio.py)
        self.offset = timedelta(0)           # server time - UTC
        self.fetched = 0
        self._loading = False
        self._lock = threading.Lock()
        self._read_cache()

    # ---------- which channels ----------
    def _read_cache(self):
        try:
            with open(self.cache_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.days = {str(k): int(v) for k, v in data.get("days", {}).items()}
            self.offset = timedelta(minutes=int(data.get("offset_minutes", 0)))
            self.fetched = float(data.get("fetched", 0))
            if "radio" in data:
                self.radio = {str(i) for i in data["radio"]}
            else:
                self.fetched = 0             # a cache from before radio: fetch again
        except (OSError, ValueError, TypeError):
            pass

    def refresh_async(self):
        """Fetch the archive list in the background when the cache is older than a day."""
        with self._lock:
            if self._loading or time.time() - self.fetched < MAX_AGE:
                return
            self._loading = True
        threading.Thread(target=self._refresh, name="catchup", daemon=True).start()

    def _refresh(self):
        try:
            import requests
            host, user, password = self.login()
            api, auth = f"{host}/player_api.php", {"username": user, "password": password}
            headers = {"User-Agent": "IPTV-Player"}
            info = requests.get(api, params=auth, headers=headers, timeout=30).json()
            offset = server_offset((info.get("server_info") or {}).get("time_now"), datetime.now(timezone.utc))
            streams = requests.get(api, params={**auth, "action": "get_live_streams"}, headers=headers,
                                   timeout=TIMEOUT).json()
            days = {str(s["stream_id"]): int(s.get("tv_archive_duration") or 1)
                    for s in streams if str(s.get("tv_archive")) == "1" and s.get("stream_id") is not None}
            radio = sorted(str(s["stream_id"]) for s in streams
                           if s.get("stream_type") == "radio_streams" and s.get("stream_id") is not None)
            self.days, self.offset, self.radio, self.fetched = days, offset, set(radio), time.time()
            tmp = self.cache_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"days": days, "offset_minutes": int(offset.total_seconds() // 60),
                           "radio": radio, "fetched": self.fetched}, f)
            os.replace(tmp, self.cache_file)
        except Exception as e:
            error_log.error("Catch-up list could not be loaded: " + error_log.redact(e))
        finally:
            self._loading = False

    def archive_days(self, channel):
        """Days of archive of a live channel dict, 0 if none."""
        if not channel or channel.get("recording") or channel.get("catchup"):
            return 0
        return self.days.get(stream_id(channel.get("url")), 0)

    # ---------- programmes ----------
    def listings(self, channel):
        """The channel's programmes with archive flags (network: call from a worker thread)."""
        import requests
        host, user, password = self.login()
        response = requests.get(f"{host}/player_api.php",
                                params={"username": user, "password": password,
                                        "action": "get_simple_data_table", "stream_id": stream_id(channel["url"])},
                                headers={"User-Agent": "IPTV-Player"}, timeout=60)
        response.raise_for_status()
        return parse_listings(response.json())

    def play_channel(self, channel, programme, start=None):
        """A channel dict that plays `programme` from the archive (from `start`, default its start)."""
        start = start or programme.start
        server_start = (programme.server_start if start == programme.start and getattr(programme, "server_start", "")
                        else to_server_time(start, self.offset))
        minutes = (programme.stop - start).total_seconds() / 60 + 1
        url = catchup_url(self.login(), stream_id(channel["url"]), server_start, minutes)
        return {"name": f"{channel['name']} · {programme.title}", "url": url, "logo": channel.get("logo"),
                "group": channel.get("group", ""), "catchup": True, "live_channel": channel,
                "length_ms": int((programme.stop - start).total_seconds() * 1000)}   # VLC reports 0


ARCHIVE = Archive()
