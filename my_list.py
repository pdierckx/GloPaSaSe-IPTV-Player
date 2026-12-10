"""My list: movies and series saved to watch later (my_list.json in the data folder).

Movies are kept by their stream id ("movie/123", see watch_history.watch_key), which stays
the same when the playlists are rebuilt and holds no login; series by their title (the part
before "Sxx Eyy", series_catalog.group_series). Live channels use favorites.json instead.
"""
import json
import os
import time

from watch_history import item_key

LIST_FILE = "my_list.json"


def list_key(item):
    """'series:<title>' for a series dict, 'movie/123' for a movie channel (or 'movie:<name>')."""
    if item.get("is_series"):
        return "series:" + item["name"]
    return item_key(item) or "movie:" + item.get("name", "")


class MyList:
    def __init__(self, path=LIST_FILE):
        self.path = path
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.items = data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            self.items = {}                  # key -> {name, added}

    def __contains__(self, item):
        return list_key(item) in self.items

    def __len__(self):
        return len(self.items)

    def has_series(self, title):
        return "series:" + title in self.items

    def toggle(self, item):
        """Add or remove; returns True when the item is now on the list."""
        key = list_key(item)
        if key in self.items:
            del self.items[key]
            added = False
        else:
            self.items[key] = {"name": item.get("name", ""), "added": time.time()}
            added = True
        self.save()
        return added

    def order(self, item):
        """Sort key: most recently added first."""
        return -self.items.get(list_key(item), {}).get("added", 0)

    def save(self):
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.items, f, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass
