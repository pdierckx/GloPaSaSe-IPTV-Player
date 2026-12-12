"""Even volume across channels: measure how loud what plays is and turn the volume up or down.

VLC's own levelling filters (normvol, compressor) can't be used here: libVLC 3 ignores
`--audio-filter` (its player keeps its own empty filter list; measured: no effect), and only its
equalizer gets through. So the player measures the sound itself, through Windows' peak meter of
this program's audio session (IAudioMeterInformation). That meter reads the sound *before* the
volume is applied, so it tells how loud the channel is, whatever the volume.

`Meter` (a worker thread with its own COM apartment) samples the peak 10 times a second; `Leveller`
turns those samples into a gain in dB towards `TARGET_DB`, changing it slowly so music and speech
inside one programme are not pumped up and down; `LevelStore` remembers the gain per live channel
(volume_levels.json), so a channel starts at its usual level next time.

The gain is applied by the player on top of the user's volume: `scaled_volume`. VLC (and
`apply_volume` while sharing) turns a volume v into an amplitude of (v/100)³, so a gain of g dB is
v × 10^(g/60).
"""
import json
import math
import os
import threading
import time
from collections import deque
from ctypes import byref, c_float

LEVELS_FILE = "volume_levels.json"
TARGET_DB = -10.0          # mean peak level (dBFS) everything is brought to; speech channels are ~-14
MAX_CUT = 12.0             # never more than this much quieter…
MAX_BOOST = 6.0            # …or louder (louder clips sooner)
SILENCE_DB = -45.0         # samples below this (pauses, silence) are not counted
WINDOW = 100               # samples (10 s at 10 per second) the level is taken over
FIRST_AFTER = 30           # samples (3 s of sound) before a first adjustment of an unknown channel
FAST_STEP = 1.5            # dB per second at first (a channel that is new or far off)…
SLOW_STEP = 0.25           # …and once settled (so a quiet scene isn't pumped up at once)
FAST_FOR = 15.0            # seconds of sound with fast steps after a start


def to_db(value):
    return 20 * math.log10(value) if value > 0 else -120.0


def scaled_volume(volume, gain_db, maximum=200):
    """The VLC volume (0–200) that plays `volume` (0–100) `gain_db` louder or quieter."""
    if volume <= 0:
        return 0
    return max(0, min(maximum, round(volume * 10 ** (gain_db / 60))))


def wanted_gain(level_db):
    """The gain that brings a measured level to TARGET_DB, within the limits."""
    return max(-MAX_CUT, min(MAX_BOOST, TARGET_DB - level_db))


class Leveller:
    """Gain in dB for what plays now, from the meter's peak samples (`add`, 10 per second)."""

    def __init__(self, gain=None):
        self.start(gain)

    def start(self, gain=None):
        """A new channel or video: `gain` is the one remembered for it, None when unknown."""
        self.samples = deque(maxlen=WINDOW)
        self.known = gain is not None
        self.gain = gain or 0.0
        self.sound_seconds = 0.0          # how long sound has been measured since the start
        self.settled = False              # adjusted at least once

    def add(self, peak):
        db = to_db(peak)
        if db >= SILENCE_DB:
            self.samples.append(db)
            self.sound_seconds += 0.1

    def level(self):
        """The measured level (mean of the peak samples in dB), None while too little sound."""
        if len(self.samples) < (FIRST_AFTER if not self.known else WINDOW // 2):
            return None
        return sum(self.samples) / len(self.samples)

    def update(self, seconds=1.0):
        """Move the gain towards what the measured level asks for; returns the gain."""
        level = self.level()
        if level is None:
            return self.gain
        target = wanted_gain(level)
        fast = self.sound_seconds < FAST_FOR and not self.known
        step = (FAST_STEP if fast or abs(target - self.gain) > 6 else SLOW_STEP) * seconds
        self.gain += max(-step, min(step, target - self.gain))
        self.settled = True
        return self.gain


class LevelStore:
    """Remembered gain per live channel name (volume_levels.json)."""

    def __init__(self, path=LEVELS_FILE):
        self.path = path
        self.levels = {}
        self._dirty = False
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            self.levels = {k: float(v) for k, v in data.items() if isinstance(v, (int, float))}
        except (OSError, ValueError, AttributeError):
            pass

    def get(self, name):
        return self.levels.get(name)

    def set(self, name, gain):
        gain = round(gain, 1)
        if self.levels.get(name) != gain:
            self.levels[name] = gain
            self._dirty = True

    def save(self):
        if not self._dirty:
            return
        try:
            with open(self.path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self.levels, f, ensure_ascii=False, indent=0)
            os.replace(self.path + ".tmp", self.path)
            self._dirty = False
        except OSError:
            pass


METER = None              # the one Meter of the program (started by the first player)
IID_IAudioMeterInformation = "C02216F6-8C67-4B5B-9D00-D008E73E0064"


class Meter(threading.Thread):
    """Samples this program's sound level 10 times a second into `on_peak(peak)` (0.0–1.0),
    while `active` is set. Windows' meter interfaces are found again every 5 s, since VLC may
    open a new audio session for another stream."""

    def __init__(self, on_peak):
        super().__init__(name="VolumeMeter", daemon=True)
        self.on_peak = on_peak
        self.active = threading.Event()
        self.stopped = threading.Event()

    def run(self):
        import audio_session
        iid = audio_session.GUID(IID_IAudioMeterInformation)
        meters, found_at = [], 0.0
        value = c_float()
        try:
            while not self.stopped.is_set():
                if not self.active.wait(0.5):
                    continue
                if time.monotonic() - found_at > 5:
                    for meter in meters:
                        audio_session._release(meter)
                    meters, found_at = audio_session._sessions(iid), time.monotonic()
                peak = 0.0
                for meter in meters:
                    try:
                        audio_session._call(meter, 3, byref(value))     # GetPeakValue
                        peak = max(peak, value.value)
                    except OSError:
                        found_at = 0.0
                if meters:
                    self.on_peak(peak)
                time.sleep(0.1)
        finally:
            for meter in meters:
                audio_session._release(meter)

    def stop(self):
        self.stopped.set()
        self.active.set()
