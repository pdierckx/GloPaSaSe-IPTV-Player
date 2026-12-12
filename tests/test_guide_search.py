"""Guide search (guide_search.py) and reminders (reminders.py)."""
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

import guide_search
import reminders
from epg import Programme

NOW = datetime(2026, 12, 12, 20, 0, tzinfo=timezone.utc)
H = timedelta(hours=1)


def prog(title, start_h, hours=1):
    return Programme(NOW + start_h * H, NOW + (start_h + hours) * H, title, "")


class SearchTest(unittest.TestCase):
    def setUp(self):
        self.entries = {
            "0:bbc1": guide_search.titles([prog("Match of the Day", -2), prog("Match of the Day", 1),
                                           prog("The Gardeners' World", 3)]),
            "0:een": guide_search.titles([prog("Thuis", 0, 0.5), prog("Café Thuis", 2)]),
            "0:none": guide_search.titles([prog("Match of the Day 2", 5)]),
        }
        self.linked = {"0:bbc1": [{"name": "UK| BBC ONE FHD"}, {"name": "UK| BBC ONE"}],
                       "0:een": [{"name": "BE| EEN HD"}], "0:none": []}

    def test_words_accents_and_order(self):
        hits = guide_search.search(self.entries, self.linked, "cafe thuis", NOW)
        self.assertEqual([p.title for p, _ in hits], ["Café Thuis"])
        hits = guide_search.search(self.entries, self.linked, "THUIS", NOW)
        self.assertEqual([p.title for p, _ in hits], ["Thuis", "Café Thuis"])     # running first

    def test_ended_and_unlinked_are_left_out(self):
        hits = guide_search.search(self.entries, self.linked, "match day", NOW)
        self.assertEqual([(p.start, ch["name"]) for p, ch in hits], [(NOW + H, "UK| BBC ONE")])  # shortest

    def test_empty_query_and_limit(self):
        self.assertEqual(guide_search.search(self.entries, self.linked, "  ", NOW), [])
        self.assertEqual(len(guide_search.search(self.entries, self.linked, "t", NOW, limit=2)), 2)

    def test_same_broadcast_once(self):
        entries = {"0:a": guide_search.titles([prog("BBC News", 1)]),
                   "1:a": guide_search.titles([prog("BBC News", 1.1), prog("BBC News", 2)])}
        linked = {"0:a": [{"name": "UK| BBC NEWS HD"}], "1:a": [{"name": "UK| BBC NEWS HD"}]}
        hits = guide_search.search(entries, linked, "news", NOW)
        self.assertEqual([p.start for p, _ in hits], [NOW + H, NOW + 2 * H])     # 5 min apart: once

    def test_pick_prefers_favourites(self):
        chans = [{"name": "UK| BBC ONE FHD"}, {"name": "UK| BBC ONE"}]
        self.assertEqual(guide_search.pick(chans)["name"], "UK| BBC ONE")
        self.assertEqual(guide_search.pick(chans, {"UK| BBC ONE FHD"})["name"], "UK| BBC ONE FHD")


class FakeGuide:
    state = "ready"

    def __init__(self):
        self._programmes = {"0:een": [prog("Thuis", 1)]}

    def match(self, channel):
        return "0:een" if "EEN HD" in channel["name"] else None      # also the separator row


