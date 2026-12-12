"""Sleep timer: stop playing after a while, or at the end of the programme / movie.

Plain logic; the player (`PlaybackMixin._check_sleep_timer`, every second) asks `SleepTimer.tick`
what to do: nothing, warn ("one minute left": a card with +15 minutes / Stop now), fade (the last
`FADE` seconds the volume goes down) or stop. The timer is not saved: it ends with the program.
"""
from datetime import datetime, timedelta, timezone

CHOICES = (15, 30, 45, 60, 90, 120)       # minutes in the menu
END = "end"                                # the end of the programme (live) or movie/episode
WARN_BEFORE = timedelta(seconds=60)
FADE = timedelta(seconds=20)
EXTEND = timedelta(minutes=15)


def deadline(choice, now, programme_end=None, remaining_ms=None):
    """When to stop for a menu choice: minutes, or END with the running programme's end (live)
    or the time left of a movie/episode. None when END has nothing to go by."""
    if choice == END:
        if remaining_ms is not None and remaining_ms > 0:
            return now + timedelta(milliseconds=remaining_ms)
        if programme_end is not None and programme_end > now:
            return programme_end
        return None
    return now + timedelta(minutes=int(choice))


def minutes_left(at, now):
    """Whole minutes until `at`, rounded up (1 in the last minute)."""
    seconds = (at - now).total_seconds()
    return max(0, -int(-seconds // 60))


class SleepTimer:
    def __init__(self):
        self.at = None             # aware UTC datetime, None = off
        self.warned = False

    @property
    def on(self):
        return self.at is not None

    def set(self, at):
        self.at = at
        self.warned = False

    def cancel(self):
        self.set(None)

    def extend(self, now=None):
        now = now or datetime.now(timezone.utc)
        self.set(max(self.at or now, now) + EXTEND)

    def fade(self, now):
        """How much of the volume is left (1.0 … 0.0) in the last FADE seconds."""
        if self.at is None:
            return 1.0
        left = (self.at - now).total_seconds()
        return max(0.0, min(1.0, left / FADE.total_seconds()))

    def tick(self, now):
        """'stop', 'warn' (once), 'fade' or None."""
        if self.at is None:
            return None
        if now >= self.at:
            self.cancel()
            return "stop"
        if not self.warned and now >= self.at - WARN_BEFORE:
            self.warned = True
            return "warn"
        if now >= self.at - FADE:
            return "fade"
        return None
