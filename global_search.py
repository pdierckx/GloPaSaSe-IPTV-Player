"""Search Live, Movies and Series at once (the start screen's search box).

INDEX reads Live.m3u, Movies.m3u and Series.m3u in a background thread (names and groups
only; ~3 s, mostly the 70 MB Series file) and keeps one entry per live channel, per movie
and per series (episodes folded by the title before 'Sxx Eyy', like series_catalog). It is
rebuilt only when a playlist file changes, so reopening the start screen is instant.

An entry is a dict {kind: "Live"|"Movies"|"Series", name, group, key, episodes}; key is
the stream URL for channels and movies (holds the login: never show or log it) and the
series title for series. The player opens an entry with IPTVPlayer(open_item=entry).
"""
import m3u
from radio import is_radio
import os
import re
import threading
import unicodedata

from series_catalog import EPISODE_RE

FILES = (("Live", "Live.m3u"), ("Movies", "Movies.m3u"), ("Series", "Series.m3u"))
KINDS = ["Live", "Radio", "Movies", "Series"]     # radio: the stations of Live.m3u (radio.py)
PER_KIND = 40                    # results shown per kind
PREFIX_RE = re.compile(r"^\s*(?:\|?[A-Z]{2,6}\|\s*|[A-Z]{2,6}\s+-\s+)")   # 'BE| ', '|NL| ', 'EN - '
WORD_RE = re.compile(r"[^\w]+")


def normalise(text):
    """Lower case without accents: 'Café' and 'cafe' match."""
    text = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in text if not unicodedata.combining(c))


def bare_name(name):
    """Name without its country prefix ('BE| VTM' -> 'VTM'), for ranking."""
    return PREFIX_RE.sub("", name)


class SearchIndex:
    def __init__(self):
        self.entries = []        # (normalised name, normalised bare name, entry)
        self.state = "empty"     # empty | loading | ready
        self._mtimes = None
        self._lock = threading.Lock()

    def _file_mtimes(self):
        result = []
        for _, path in FILES:
            try:
                result.append(os.path.getmtime(path))
            except OSError:
                result.append(None)
        return tuple(result)

    def load_async(self, on_ready=None):
        """Build (or rebuild after a playlist update) in the background; on_ready() is
        called from that thread when done."""
        with self._lock:
            if self.state == "loading" or (self.state == "ready" and self._mtimes == self._file_mtimes()):
                if self.state == "ready" and on_ready:
                    on_ready()
                return
            self.state = "loading"
        threading.Thread(target=self._build, args=(on_ready,), daemon=True).start()

    def _build(self, on_ready):
        mtimes = self._file_mtimes()
        entries = []
        for kind, path in FILES:
            try:
                entries.extend(self._read(kind, path))
            except OSError:
                pass
        self.entries = [(normalise(e["name"]), normalise(bare_name(e["name"])), e) for e in entries]
        self._mtimes = mtimes
        self.state = "ready"
        if on_ready:
            on_ready()

    @staticmethod
    def _read(kind, path):
        series = {}
        result = []
        name = group = None
        with open(path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                if line.startswith("#EXTINF:"):
                    attrs, name = m3u.parse_extinf(line)
                    group = attrs.get("group-title", "")
                elif name is not None and line.strip() and not line.startswith("#"):
                    if kind == "Series":
                        m = EPISODE_RE.match(name)
                        title = m.group("title").strip(" -") if m else name
                        entry = series.get(title)
                        if entry is None:
                            entry = series[title] = {"kind": kind, "name": title, "group": group,
                                                     "key": title, "episodes": 0}
                            result.append(entry)
                        entry["episodes"] += 1
                    else:
                        url = line.strip()
                        entry_kind = "Radio" if kind == "Live" and is_radio(name, group, url) else kind
                        result.append({"kind": entry_kind, "name": name, "group": group, "key": url,
                                       "episodes": 0})
                    name = None
        return result

    def search(self, query, per_kind=PER_KIND, allowed=None):
        """{kind: (shown entries, total matches)} for entries whose name contains every word
        of query. Best first: name starts with the query, then all words start a word, then
        the rest; shorter names first within each."""
        words = [w for w in WORD_RE.split(normalise(query)) if w]
        results = {kind: [] for kind in KINDS}
        if not words or self.state != "ready":
            return {kind: ([], 0) for kind in KINDS}
        phrase = " ".join(words)
        for norm, bare, entry in self.entries:
            if all(w in norm for w in words) and (allowed is None or allowed(entry)):
                if bare.startswith(phrase) or norm.startswith(phrase):
                    rank = 0
                else:
                    name_words = WORD_RE.split(norm)
                    rank = 1 if all(any(n.startswith(w) for n in name_words) for w in words) else 2
                results[entry["kind"]].append((rank, len(bare), entry))
        out = {}
        for kind, found in results.items():
            found.sort(key=lambda r: (r[0], r[1]))
            out[kind] = ([e for _, _, e in found[:per_kind]], len(found))
        return out


INDEX = SearchIndex()
