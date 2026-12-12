"""Search the programme guide by title, across all channels of the live playlist.

The guide (epg.GUIDE) knows its own channel ids; the playlist channels are linked to them
with GUIDE.match (~2 s for Live.m3u, so `prepare` runs on a worker thread and is redone
only when the guide or the playlist changes). Several playlist entries often share one
guide channel (HD / FHD / 4K variants): a result shows one of them, chosen by `pick`
(a favourite first, then the shortest name), among those `allowed` (not hidden, not
locked). A search matches programmes whose title contains all words (case and accents
ignored) that have not ended, soonest first.
"""
import os
import threading
import unicodedata
from datetime import datetime, timedelta, timezone

import m3u

LIMIT = 300
SAME_WITHIN = timedelta(minutes=30)    # one channel's guides may differ a few minutes


def fold(text):
    """Lower case without accents, for comparing titles."""
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()


def pick(channels, favourites=()):
    """The playlist entry to show for one guide channel."""
    return min(channels, key=lambda ch: (ch["name"] not in favourites, len(ch["name"]), ch["name"]))


def titles(programmes):
    """[(folded title, programme)] of one guide channel, folded once for all searches."""
    return [(fold(p.title), p) for p in programmes]


def search(entries, linked, query, now=None, limit=LIMIT, choose=pick):
    """[(programme, channel)] whose title contains every word of query, not yet ended,
    soonest first. entries: {guide id: titles(...)}; linked: {guide id: [channels]}
    (only the allowed ones; ids without any are skipped)."""
    words = fold(query).split()
    if not words:
        return []
    now = now or datetime.now(timezone.utc)
    found = []
    for cid, channels in linked.items():
        if not channels:
            continue
        hits = [p for title, p in entries.get(cid, ()) if p.stop > now and all(w in title for w in words)]
        if hits:
            channel = choose(channels)
            found.extend((p, channel) for p in hits)
    found.sort(key=lambda hit: (hit[0].start, hit[1]["name"]))
    # The same broadcast from two guides (or two playlist entries with the same name): once
    kept, seen = [], {}
    for p, channel in found:
        key = (channel["name"], fold(p.title))
        if key in seen and p.start - seen[key] < SAME_WITHIN:
            continue
        seen[key] = p.start
        kept.append((p, channel))
        if len(kept) == limit:
            break
    return kept


class GuideSearch:
    def __init__(self, guide, playlist="Live.m3u"):
        self.guide = guide
        self.playlist = playlist
        self._key = None
        self._linked = {}                  # guide id -> [playlist channels]
        self._entries = {}                 # guide id -> titles(...)
        self._lock = threading.Lock()
        self.preparing = False
        self._waiting = []                 # callbacks of prepare_async

    def _current_key(self):
        try:
            stamp = os.stat(self.playlist).st_mtime
        except OSError:
            stamp = None
        # each guide source publishes a new programme dict (epg._publish); loaded_at is the
        # same for all sources of one load, so it would miss the ones that arrive later
        return (id(self.guide._programmes), len(self.guide._programmes), stamp)

    @property
    def ready(self):
        return self._key is not None and self._key == self._current_key()

    def prepare(self):
        """Link the playlist to the guide (on a worker thread; ~2 s)."""
        key = self._current_key()
        if key == self._key or self.guide.state != "ready":
            return
        try:
            with open(self.playlist, encoding="utf-8", errors="ignore") as f:
                channels = m3u.parse(f.read().splitlines())
        except OSError:
            channels = []
        linked = {}
        for channel in channels:
            if channel["name"].lstrip().startswith("#"):
                continue                   # "##### MY NETWORK #####": a separator, not a channel
            cid = self.guide.match(channel)
            if cid:
                linked.setdefault(cid, []).append(channel)
        programmes = self.guide._programmes
        entries = {cid: titles(programmes.get(cid, ())) for cid in linked}
        with self._lock:
            self._linked, self._entries, self._key = linked, entries, key

    def prepare_async(self, done=None):
        """prepare() on a worker thread, then done(). While one runs, done joins its list; it
        links again as long as the guide changed meanwhile (a later source arrived)."""
        with self._lock:
            if done:
                self._waiting.append(done)
            if self.preparing:
                return
            self.preparing = True

        def run():
            try:
                for _ in range(10):
                    self.prepare()
                    if self.ready or self.guide.state != "ready":
                        break
            finally:
                with self._lock:
                    self.preparing = False
                    waiting, self._waiting = self._waiting, []
                for callback in waiting:
                    callback()
        threading.Thread(target=run, name="GuideSearch", daemon=True).start()

    def search(self, query, allowed=lambda ch: True, favourites=(), now=None, limit=LIMIT):
        with self._lock:
            linked = {cid: [ch for ch in chans if allowed(ch)] for cid, chans in self._linked.items()}
            entries = self._entries
        return search(entries, linked, query, now, limit,
                      choose=lambda chans: pick(chans, favourites))
