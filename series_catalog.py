"""Group series episodes (one M3U entry each) into series, with cover art and details.

Episode names look like 'EN - The Handmaid's Tale (2017) S01 E01'; everything before
'Sxx Eyy' is the series title. Covers, plot, genre, rating and year come from the
provider's series list (player_api.php?action=get_series), saved by playlist_updater
as series_info.json for the series in Series.m3u. Episode images are a mix of posters
and landscape stills, so they are only a fallback when a series has no cover there.
"""
import json
import os
import re

SERIES_INFO_FILE = "series_info.json"
EPISODE_RE = re.compile(r"^(?P<title>.*?)\s*S(?P<season>\d{1,4})\s*E(?P<episode>\d{1,5})\b\s*(?P<rest>.*)$",
                        re.IGNORECASE)

_info_cache = {"mtime": None, "data": {}}


def parse_episode(channel):
    """(series title, season, episode, rest) for an episode channel dict; cached on the dict."""
    parsed = channel.get("_episode")
    if parsed is None:
        m = EPISODE_RE.match(channel.get("name", ""))
        if m:
            parsed = (m.group("title").strip(" -"), int(m.group("season")), int(m.group("episode")),
                      m.group("rest").strip(" -"))
        else:                                    # not 'Sxx Eyy': treat as a one-episode series
            parsed = (channel.get("name", "").strip(), 0, 0, "")
        channel["_episode"] = parsed
    return parsed


def load_series_info(path=SERIES_INFO_FILE):
    """{series name: {cover, plot, genre, rating, year}}; re-read only when the file changed."""
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return {}
    if _info_cache["mtime"] != mtime:
        try:
            with open(path, "r", encoding="utf-8") as f:
                _info_cache["data"] = json.load(f)
        except (OSError, ValueError):
            _info_cache["data"] = {}
        _info_cache["mtime"] = mtime
    return _info_cache["data"]


def _image_rank(url):
    """Lower is more poster-like (portrait TMDB posters first, small provider thumbnails last)."""
    if not url:
        return 9
    if "w600_and_h900" in url:
        return 0
    if "image.tmdb.org" in url and "/original/" in url:
        return 1
    if "media-amazon.com" in url:
        return 2
    if "themoviedb.org" in url:
        return 3
    if "/t/p/w185/" in url or "/t/p/w154/" in url:      # mostly 16:9 episode stills
        return 5
    return 6


def best_episode_image(episodes):
    """Most poster-like image among the episodes; ties go to the image shared by most episodes."""
    counts = {}
    for ep in episodes:
        logo = ep.get("logo") or ""
        counts[logo] = counts.get(logo, 0) + 1
    return min(counts, key=lambda url: (_image_rank(url), -counts[url])) if counts else ""


def group_series(channels):
    """Series dicts in first-seen order:
    {name, logo, group, episodes (sorted by season/episode), seasons, info}."""
    info = load_series_info()
    by_title = {}
    for ch in channels:
        title, _, _, _ = parse_episode(ch)
        series = by_title.get(title)
        if series is None:
            series = by_title[title] = {"name": title, "group": ch.get("group", ""), "episodes": []}
        series["episodes"].append(ch)
    result = []
    for title, series in by_title.items():
        series["episodes"].sort(key=lambda ch: parse_episode(ch)[1:3])
        series["seasons"] = sorted({parse_episode(ch)[1] for ch in series["episodes"]})
        series["info"] = info.get(title, {})
        series["logo"] = series["info"].get("cover") or best_episode_image(series["episodes"])
        series["is_series"] = True
        result.append(series)
    return result


def slim_series_info(api_series, wanted_titles):
    """Reduce the provider's get_series JSON to the fields we show, for our series only."""
    out = {}
    for item in api_series or []:
        name = (item.get("name") or "").strip()
        if name not in wanted_titles:
            continue
        year = (item.get("releaseDate") or item.get("release_date") or "")[:4]
        out[name] = {
            "cover": item.get("cover") or "",
            "plot": (item.get("plot") or "").strip()[:700],
            "genre": item.get("genre") or "",
            "rating": item.get("rating") or "",
            "year": year if year.isdigit() else "",
        }
    return out