class GuideSearchTest(unittest.TestCase):
    def test_relinks_when_another_source_arrives(self):
        with tempfile.TemporaryDirectory() as folder:
            playlist = os.path.join(folder, "Live.m3u")
            with open(playlist, "w", encoding="utf-8") as f:
                f.write('#EXTM3U\n#EXTINF:-1 group-title="BE",BE| EEN HD\nhttp://h/1\n'
                        '#EXTINF:-1 group-title="BE",BE| VTM\nhttp://h/2\n'
                        '#EXTINF:-1 group-title="BE",##### BE| EEN HD #####\nhttp://h/3\n')
            guide = FakeGuide()
            search = guide_search.GuideSearch(guide, playlist)
            self.assertFalse(search.ready)
            search.prepare()
            self.assertTrue(search.ready)
            hits = search.search("thuis", now=NOW)
            self.assertEqual([(p.title, ch["name"]) for p, ch in hits], [("Thuis", "BE| EEN HD")])
            self.assertEqual(search.search("thuis", allowed=lambda ch: False, now=NOW), [])
            guide._programmes = {"0:een": [prog("Thuis", 1), prog("Familie", 2)]}   # next source
            self.assertFalse(search.ready)
            search.prepare()
            self.assertEqual(len(search.search("familie", now=NOW)), 1)


    def test_prepare_async_tells_everyone_waiting(self):
        import threading
        with tempfile.TemporaryDirectory() as folder:
            playlist = os.path.join(folder, "Live.m3u")
            with open(playlist, "w", encoding="utf-8") as f:
                f.write('#EXTM3U\n#EXTINF:-1,BE| EEN HD\nhttp://h/1\n')
            guide = FakeGuide()
            search = guide_search.GuideSearch(guide, playlist)
            gate, done = threading.Event(), []
            original = search.prepare

            def slow_prepare():
                gate.wait(2)
                original()
            search.prepare = slow_prepare
            search.prepare_async(lambda: done.append(1))
            guide._programmes = {"0:een": [prog("Familie", 2)]}    # a source arrives meanwhile
            search.prepare_async(lambda: done.append(2))           # joins the running one
            gate.set()
            for _ in range(100):
                if len(done) == 2:
                    break
                threading.Event().wait(0.02)
            self.assertEqual(sorted(done), [1, 2])
            self.assertTrue(search.ready)                           # linked again for the new source


class RemindersTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "reminders.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_find_remove(self):
        reminders.add("UK| BBC ONE", "News", NOW + H, NOW + 2 * H, self.path)
        reminders.add("UK| BBC ONE", "News", NOW + H, NOW + 2 * H, self.path)       # no duplicate
        items = reminders.load(self.path)
        self.assertEqual(len(items), 1)
        self.assertTrue(reminders.find(items, "UK| BBC ONE", (NOW + H).astimezone()))  # any time zone
        reminders.remove("UK| BBC ONE", NOW + H, self.path)
        self.assertEqual(reminders.load(self.path), [])

    def test_due_window(self):
        reminders.add("A", "Film", NOW + H, NOW + 2 * H, self.path)
        items = reminders.load(self.path)
        self.assertEqual(reminders.due(items, NOW + H - timedelta(minutes=6)), [])
        self.assertEqual(len(reminders.due(items, NOW + H - timedelta(minutes=5))), 1)
        self.assertEqual(len(reminders.due(items, NOW + H + timedelta(minutes=30))), 1)   # started, still on
        self.assertEqual(reminders.due(items, NOW + 2 * H), [])

    def test_watcher_fires_once_and_prunes(self):
        reminders.add("A", "Film", NOW + H, NOW + 2 * H, self.path)
        reminders.add("B", "Old", NOW - 2 * H, NOW - H, self.path)
        watcher = reminders.ReminderWatcher(self.path)
        given = []
        watcher.check(NOW + H)                         # no notify target: nothing is marked
        self.assertEqual(len(reminders.load(self.path)), 1)              # the ended one is dropped
        watcher.notify = given.append
        watcher.check(NOW + H)
        watcher.check(NOW + H + timedelta(minutes=1))
        self.assertEqual([r["title"] for r in given], ["Film"])
        watcher.check(NOW + 3 * H)
        self.assertEqual(reminders.load(self.path), [])

    def test_broken_file(self):
        with open(self.path, "w") as f:
            f.write('[{"channel": "A"}, 3, {"channel": "B", "title": "x", "start": "bad", "stop": "bad"}]')
        self.assertEqual(reminders.load(self.path), [])


if __name__ == "__main__":
    unittest.main()
