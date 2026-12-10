"""Watched marks (watch_history.py) and My list (my_list.py)."""
import os
import tempfile
import unittest

from my_list import MyList, list_key
from watch_history import WatchHistory, watch_key


def movie(n, name=None):
    return {"name": name or f"EN - Movie {n}", "url": f"http://host:80/movie/user/pass/{n}.mkv"}


def episode(n):
    return {"name": f"EN - Show S01 E{n:02d}", "url": f"http://host:80/series/user/pass/{n}.mkv"}


class TempDirTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = lambda name: os.path.join(self.tmp.name, name)

    def tearDown(self):
        self.tmp.cleanup()


class WatchStateTest(TempDirTest):
    def test_keys_hold_no_login(self):
        self.assertEqual(watch_key(movie(7)["url"]), "movie/7")
        self.assertIsNone(watch_key("http://host:80/live/user/pass/7.ts"))

    def test_states(self):
        history = WatchHistory(self.path("h.json"))
        a, b, c, d = movie(1), movie(2), movie(3), movie(4)
        history.update(a["url"], a["name"], 30 * 60_000, 100 * 60_000)      # 30 of 100 min
        history.update(b["url"], b["name"], 99 * 60_000, 100 * 60_000)      # end credits: watched
        history.update(c["url"], c["name"], 20_000, 100 * 60_000)           # 20 s: not remembered
        self.assertEqual(history.state(a), ("started", 0.3))
        self.assertEqual(history.state(b), ("watched", 1.0))
        self.assertEqual(history.state(c), (None, 0.0))
        self.assertEqual(history.state(d), (None, 0.0))

    def test_mark_and_unmark(self):
        history = WatchHistory(self.path("h.json"))
        a = movie(1)
        history.update(a["url"], a["name"], 30 * 60_000, 100 * 60_000)
        history.mark_finished(a["url"], a["name"])
        self.assertEqual(history.state(a)[0], "watched")
        self.assertEqual(history.resume_position(a["url"]), 0)
        history.mark_unwatched(a["url"])
        self.assertEqual(history.state(a), (None, 0.0))
        history.save()
        self.assertEqual(WatchHistory(self.path("h.json")).entries, {})

    def test_series_state(self):
        history = WatchHistory(self.path("h.json"))
        episodes = [episode(n) for n in range(1, 6)]
        self.assertEqual(history.series_state(episodes), (0, 0, 5))
        for ep in episodes[:2]:
            history.mark_finished(ep["url"], ep["name"])
        history.update(episodes[2]["url"], episodes[2]["name"], 5 * 60_000, 40 * 60_000)
        self.assertEqual(history.series_state(episodes), (2, 1, 5))

    def test_saved_marks_survive_a_restart(self):
        history = WatchHistory(self.path("h.json"))
        history.mark_finished(movie(9)["url"], "x")
        history.save()
        self.assertEqual(WatchHistory(self.path("h.json")).state(movie(9))[0], "watched")


class MyListTest(TempDirTest):
    def test_keys(self):
        self.assertEqual(list_key(movie(5)), "movie/5")
        self.assertEqual(list_key({"name": "EN - Show", "is_series": True, "episodes": []}), "series:EN - Show")
        self.assertEqual(list_key({"name": "Local file", "url": "C:/x.mkv"}), "movie:Local file")

    def test_toggle_order_and_persistence(self):
        path = self.path("my_list.json")
        saved = MyList(path)
        first, second = movie(1), movie(2)
        series = {"name": "EN - Show", "is_series": True}
        self.assertTrue(saved.toggle(first))
        self.assertTrue(saved.toggle(series))
        self.assertTrue(saved.toggle(second))
        self.assertIn(first, saved)
        self.assertTrue(saved.has_series("EN - Show"))
        self.assertFalse(saved.toggle(first))
        self.assertNotIn(first, saved)

        reloaded = MyList(path)
        self.assertEqual(len(reloaded), 2)
        # same movie in a rebuilt playlist: a new dict, other login in the URL, same stream id
        rebuilt = {"name": "EN - Movie 2", "url": "http://other:8080/movie/u2/p2/2.mkv"}
        self.assertIn(rebuilt, reloaded)
        reloaded.items["movie/2"]["added"] += 10          # added last
        self.assertEqual(sorted([series, rebuilt], key=reloaded.order)[0], rebuilt)

    def test_broken_file_starts_empty(self):
        path = self.path("my_list.json")
        with open(path, "w") as f:
            f.write("[not a dict]")
        self.assertEqual(len(MyList(path)), 0)


if __name__ == "__main__":
    unittest.main()
