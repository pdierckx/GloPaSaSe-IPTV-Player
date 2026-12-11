"""Channel management: hidden categories and channels, and the order of the favourites.

channel_prefs.json (git-ignored, in backups):
    {"hidden_categories": {"Live": [group, ...], "Radio": [...], "Movies": [...], "Series": [...]},
     "hidden_channels": [live/radio channel name, ...]}
Categories are hidden per content type, since Live and Radio share group names ("BE| ALGEMEEN").
Hidden items leave the category list, All and zapping; Favorites still shows a hidden favourite
(you chose it), and the search still finds everything. Settings → Channel management lists
what is hidden, to show it again.

The favourites themselves stay in favorites.json ({"favorites": [names]}); its list order is
the Favorites order and their numbers (typing 3 switches to the third favourite). The helpers
here keep that list without duplicates.
"""
import json
import os

PREFS_FILE = "channel_prefs.json"
KINDS = ("Live", "Radio", "Movies", "Series")


class ChannelPrefs:
    def __init__(self, path=PREFS_FILE):
        self.path = path
        self.reload()

    def reload(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        cats = data.get("hidden_categories") if isinstance(data.get("hidden_categories"), dict) else {}
        self.hidden_categories = {kind: set(g for g in cats.get(kind, []) if isinstance(g, str)) for kind in KINDS}
        channels = data.get("hidden_channels") if isinstance(data.get("hidden_channels"), list) else []
        self.hidden_channels = set(c for c in channels if isinstance(c, str))

    def save(self):
        data = {"hidden_categories": {kind: sorted(groups) for kind, groups in self.hidden_categories.items()
                                      if groups},
                "hidden_channels": sorted(self.hidden_channels)}
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        os.replace(tmp, self.path)

    def category_hidden(self, kind, group):
        return group in self.hidden_categories.get(kind, ())

    def set_category_hidden(self, kind, group, hidden=True):
        (self.hidden_categories[kind].add if hidden else self.hidden_categories[kind].discard)(group)
        self.save()

    def channel_hidden(self, name):
        return name in self.hidden_channels

    def set_channel_hidden(self, name, hidden=True):
        (self.hidden_channels.add if hidden else self.hidden_channels.discard)(name)
        self.save()

    def is_hidden(self, kind, channel):
        """Hidden from All / its category / zapping: its category or the channel itself."""
        return (self.category_hidden(kind, channel.get("group"))
                or (kind in ("Live", "Radio") and channel.get("name") in self.hidden_channels))

    @property
    def hidden_count(self):
        return sum(len(g) for g in self.hidden_categories.values()) + len(self.hidden_channels)


# ---------- favourites order (favorites.json) ----------
def clean_order(names):
    """The favourites list without duplicates or non-names, order kept."""
    return list(dict.fromkeys(n for n in names if isinstance(n, str) and n))


def move(order, name, step):
    """The favourites list with name moved by step (-1 up, +1 down, None: to the top)."""
    order = list(order)
    if name not in order:
        return order
    i = order.index(name)
    order.pop(i)
    j = 0 if step is None else min(max(i + step, 0), len(order))
    order.insert(j, name)
    return order


def move_among(order, name, step, visible):
    """Move name by one place among the visible favourites (e.g. only the Live ones, not the
    radio stations in the same list): it swaps with its visible neighbour."""
    visible = [n for n in order if n in visible]
    if name not in visible:
        return list(order)
    if step is None:
        return move(order, name, None)
    i = visible.index(name)
    j = i + step
    if not 0 <= j < len(visible):
        return list(order)
    other = visible[j]
    order = list(order)
    a, b = order.index(name), order.index(other)
    order[a], order[b] = order[b], order[a]
    return order


PREFS = ChannelPrefs()
