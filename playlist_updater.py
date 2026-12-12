"""Download the provider's playlist and split it into Live.m3u, Movies.m3u and Series.m3u.

The provider only offers one combined playlist (~430 MB, ~1.5M entries, slow server:
~5 min), so it is streamed, filtered on the fly and never stored whole. Entries are
kept when their country (from the group-title or the name prefix) is one of the
countries chosen in Settings (filter_settings.json; default COUNTRIES),
and sorted by the stream URL path: /movie/... -> Movies, /series/... -> Series,
anything else -> Live.

Files are refreshed when older than MAX_AGE (Live weekly, Movies/Series daily). As
one download yields all three, every file is rewritten whenever a download happens.
Each file is written to a .tmp file first and swapped in only when the download
succeeded, so a failed or interrupted update never leaves a broken playlist.

Run directly (python playlist_updater.py) to update now.
"""
import m3u
import error_log
import provider_login
import json
import os
import re
import threading
import time
from collections import Counter
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlparse

import series_catalog
from i18n import T, format_date
from theme import C

COUNTRIES = {"BE", "NL", "UK", "US", "EN"}   # default when nothing is chosen in Settings
FILTER_SETTINGS = "filter_settings.json"     # {"countries": chosen, "active_countries": used for the current files}
PROGRESS_EVERY = 5000                        # entries between progress reports of an update
OUTPUTS = {"Live": "Live.m3u", "Movies": "Movies.m3u", "Series": "Series.m3u"}
MAX_AGE = {"Live": timedelta(days=7), "Movies": timedelta(days=1), "Series": timedelta(days=1)}
CHECK_EVERY = timedelta(hours=1)             # how often the running app checks whether an update is due
RETRY_PAUSES = [30, 90, 180]                 # seconds between download attempts on provider errors

# Longer tags the provider uses like a country code ('|MULTI| NETFLIX SERIES' = multi-language)
REGION_TAGS = ("MULTI",)
COUNTRY_RE = re.compile(r"^\W*(" + "".join(f"{t}|" for t in REGION_TAGS) + r"[A-Za-z]{2,3})\s*[|\-:]",
                        re.IGNORECASE)                    # 'BE| …', '|NL| …', 'EN - …', '|MULTI| …'
GROUP_RE = re.compile(r'group-title="([^"]*)"', re.IGNORECASE)
HOST_RE = re.compile(r"^[a-z]+://[^/]+/", re.IGNORECASE)


# ---------------------------------------------------------------- provider config
NO_LOGIN = "No provider login: enter it in Settings → 🔑 Provider login."


def read_provider_url(path=None):
    """Playlist URL of the provider login (provider_login: Credential Manager, or an old
    Provider.conf): its M3U link, or built from host + username + password."""
    login = provider_login.read_conf(path) if path else provider_login.load()
    if not login:
        raise ValueError(T(NO_LOGIN))
    if login["m3u_link"]:
        return login["m3u_link"]
    host, user, password = login["host"], login["username"], login["password"]
    if host and user and password:
        return f"{host.rstrip('/')}/get.php?username={user}&password={password}&type=m3u_plus&output=ts"
    raise ValueError(T(NO_LOGIN))


def read_provider_login(path=None):
    """(host, username, password) for the Xtream API, from the provider login or its M3U link."""
    login = provider_login.read_conf(path) if path else provider_login.load()
    if not login:
        raise ValueError(T(NO_LOGIN))
    host, user, password = login["host"], login["username"], login["password"]
    if not (host and user and password) and login["m3u_link"]:
        link_host, link_user, link_password = login_from_link(login["m3u_link"])
        host, user, password = host or link_host, user or link_user, password or link_password
    if not (host and user and password):
        raise ValueError(T(NO_LOGIN))
    return host.rstrip("/"), user, password


def login_from_link(link):
    """(host, username, password) from an Xtream M3U link (get.php?username=…&password=…);
    empty strings for what it doesn't hold."""
    parts = urlparse((link or "").strip())
    if not parts.scheme or not parts.netloc:
        return "", "", ""
    query = parse_qs(parts.query)
    return (f"{parts.scheme}://{parts.netloc}", query.get("username", [""])[0],
            query.get("password", [""])[0])


