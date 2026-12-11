"""Programme guide (XMLTV / EPG) shared by all player windows.

Two guides are combined: the provider's own (xmltv.php of the Xtream login, ~25 s; its
channel ids are the tvg-id of the playlist entries that have one) and the online guide
(EPG_URL or the file/address chosen in Settings: ~650 MB of XML, 1.3M programmes; ~100 MB
as .gz). Each is downloaded and stream-parsed at the same time in a background thread,
keeping only a time window around "now"; the provider's comes first, so the guide is usable
sooner, and each finished source is published at once. Both are re-downloaded every
REFRESH_EVERY while the app runs; the previous guide stays available until a refresh has
finished. A failing source is logged and skipped.
Playlist channels rarely carry a usable tvg-id, so they are matched to EPG channels
by tvg-id first (the provider's guide wins) and otherwise by a normalised "COUNTRY| Name"
key over both guides (the channel with the most programmes wins a shared key).
"""
import error_log
import gzip
import io
import os
import re
import threading
import unicodedata
from collections import defaultdict, namedtuple
from datetime import datetime, timedelta, timezone
from xml.etree.ElementTree import iterparse

Programme = namedtuple("Programme", "start stop title desc")  # start/stop: aware UTC datetimes

PAST_HOURS = 6        # keep programmes that ended at most this long ago
FUTURE_DAYS = 3       # ... and that start at most this far ahead
MAX_DESC = 400        # characters of description kept per programme
EPG_URL = "https://iptv-epg.org/files/epg-tanteplntp.xml"
REFRESH_EVERY = timedelta(hours=6)  # re-download so listings stay current

NUMBER_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
                "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10"}
NOISE_WORDS = {"uhd", "fhd", "hd", "sd", "4k", "8k", "hevc", "h264", "h265", "raw",
               "vip", "backup", "multi", "fps"}
NOISE_RE = re.compile(r"^(\d+fps|\d{3,4}p)$")


# ---------------------------------------------------------------- matching keys
def split_country(name):
    """'BE| VRT 1 HD' -> ('BE', 'VRT 1 HD'); 'UK - BBC One' -> ('UK', 'BBC One')."""
    m = re.match(r"^\s*([A-Za-z]{2,4})\s*(?:\||-|:)\s*(.+)$", name or "")
    return (m.group(1).upper(), m.group(2)) if m else ("", name or "")


def normalize(text):
    """Comparable form of a channel name: no quality tags, number words as digits."""
    text = unicodedata.normalize("NFKC", text).lower()      # also turns ᴿᴬᵂ into raw
    text = re.sub(r"\(.*?\)|\[.*?\]", " ", text)
    words = []
    for word in re.findall(r"[a-z0-9+]+", text):
        if word in NOISE_WORDS or NOISE_RE.match(word):
            continue
        word = NUMBER_WORDS.get(word, word)
        if word == "sports":
            word = "sport"
        words.append(word)
    return "".join(words)


def channel_key(name):
    country, rest = split_country(name)
    return country, normalize(rest)


