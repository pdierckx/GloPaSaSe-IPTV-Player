"""Parental lock: a PIN for chosen categories (Settings → Parental lock).

parental_lock.json holds a salted PBKDF2 hash of the PIN (never the PIN itself) and the
locked categories per kind: {"Live": [group-title, ...], "Movies": [...], "Series": [...]}.

While the lock is on, the player hides the items of locked categories in All, Favorites,
My list, Downloaded, the search results, Continue watching and the remote page, and asks
the PIN when a locked category is opened or one of its items would play or show its page
(the central check is in _play_channel, so resume, zapping and the remote are covered too).
One correct PIN unlocks everything until the program goes back to the start screen
(`relock`) or closes. The lock only applies with a PIN set and at least one category chosen.
"""
import hashlib
import hmac
import json
import os
import secrets

LOCK_FILE = "parental_lock.json"
KINDS = ("Live", "Movies", "Series")
ITERATIONS = 200_000
PIN_LENGTH = (4, 8)


def kind_of(item):
    """Live / Movies / Series of a channel dict, from its stream URL."""
    if item.get("episodes"):               # a series from series_catalog
        return "Series"
    url = item.get("url") or ""
    if "/movie/" in url:
        return "Movies"
    if "/series/" in url:
        return "Series"
    return "Live"


def lock_kind(kind):
    """Radio stations are Live entries: their categories are locked under Live."""
    return "Live" if kind == "Radio" else kind


def valid_pin(pin):
    return isinstance(pin, str) and pin.isdigit() and PIN_LENGTH[0] <= len(pin) <= PIN_LENGTH[1]


def _hash(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), ITERATIONS).hex()


class ParentalLock:
    def __init__(self, path=LOCK_FILE):
        self.path = path
        self.unlocked = False                # for this session, after a correct PIN
        self.failures = 0
        self.data = self._load()

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        locked = data.get("locked") if isinstance(data.get("locked"), dict) else {}
        data["locked"] = {kind: [g for g in locked.get(kind, []) if isinstance(g, str)] for kind in KINDS}
        return data

    def reload(self):
        self.data = self._load()

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=1, ensure_ascii=False)
        os.replace(tmp, self.path)

    # ---------- PIN ----------
    @property
    def has_pin(self):
        return bool(self.data.get("pin_hash") and self.data.get("salt"))

    def set_pin(self, pin):
        if not valid_pin(pin):
            raise ValueError("PIN must be 4 to 8 digits")
        salt = secrets.token_hex(16)
        self.data.update(salt=salt, pin_hash=_hash(pin, salt))
        self.save()

    def check_pin(self, pin):
        if not self.has_pin or not isinstance(pin, str) or not pin.isdigit():
            return False
        ok = hmac.compare_digest(_hash(pin, self.data["salt"]), self.data["pin_hash"])
        self.failures = 0 if ok else self.failures + 1
        return ok

    def remove(self):
        """PIN and categories gone: the lock is off."""
        self.data = {"locked": {kind: [] for kind in KINDS}}
        self.unlocked = False
        self.save()

    # ---------- categories ----------
    def locked_groups(self, kind):
        return set(self.data["locked"].get(lock_kind(kind), []))

    def set_locked_groups(self, kind, groups):
        self.data["locked"][kind] = sorted(set(groups))
        self.save()

    @property
    def enabled(self):
        return self.has_pin and any(self.data["locked"].values())

    @property
    def active(self):
        """Hiding and asking: a PIN, locked categories, and not unlocked in this session."""
        return self.enabled and not self.unlocked

    def group_locked(self, kind, group):
        return self.active and group in self.data["locked"].get(lock_kind(kind), ())

    def is_locked(self, item, kind=None):
        """Is this channel / movie / episode / series (dict with group, url) locked now?"""
        if not self.active or item.get("recording"):
            return False
        group = item.get("group")
        if group is None and item.get("episodes"):           # a series from series_catalog
            group = item["episodes"][0].get("group")
        if group is None and item.get("live_channel"):       # catch-up of a live channel
            return self.is_locked(item["live_channel"], "Live")
        return group is not None and group in self.data["locked"].get(lock_kind(kind or kind_of(item)), ())

    def allows_entry(self, entry):
        """For search results (global_search entries: kind, group)."""
        return not self.is_locked({"group": entry.get("group")}, entry.get("kind"))

    def unlock(self, pin):
        if self.check_pin(pin):
            self.unlocked = True
            return True
        return False

    def relock(self):
        self.unlocked = False


LOCK = ParentalLock()
