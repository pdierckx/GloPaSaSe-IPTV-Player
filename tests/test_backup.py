"""Backup and restore: what goes in (no stream URLs), what a restore writes, and refused files."""
import json
import os
import tempfile
import unittest
from datetime import datetime

import backup

URL = "http://host:80/user/secret/123.ts"


def write(folder, name, content):
    with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
        json.dump(content, f)


def read(folder, name):
    with open(os.path.join(folder, name), encoding="utf-8") as f:
        return json.load(f)


class BackupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old, self.new = os.path.join(self.tmp.name, "old"), os.path.join(self.tmp.name, "new")
        os.makedirs(self.old), os.makedirs(self.new)
        write(self.old, "favorites.json", {"favorites": ["BE| VRT 1 HD", "UK| BBC 1 HD"]})
        write(self.old, "watch_history.json", {"movie/1": {"name": "Dune", "position": 60000}})
        write(self.old, "schedules.json", [{"channel": "UK| BBC 1 HD", "start_datetime": "2026-12-12 20:00",
                                            "duration": 60, "repeat": False, "url": URL}])
        write(self.old, "series_recordings.json", [{"channel": "UK| BBC 1 HD", "title": "News", "url": URL}])
        write(self.old, "app_settings.json", {"language": "nl", "theme": "Cinema"})
        write(self.old, "filter_settings.json", {"countries": ["BE", "NL"], "active_countries": ["BE", "NL"]})
        write(self.old, "downloads.json", {"jobs": []})                 # not part of a backup
        self.file = os.path.join(self.tmp.name, backup.default_name(datetime(2026, 12, 11)))

    def tearDown(self):
        self.tmp.cleanup()

    def test_backup_has_no_stream_urls(self):
        made = backup.create_backup(self.file, self.old)
        with open(self.file, encoding="utf-8") as f:
            text = f.read()
        self.assertNotIn("secret", text)
        self.assertNotIn("downloads.json", made["data"])
        self.assertEqual(made["data"]["filter_settings.json"], {"countries": ["BE", "NL"]})
        self.assertEqual(dict(backup.summary(backup.read_backup(self.file))),
                         {"Live favourites": 2, "Watch history": 1, "Scheduled recordings": 1,
                          "Series recordings": 1, "Settings": 2, "Countries": 2})

    def test_restore_on_another_pc(self):
        backup.create_backup(self.file, self.old)
        write(self.new, "favorites.json", {"favorites": ["NL| NPO 1"]})
        write(self.new, "filter_settings.json", {"countries": ["US"], "active_countries": ["US"],
                                                 "active_since": "x"})
        safety = backup.restore(backup.read_backup(self.file), self.new)
        self.assertEqual(read(self.new, "favorites.json"), {"favorites": ["BE| VRT 1 HD", "UK| BBC 1 HD"]})
        self.assertEqual(read(self.new, "app_settings.json")["theme"], "Cinema")
        self.assertNotIn("url", read(self.new, "schedules.json")[0])
        # the chosen countries come back; what this PC's playlists were built for stays (so they rebuild)
        self.assertEqual(read(self.new, "filter_settings.json"),
                         {"countries": ["BE", "NL"], "active_countries": ["US"], "active_since": "x"})
        # what was there before is kept
        self.assertEqual(backup.read_backup(safety)["data"]["favorites.json"], {"favorites": ["NL| NPO 1"]})
        self.assertFalse([n for n in os.listdir(self.new) if n.endswith(".tmp")])

    def test_refused_files(self):
        bad = os.path.join(self.tmp.name, "bad.json")
        for content in ("not json", json.dumps([1, 2]), json.dumps({"app": "Other", "data": {}}),
                        json.dumps({"app": "GloPaSaSe", "format": 99, "data": {"favorites.json": {}}}),
                        json.dumps({"app": "GloPaSaSe", "format": 1, "data": {"evil.py": "x",
                                                                              "schedules.json": "wrong type"}})):
            with open(bad, "w", encoding="utf-8") as f:
                f.write(content)
            with self.assertRaises(ValueError, msg=content):
                backup.read_backup(bad)
        with self.assertRaises(ValueError):
            backup.read_backup(os.path.join(self.tmp.name, "missing.json"))


if __name__ == "__main__":
    unittest.main()
