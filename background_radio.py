"""Radio in the background: a station keeps playing after the window is closed to the tray.

`BackgroundRadio` (one per program, made by main() and kept as `background.CONTROLLER.radio`)
plays a station with its own audio-only libVLC instance, independent of the window's player
(which is released when the window closes). main() hands the window's radio station over to
it when the window closes to the tray (`IPTVPlayer.radio_handover`), and takes it back into
the window, in Radio mode, when the window opens again. The tray menu plays the last station
or a favourite radio station, and stops it.

A dropped stream is restarted (`RETRY_DELAYS`), like live TV in the window. With a
subscription of one connection a scheduled recording needs it: `yield_to` (set by main())
then stops the radio. Only the station's name is saved (`LAST_KEY` in app_settings.json);
its URL holds the login and is looked up in Live.m3u.
"""
import json
import os
import threading
import time

import m3u
import radio
import volume_level
from player_util import load_app_settings, save_app_setting

LAST_KEY = "background_radio"       # app_settings.json: name of the last station played
LIVE_PLAYLIST = "Live.m3u"
FAVORITES_FILE = "favorites.json"
RETRY_DELAYS = (2, 4, 8, 15, 30)    # seconds before each restart after a drop (then every 30 s)
STALL_AFTER = 20                    # seconds without new data count as a drop
START_TIMEOUT = 20                  # ... before the first data
MAX_FAVOURITES = 20                 # stations in the tray's submenu


def last_station():
    return load_app_settings().get(LAST_KEY) or None


def radio_favourites(favorites_file=FAVORITES_FILE, playlist=LIVE_PLAYLIST, flagged=None):
    """[(name, url)] of the favourites that are radio stations, in Favorites order."""
    try:
        with open(favorites_file, "r", encoding="utf-8") as f:
            order = [n for n in json.load(f) if isinstance(n, str)]
    except (OSError, ValueError, TypeError):
        return []
    if not order:
        return []
    wanted = set(order)
    found = {}
    try:
        with open(playlist, encoding="utf-8", errors="ignore") as f:
            for ch in m3u.parse(f):
                if ch["name"] in wanted and ch["name"] not in found \
                        and radio.channel_is_radio(ch, flagged):
                    found[ch["name"]] = ch["url"]
    except OSError:
        return []
    return [(name, found[name]) for name in order if name in found][:MAX_FAVOURITES]


def find_url(name, playlist=LIVE_PLAYLIST):
    from recording_scheduler import find_stream_url
    return find_stream_url(name, playlist)


def _vlc():
    for path in (r"C:\Program Files\VideoLAN\VLC", r"C:\Program Files (x86)\VideoLAN\VLC"):
        if os.path.exists(path):
            try:
                os.add_dll_directory(path)
            except OSError:
                pass
            break
    import vlc
    return vlc


class BackgroundRadio:
    def __init__(self):
        self.station = None              # (name, url) while it should play
        self.volume = 60                 # the user's volume (0-100), before levelling
        self.on_change = None            # () -> None: playing / stopped (refreshes the tray menu)
        self.on_yield = None             # (name) -> None: stopped because a recording needs the connection
        self.yield_to = None             # () -> bool: a recording needs the one connection
        self._instance = self._player = None
        self._lock = threading.RLock()
        self._thread = None
        self._wake = threading.Event()

    @property
    def playing(self):
        return self.station is not None

    # ---- control (any thread) ----
    def play(self, name, url, volume=None):
        """Play a station (replaces the one playing)."""
        if volume is not None:
            self.volume = max(0, min(100, int(volume)))
        with self._lock:
            self.station = (name, url)
            self._start()
        save_app_setting(LAST_KEY, name)
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._watch, name="BackgroundRadio", daemon=True)
            self._thread.start()
        self._changed()

    def stop(self):
        """Stop; returns the station that played ((name, url)) or None."""
        with self._lock:
            station, self.station = self.station, None
            if self._player:
                self._player.stop()
        self._wake.set()
        if station:
            self._changed()
        return station

    def release(self):
        self.stop()
        with self._lock:
            if self._player:
                self._player.release()
            if self._instance:
                self._instance.release()
            self._player = self._instance = None

    # ---- internals ----
    def _changed(self):
        if self.on_change:
            try:
                self.on_change()
            except Exception:
                pass

    def _start(self):
        """(Re)start the current station (lock held)."""
        if self._instance is None:
            vlc = _vlc()
            self._instance = vlc.Instance("--quiet", "--no-video")
            self._player = self._instance.media_player_new()
        name, url = self.station
        media = self._instance.media_new(url)
        media.add_option(":network-caching=1500")
        self._player.set_media(media)
        media.release()
        self._player.play()
        self._started = time.monotonic()
        self._bytes, self._bytes_at = 0, time.monotonic()
        self._volume_set = False
        self._wake.set()

    def _level_volume(self, name):
        """The user's volume with the channel's levelling gain (volume_level.py), if that is on."""
        if not load_app_settings().get("even_volume", True):
            return self.volume
        gain = volume_level.LevelStore().get(name)
        return volume_level.scaled_volume(self.volume, gain or 0.0)

    def _read_bytes(self):
        try:
            media = self._player.get_media()
            if media is None:
                return 0
            import vlc
            stats = vlc.MediaStats()
            media.get_stats(stats)
            return stats.read_bytes
        except Exception:
            return 0

    def _dropped(self):
        """Ended, failed, or no new data for a while."""
        import vlc
        state = self._player.get_state()
        if state in (vlc.State.Ended, vlc.State.Error):
            return True
        now = time.monotonic()
        read = self._read_bytes()
        if read > self._bytes:
            self._bytes, self._bytes_at = read, now
            return False
        limit = START_TIMEOUT if self._bytes == 0 else STALL_AFTER
        return now - self._bytes_at > limit

    def _watch(self):
        attempt = 0
        retry_at = None
        healthy_since = None
        while True:
            self._wake.wait(1)
            self._wake.clear()
            with self._lock:
                if self.station is None or self._player is None:
                    retry_at = healthy_since = None
                    attempt = 0
                    continue
                name = self.station[0]
                if self.yield_to:
                    try:
                        must_yield = self.yield_to()
                    except Exception:
                        must_yield = False
                    if must_yield:
                        self._player.stop()
                        self.station = None
                        yielded = name
                    else:
                        yielded = None
                else:
                    yielded = None
                if yielded is None:
                    if retry_at is not None:
                        if time.monotonic() >= retry_at:
                            retry_at = None
                            self._start()
                        continue
                    if not self._volume_set and self._player.is_playing():
                        self._volume_set = self._player.audio_set_volume(self._level_volume(name)) == 0
                    if self._dropped():
                        self._player.stop()
                        retry_at = time.monotonic() + RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)]
                        attempt += 1
                        healthy_since = None
                    elif self._bytes and healthy_since is None:
                        healthy_since = time.monotonic()
                    elif healthy_since and time.monotonic() - healthy_since > 60:
                        attempt = 0
            if yielded:
                self._changed()
                if self.on_yield:
                    self.on_yield(yielded)