# Countries ticked in advance on the welcome page, by interface language (i18n)
LANGUAGE_COUNTRIES = {"nl": ("NL", "BE", "EN"), "de": ("DE", "AT", "CH", "EN"),
                      "es": ("ES", "LAT", "EN"), "en": ("UK", "US", "EN")}


def suggested_countries(language, available):
    """The language's countries that the provider has; the defaults (COUNTRIES) when none."""
    wanted = [c for c in LANGUAGE_COUNTRIES.get(language, ()) if c in available]
    return set(wanted) or (COUNTRIES & set(available)) or set(COUNTRIES)


# ---------------------------------------------------------------- filtering
def classify(url):
    """'Live', 'Movies' or 'Series' from an Xtream stream URL path."""
    first = HOST_RE.sub("", url, count=1).split("/", 1)[0].lower()
    return {"movie": "Movies", "series": "Series"}.get(first, "Live")


def country_of(text):
    m = COUNTRY_RE.match(text or "")
    return m.group(1).upper() if m else ""


def is_wanted(extinf, countries):
    group = GROUP_RE.search(extinf)
    name = m3u.extinf_name(extinf)
    return country_of(group.group(1) if group else "") in countries or country_of(name) in countries


def _source_lines(source):
    """Lines of a playlist from a URL (streamed) or a local file."""
    if os.path.isfile(source):
        with open(source, "r", encoding="utf-8", errors="ignore") as f:
            yield from f
        return
    import requests
    # The provider builds the playlist on request and sometimes answers 502/503/504 or
    # drops the connection before sending anything: retry those, with a growing pause.
    for attempt, pause in enumerate(RETRY_PAUSES + [None]):
        try:
            response = requests.get(source, stream=True, timeout=(20, 300),
                                    headers={"User-Agent": "IPTV-Player"})
            if response.status_code in (502, 503, 504) and pause is not None:
                response.close()
                time.sleep(pause)
                continue
            response.raise_for_status()
            break
        except (requests.ConnectionError, requests.Timeout) as e:
            if pause is None:
                raise
            time.sleep(pause)
    with response:
        for raw in response.iter_lines(chunk_size=1 << 20):
            yield raw.decode("utf-8", errors="ignore")


def _replace(tmp, final, attempts=10):
    """os.replace, retried: on Windows it fails while the player is reading the old file."""
    for attempt in range(attempts):
        try:
            os.replace(tmp, final)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(2)


# ---------------------------------------------------------------- country selection
COUNTRY_NAMES = {
    "AF": "Africa", "AL": "Albania", "AR": "Arabic", "AT": "Austria", "AU": "Australia", "BE": "Belgium",
    "BG": "Bulgaria", "BR": "Brazil", "CA": "Canada", "CH": "Switzerland", "CZ": "Czechia", "DE": "Germany",
    "DK": "Denmark", "EN": "English", "ES": "Spain", "FI": "Finland", "FR": "France", "GR": "Greece",
    "HR": "Croatia", "HU": "Hungary", "IN": "India", "IR": "Iran", "IS": "Iceland", "IT": "Italy",
    "JP": "Japan", "LAT": "Latino", "NL": "Netherlands", "NO": "Norway", "NZ": "New Zealand",
    "PH": "Philippines", "PK": "Pakistan", "PL": "Poland", "PT": "Portugal", "QC": "Québec", "RO": "Romania",
    "RU": "Russia", "SCA": "Scandinavia", "SE": "Sweden", "TR": "Turkey", "UK": "United Kingdom",
    "UKR": "Ukraine", "US": "United States", "MULTI": "Multi-language",
}