def parse_xmltv_time(value):
    """'20261208200000 +0000' -> aware datetime (UTC assumed when no offset)."""
    value = (value or "").strip()
    try:
        if len(value) > 14:
            return datetime.strptime(value[:20], "%Y%m%d%H%M%S %z")
        return datetime.strptime(value[:14], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def provider_sources():
    """The provider's guide address (built from the login; never stored or logged), or []."""
    try:
        from playlist_updater import read_provider_login
        host, user, password = read_provider_login()
    except Exception:
        return []
    from urllib.parse import urlencode
    return [f"{host}/xmltv.php?" + urlencode({"username": user, "password": password})]


def download_candidates(url):
    """For an http(s) .xml URL try the much smaller .xml.gz first, then the URL itself."""
    if url.lower().startswith(("http://", "https://")) and url.lower().endswith(".xml"):
        return [url + ".gz", url]
    return [url]


# ---------------------------------------------------------------- the guide
class EpgGuide:
    def __init__(self, extra_sources=None):
        """extra_sources() -> guides loaded before the main source (the provider's)."""
        self.extra_sources = extra_sources or (lambda: [])
        self.loading = False
        self.error = None
        self.source = None
        self.loaded_at = None
        self._programmes = {}         # epg channel id -> [Programme] sorted by start
        self._ids_lower = {}          # lower-case epg id -> epg id
        self._by_key = {}             # (country, normalized name) -> epg id
        self._by_country = defaultdict(list)  # country -> [(normalized name, epg id)]
        self._by_name = {}            # normalized name (any country) -> epg id
        self._match_cache = {}
        self._lock = threading.Lock()
        self._refresh_thread = None

    @property
    def state(self):
        """ready (a guide is available, possibly while refreshing) | loading | error | empty"""
        if self._programmes:
            return "ready"
        if self.loading:
            return "loading"
        return "error" if self.error else "empty"

    # ---------- loading ----------
    def load_async(self, source=EPG_URL, force=False):
        """Load in a background thread unless this source is loaded and fresh, or already loading.
        Also starts the periodic refresh (once)."""
        source = source or EPG_URL
        with self._lock:
            fresh = (self.loaded_at is not None and source == self.source
                     and datetime.now(timezone.utc) - self.loaded_at < REFRESH_EVERY)
            if self.loading or (fresh and not force):
                return
            self.loading, self.source = True, source
        threading.Thread(target=self._load, args=(source,), name="EpgLoader", daemon=True).start()
        if self._refresh_thread is None:
            self._refresh_thread = threading.Thread(target=self._refresh_loop, name="EpgRefresh", daemon=True)
            self._refresh_thread.start()

    def _refresh_loop(self):
        while True:
            threading.Event().wait(REFRESH_EVERY.total_seconds())
            self.load_async(self.source)

    def _open(self, source):
        """Binary stream of the XML (decompressed if gzip), plus a description of where it came from."""
        if os.path.isfile(source):
            stream, origin = open(source, "rb"), source
        else:
            import requests
            last_error = None
            for url in download_candidates(source):
                try:
                    response = requests.get(url, stream=True, timeout=60,
                                            headers={"User-Agent": "IPTV-Player"})
                    response.raise_for_status()
                    response.raw.decode_content = True     # undo HTTP-level compression
                    # Don't let urllib3 close the stream at EOF: gzip reads once more past the
                    # end to look for another member, which would fail with "read of closed file"
                    response.raw.auto_close = False
                    stream, origin = response.raw, url
                    break
                except Exception as e:
                    last_error = e
            else:
                raise last_error
        buffered = io.BufferedReader(stream, buffer_size=1 << 20)
        if buffered.peek(2)[:2] == b"\x1f\x8b":                # gzip file (e.g. .xml.gz)
            return gzip.GzipFile(fileobj=buffered), origin
        return buffered, origin

    def _load(self, source):
        """Load the extra sources (the provider's guide), then `source`; publish after each."""
        now = datetime.now(timezone.utc)
        parts, errors = [], []
        try:
            for number, src in enumerate(list(self.extra_sources()) + [source]):
                try:
                    names, programmes = self._parse(src, now)
                except Exception as e:
                    errors.append(error_log.redact(e))
                    error_log.error("EPG load failed: " + error_log.redact(e)
                                    + (" (keeping the previous guide)" if self._programmes else ""))
                    continue
                parts.append((number, names, programmes))
                self._publish(parts, now)
            if not parts:
                self.error = "; ".join(errors) or "no guide"
        finally:
            self.loading = False

    def _parse(self, source, now):
        """({epg id: [display names]}, {epg id: [Programme]}) of one XMLTV source."""
        keep_from = now - timedelta(hours=PAST_HOURS)
        keep_until = now + timedelta(days=FUTURE_DAYS)
        names = {}                                   # epg id -> [display names]
        programmes = defaultdict(list)
        stream, origin = self._open(source)
        try:
            context = iterparse(stream, events=("start", "end"))
            _, root = next(context)
            for event, el in context:
                if event != "end":
                    continue
                if el.tag == "programme":
                    cid = (el.get("channel") or "").strip()
                    title = (el.findtext("title") or "").strip()
                    if cid and title and title != "No Data":
                        start = parse_xmltv_time(el.get("start"))
                        stop = parse_xmltv_time(el.get("stop"))
                        if start and stop and stop > keep_from and start < keep_until:
                            desc = (el.findtext("desc") or "").strip()
                            if desc.startswith("http"):
                                desc = ""
                            programmes[cid].append(Programme(start.astimezone(timezone.utc),
                                                             stop.astimezone(timezone.utc),
                                                             title, desc[:MAX_DESC]))
                    root.clear()                     # free parsed elements as we go
                elif el.tag == "channel":
                    names[el.get("id")] = [d.text or "" for d in el.findall("display-name")]
                    root.clear()
        finally:
            stream.close()
        if not programmes:
            raise ValueError("the EPG contained no programmes")
        for plist in programmes.values():
            plist.sort(key=lambda p: p.start)
        return names, programmes

    def _publish(self, parts, now):
        """Index the parsed sources together; ids get the source number ('0:BBC1.uk')."""
        merged, ids_lower, names = {}, {}, {}
        for number, part_names, programmes in reversed(parts):      # the first source wins an id
            for cid, plist in programmes.items():
                key = f"{number}:{cid}"
                merged[key] = plist
                ids_lower[cid.lower()] = key
                names[key] = part_names.get(cid) or [cid]
        by_key, by_country, by_name = {}, defaultdict(list), {}
        # Index only channels that have programmes; the fullest channel wins a shared key
        for key in sorted(merged, key=lambda c: len(merged[c])):
            for display in names[key]:
                country, norm = channel_key(display)
                if not norm:
                    continue
                by_key[(country, norm)] = key
                by_country[country].append((norm, key))
                by_name[norm] = key
        with self._lock:
            self._programmes = merged
            self._ids_lower = ids_lower
            self._by_key, self._by_country, self._by_name = by_key, by_country, by_name
            self._match_cache = {}
            self.loaded_at = now
            self.error = None

    # ---------- lookups ----------
    def match(self, channel):
        """EPG channel id for a playlist channel dict ({name, tvg_id, ...}), or None."""
        if self.state != "ready" or not channel:
            return None
        name, tvg_id = channel.get("name", ""), (channel.get("tvg_id") or "").strip()
        cache_key = (name, tvg_id)
        if cache_key in self._match_cache:
            return self._match_cache[cache_key]

        cid = self._ids_lower.get(tvg_id.lower()) if tvg_id else None
        if not cid:
            country, norm = channel_key(name)
            if norm:
                cid = self._by_key.get((country, norm))
                if not cid and not country:
                    cid = self._by_name.get(norm)
                if not cid and len(norm) >= 4:
                    # Regional variants, e.g. 'ITV 1' -> 'ITV1 London': shortest name starting with ours
                    candidates = [(len(n), n, c) for n, c in self._by_country.get(country, []) if n.startswith(norm)]
                    if candidates:
                        cid = min(candidates)[2]
        self._match_cache[cache_key] = cid
        return cid

    def programmes(self, channel):
        cid = self.match(channel)
        return self._programmes.get(cid, []) if cid else []

    def now_next(self, channel, now=None):
        """(current programme or None, next programme or None)."""
        now = now or datetime.now(timezone.utc)
        current = upcoming = None
        for p in self.programmes(channel):
            if p.start <= now < p.stop:
                current = p
            elif p.start >= now:
                upcoming = p
                break
        return current, upcoming

    def upcoming(self, channel, now=None):
        """Programmes from the current one onwards."""
        now = now or datetime.now(timezone.utc)
        return [p for p in self.programmes(channel) if p.stop > now]


GUIDE = EpgGuide(extra_sources=provider_sources)   # one guide for the whole app
