"""Radio: which entries of Live.m3u are radio stations (the Radio section; Live then shows the rest).

The playlist has no radio flag, and the provider's own (stream_type "radio_streams" in
get_live_streams, cached by catchup.py as ARCHIVE.radio) misses most stations (Radio 538, Qmusic,
the whole "NL| RADIO LIVE" category are "live"). So a live entry is radio when
  - the provider flags its stream id as radio, or
  - its category name contains the word RADIO, or
  - its name contains RADIO, FM or QMUSIC, unless its category is about events or sport
    (PPV, EVENT, SPORT, FLO: "ONE WORLD RADIO Live from Tomorrowland" is video) or the
    name starts with "TV|" ("TV| FM" is a TV channel).
"""
import re

from playlist_updater import classify

RADIO_GROUP = re.compile(r"\bRADIO\b", re.I)
RADIO_NAME = re.compile(r"\bRADIO\b|\bFM\b|\bQMUSIC\b", re.I)
NOT_RADIO_GROUP = re.compile(r"PPV|EVENT|SPORT|\bFLO\b", re.I)
NOT_RADIO_NAME = re.compile(r"^\s*TV\s*\|", re.I)
LIVE_KINDS = ("Live", "Radio")      # content types of Live.m3u: channel list, favourites, zapping
STREAM_ID = re.compile(r"/(\d+)(?:\.\w+)?/?$")


def provider_ids():
    """Stream ids the provider flags as radio (catch-up cache; empty until it has loaded)."""
    try:
        from catchup import ARCHIVE
        return ARCHIVE.radio
    except Exception:
        return set()


def is_radio(name, group, url, flagged=None):
    """Is this live playlist entry a radio station? flagged: provider radio stream ids."""
    if classify(url or "") != "Live":
        return False
    if flagged is None:
        flagged = provider_ids()
    m = STREAM_ID.search((url or "").strip())
    if m and m.group(1) in flagged:
        return True
    group = group or ""
    if RADIO_GROUP.search(group):
        return True
    if NOT_RADIO_GROUP.search(group) or NOT_RADIO_NAME.search(name or ""):
        return False
    return bool(RADIO_NAME.search(name or ""))


def channel_is_radio(ch, flagged=None):
    """is_radio for a channel dict, cached on it as _radio (Live.m3u has ~16,000 entries)."""
    value = ch.get("_radio")
    if value is None:
        value = ch["_radio"] = is_radio(ch.get("name"), ch.get("group"), ch.get("url"), flagged)
    return value