def _read_filter_settings(folder="."):
    try:
        with open(os.path.join(folder, FILTER_SETTINGS), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _write_filter_settings(data, folder="."):
    path = os.path.join(folder, FILTER_SETTINGS)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    _replace(path + ".tmp", path)


def selected_countries(folder="."):
    """Countries chosen in Settings (the default set until something is saved)."""
    return set(_read_filter_settings(folder).get("countries") or COUNTRIES)


def active_countries(folder="."):
    """(countries the current playlist files were built with, when) - before this setting
    existed the files were built with the default COUNTRIES."""
    data = _read_filter_settings(folder)
    return set(data.get("active_countries") or COUNTRIES), data.get("active_since")


def save_selected_countries(countries, folder="."):
    data = _read_filter_settings(folder)
    data["countries"] = sorted(countries)
    _write_filter_settings(data, folder)


def _mark_active(countries, folder="."):
    data = _read_filter_settings(folder)
    data["active_countries"] = sorted(countries)
    data["active_since"] = datetime.now().isoformat(timespec="minutes")
    _write_filter_settings(data, folder)


def fetch_country_list():
    """{country code: number of provider categories} from the live, movie and series
    category lists (three small API calls, ~3 s). Categories without a code are not counted."""
    import requests
    host, user, password = read_provider_login()
    counts = Counter()
    for action in ("get_live_categories", "get_vod_categories", "get_series_categories"):
        response = requests.get(f"{host}/player_api.php", timeout=60, headers={"User-Agent": "IPTV-Player"},
                                params={"username": user, "password": password, "action": action})
        response.raise_for_status()
        for category in response.json() or []:
            code = country_of(category.get("category_name", ""))
            if code:
                counts[code] += 1
    return counts


def country_label(code):
    name = COUNTRY_NAMES.get(code)
    return f"{code}  {T(name)}" if name else code


def update_playlists(source=None, countries=None, folder=".", progress=None):
    """Download (or read) the full playlist and rewrite the three filtered files with the
    entries of these countries (default: the ones chosen in Settings). Returns counts per type.
    progress(entries read, entries kept) is called every PROGRESS_EVERY entries."""
    countries = set(countries or selected_countries(folder))
    source = source or read_provider_url()
    finals = {kind: os.path.join(folder, name) for kind, name in OUTPUTS.items()}
    temps = {kind: path + ".tmp" for kind, path in finals.items()}
    counts = Counter()
    files = {kind: open(path, "w", encoding="utf-8", newline="\n") for kind, path in temps.items()}
    try:
        for f in files.values():
            f.write("#EXTM3U\n")
        info = None
        read = 0
        for line in _source_lines(source):
            line = line.strip()
            if line.startswith("#EXTINF"):
                info = line
            elif info and line and not line.startswith("#"):
                read += 1
                if progress and read % PROGRESS_EVERY == 0:
                    progress(read, sum(counts.values()))
                if is_wanted(info, countries):
                    kind = classify(line)
                    files[kind].write(f"{info}\n{line}\n")
                    counts[kind] += 1
                info = None
    except BaseException:
        for f in files.values():
            f.close()
        for path in temps.values():
            if os.path.exists(path):
                os.remove(path)
        raise
    for f in files.values():
        f.close()

    if not counts:
        for path in temps.values():
            os.remove(path)
        raise ValueError("No matching entries: empty playlist or provider login failed?")
    for kind in OUTPUTS:
        if counts[kind]:                      # never replace a playlist with an empty one
            _replace(temps[kind], finals[kind])
        else:
            # Nothing of this type for these countries: an empty file, not the old countries' list
            with open(temps[kind], "w", encoding="utf-8", newline="\n") as f:
                f.write("#EXTM3U\n")
            _replace(temps[kind], finals[kind])
    _mark_active(countries, folder)
    return counts


# ---------------------------------------------------------------- subscription
_account_cache = {"time": 0, "info": None}


def fetch_account_info(max_age=3600):
    """Subscription details from player_api.php: {status, expires (local datetime or None),
    max_connections, is_trial}. Cached for max_age seconds; raises on network/login errors."""
    if _account_cache["info"] and time.time() - _account_cache["time"] < max_age:
        return _account_cache["info"]
    info = check_login(*read_provider_login())
    _account_cache.update(time=time.time(), info=info)
    return info


def check_login(host, user, password):
    """Ask the provider about this login (nothing is stored): the subscription details as
    fetch_account_info gives them; raises ValueError when refused, requests errors otherwise."""
    import requests
    response = requests.get(f"{host}/player_api.php", params={"username": user, "password": password},
                            timeout=20, headers={"User-Agent": "IPTV-Player"})
    response.raise_for_status()
    user_info = response.json().get("user_info") or {}
    if not user_info.get("auth"):
        raise ValueError("provider login refused")
    exp = user_info.get("exp_date")
    info = {
        "status": user_info.get("status") or "Unknown",
        "expires": datetime.fromtimestamp(int(exp)) if str(exp or "").isdigit() else None,  # None = unlimited
        "max_connections": user_info.get("max_connections") or "?",
        "is_trial": str(user_info.get("is_trial")) == "1",
    }
    return info


def subscription_text(info):
    """'Subscription active until 8 Jun 2027 (182 days left)' and a colour for it."""
    status = T(info["status"].lower())
    if info["expires"] is None:
        return T("Subscription {status} · no end date", status=status), C.ok
    days = (info["expires"].date() - datetime.now().date()).days
    date = format_date(info["expires"], "short")
    trial = "Trial subscription" if info["is_trial"] else "Subscription"
    if days < 0:
        return T(trial + " expired on {date}", date=date), C.error
    left = T("last day") if days == 0 else T("1 day left") if days == 1 else T("{days} days left", days=days)
    colour = C.error if days <= 7 else C.warn if days <= 30 else C.ok
    return T(trial + " {status} until {date} ({left})", status=status, date=date, left=left), colour


# ---------------------------------------------------------------- movie details
MOVIE_ID_RE = re.compile(r"/movie/[^/]+/[^/]+/(\d+)\.\w+$")
_movie_info_cache = {}


def movie_stream_id(url):
    """The Xtream stream id of a movie URL (…/movie/<user>/<pass>/<id>.mkv), or None."""
    match = MOVIE_ID_RE.search((url or "").strip())
    return match.group(1) if match else None


def fetch_movie_info(stream_id):
    """The provider's details for one movie (player_api.php?action=get_vod_info): its 'info'
    dict (plot, cast, director, genre, rating, releasedate, duration, youtube_trailer, video, …).
    Cached per stream id; raises on network/login errors."""
    if stream_id in _movie_info_cache:
        return _movie_info_cache[stream_id]
    import requests
    host, user, password = read_provider_login()
    response = requests.get(f"{host}/player_api.php", timeout=20, headers={"User-Agent": "IPTV-Player"},
                            params={"username": user, "password": password,
                                    "action": "get_vod_info", "vod_id": stream_id})
    response.raise_for_status()
    data = response.json()
    info = data.get("info") if isinstance(data, dict) else None
    info = info if isinstance(info, dict) else {}
    _movie_info_cache[stream_id] = info
    return info


# ---------------------------------------------------------------- series details
def series_titles(path):
    titles = set()
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if line.startswith("#EXTINF"):
                titles.add(series_catalog.parse_episode({"name": m3u.extinf_name(line)})[0])
    return titles


def update_series_info(folder="."):
    """Fetch the provider's series list (covers, plot, genre, rating, year; ~55 MB JSON, ~20 s)
    and keep only the series in Series.m3u in series_info.json. Returns the number of series saved."""
    import requests
    host, user, password = read_provider_login()
    last_error = None
    for pause in RETRY_PAUSES + [None]:
        try:
            response = requests.get(f"{host}/player_api.php", timeout=(20, 300),
                                    params={"username": user, "password": password, "action": "get_series"},
                                    headers={"User-Agent": "IPTV-Player"})
            if response.status_code in (502, 503, 504) and pause is not None:
                time.sleep(pause)
                continue
            response.raise_for_status()
            api_series = response.json()
            break
        except (requests.ConnectionError, requests.Timeout) as e:
            last_error = e
            if pause is None:
                raise
            time.sleep(pause)
    else:
        raise last_error or RuntimeError("series list download failed")
    titles = series_titles(os.path.join(folder, OUTPUTS["Series"]))
    info = series_catalog.slim_series_info(api_series, titles)
    final = os.path.join(folder, series_catalog.SERIES_INFO_FILE)
    with open(final + ".tmp", "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False)
    _replace(final + ".tmp", final)
    return len(info)


# ---------------------------------------------------------------- scheduling
def due_types(folder=".", now=None):
    """Content types whose playlist is missing or older than its MAX_AGE (all of them when
    the chosen countries differ from the ones the files were built with)."""
    now = now or time.time()
    if selected_countries(folder) != active_countries(folder)[0]:
        return list(OUTPUTS)
    due = []
    for kind, name in OUTPUTS.items():
        path = os.path.join(folder, name)
        if not os.path.exists(path) or now - os.path.getmtime(path) > MAX_AGE[kind].total_seconds():
            due.append(kind)
    return due


RUNNING = None      # the app's PlaylistUpdater, so Settings can ask it for an update


class PlaylistUpdater:
    """Background thread: on start and then every CHECK_EVERY, update the playlists if any is due."""

    def __init__(self, folder="."):
        self.folder = folder
        self.notify = None          # optional callable(title, message)
        self.busy = False
        self.last_result = None
        self.last_error = None      # the exception of the last failed update
        self.progress = None        # (entries read, entries kept) while an update runs
        self.phase = None           # "playlist", then "series" (series details) while it runs
        self._lock = threading.Lock()

    def start(self):
        global RUNNING
        RUNNING = self
        threading.Thread(target=self._run, name="PlaylistUpdater", daemon=True).start()

    def _run(self):
        while True:
            due = due_types(self.folder)
            if due and not provider_login.load():
                pass                     # first start: the welcome page asks for the login first
            elif due:
                self.update_now(reason=", ".join(due))
            elif not os.path.exists(os.path.join(self.folder, series_catalog.SERIES_INFO_FILE)):
                self._update_series_info()
            time.sleep(CHECK_EVERY.total_seconds())

    def update_now(self, reason="manual"):
        """Download and rebuild the playlists now. Returns the counts, or None when it failed
        or another update was already running."""
        with self._lock:
            if self.busy:
                return None
            self.busy = True
        started = datetime.now()
        self.last_error, self.progress, self.phase = None, (0, 0), "playlist"
        self._message("Updating Playlists", T("Downloading the provider playlist…"))
        try:
            counts = update_playlists(folder=self.folder,
                                      progress=lambda read, kept: setattr(self, "progress", (read, kept)))
            seconds = (datetime.now() - started).seconds
            self.last_result = counts
            self.phase = "series"
            self._update_series_info()
            self._message("Playlists Updated",
                          T("Live {live}, Movies {movies}, Series {series} in {time}.\n"
                            "Reopen Live / Movies / Series to see the new lists.",
                            live=counts["Live"], movies=counts["Movies"], series=counts["Series"],
                            time=f"{seconds // 60}m{seconds % 60:02d}s"))
            return counts
        except Exception as e:
            self.last_error = e
            self._message("Playlist Update Failed", T("{error}\nThe current playlists are kept.", error=e))
            return None
        finally:
            self.busy = False
            self.progress = self.phase = None

    def wait_until_idle(self, timeout=None):
        """Wait for a running update to finish (True) or the timeout to pass (False)."""
        end = None if timeout is None else time.time() + timeout
        while self.busy:
            if end is not None and time.time() > end:
                return False
            time.sleep(1)
        return True

    def _update_series_info(self):
        """Series covers/details; a failure only means episode images are used as posters."""
        try:
            update_series_info(self.folder)
        except Exception as e:
            error_log.error("Series details update failed", e)

    def _message(self, title, message):
        if "fail" in title.lower() or "error" in title.lower():
            error_log.error(f"[{title}] {message}")     # kept in Logs\errors.log
        notify = self.notify
        if not notify:
            return
        try:
            notify(title, message)
        except Exception:
            pass


if __name__ == "__main__":
    t = time.time()
    result = update_playlists()
    print(f"Done in {time.time() - t:.0f}s: {dict(result)}")
