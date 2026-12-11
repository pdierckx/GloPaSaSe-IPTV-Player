"""Remote control page: the commands it accepts and the key that guards it (remote_control.py)."""
import json
import unittest
import urllib.error
import urllib.request

import remote_control
from remote_control import parse_command


class ParseCommandTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_command(b'{"a": "toggle"}'), ("toggle", None))
        self.assertEqual(parse_command(b'{"a": "seek", "v": -10}'), ("seek", -10))
        self.assertEqual(parse_command(b'{"a": "seek_to", "v": 0.5}'), ("seek_to", 0.5))
        self.assertEqual(parse_command(b'{"a": "seek_to", "v": 1}'), ("seek_to", 1.0))
        self.assertEqual(parse_command(b'{"a": "volume", "v": 35}'), ("volume", 35))
        self.assertEqual(parse_command(b'{"a": "zap", "v": 1}'), ("zap", 1))
        self.assertEqual(parse_command('{"a": "channel", "v": "BE| VRT 1 HD"}'.encode()),
                         ("channel", "BE| VRT 1 HD"))
        self.assertEqual(parse_command(b'{"a": "open", "v": "Ab3_-xyz9QrS"}'), ("open", "Ab3_-xyz9QrS"))
        self.assertEqual(parse_command(b'{"a": "resume", "v": "series/1820480"}'), ("resume", "series/1820480"))

    def test_refused(self):
        for body in (b"", b"nonsense", b"[]", b'{"a": "quit"}', b'{"a": "seek"}',
                     b'{"a": "seek", "v": "10"}', b'{"a": "seek", "v": true}', b'{"a": "seek", "v": 99999}',
                     b'{"a": "seek_to", "v": 1.5}', b'{"a": "volume", "v": 101}', b'{"a": "volume", "v": -1}',
                     b'{"a": "zap", "v": 5}', b'{"a": "channel", "v": ""}', b'{"a": "channel", "v": 3}',
                     b'{"a": "open", "v": "short"}', b'{"a": "open", "v": "http://host/movie/u/p/1.mkv"}',
                     b'{"a": "resume", "v": "live/12"}', b'{"a": "resume", "v": "movie/1/../2"}'):
            self.assertIsNone(parse_command(body), body)


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.server = remote_control.start_server("testkey12345")
        self.assertIsNotNone(self.server)
        self.base = f"http://127.0.0.1:{self.server.port}"

    def tearDown(self):
        self.server.stop()

    def status(self, path, body=None):
        try:
            with urllib.request.urlopen(self.base + path, data=body, timeout=5) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, b""

    def test_key_required(self):
        self.assertEqual(self.status("/")[0], 404)
        self.assertEqual(self.status("/wrongkey")[0], 404)
        self.assertEqual(self.status("/wrongkey/state")[0], 404)
        self.assertEqual(self.status("/wrongkey/cmd", b'{"a": "toggle"}')[0], 404)
        self.assertTrue(self.server.commands.empty())

    def test_page_state_and_commands(self):
        status, page = self.status("/testkey12345")
        self.assertEqual(status, 200)
        self.assertIn(b"<!DOCTYPE html>", page)
        self.server.state = {"kind": "live", "title": "X"}
        self.assertEqual(json.loads(self.status("/testkey12345/state")[1]), {"kind": "live", "title": "X"})
        self.assertEqual(self.status("/testkey12345/cmd", b'{"a": "seek", "v": 10}')[0], 200)
        self.assertEqual(self.status("/testkey12345/cmd", b'{"a": "format_disk"}')[0], 400)
        self.assertEqual(self.server.commands.get_nowait(), ("seek", 10))
        self.assertTrue(self.server.commands.empty())


class FakeIndex:
    state = "ready"

    def search(self, query, per_kind=40, allowed=None):
        url = "http://host:80/movie/user/secret/7.mkv"
        found = {"Live": [],
                 "Movies": [{"kind": "Movies", "name": "EN - Dune (2021)", "group": "EN| SCI-FI", "key": url}],
                 "Series": [{"kind": "Series", "name": "EN - Dune: Prophecy", "group": "x", "key": "EN - Dune: Prophecy",
                             "episodes": 6}]}
        result = {}
        for kind, entries in found.items():
            kept = [e for e in entries if allowed is None or allowed(e)]
            result[kind] = (kept, len(kept))
        return result

    def load_async(self):
        pass


class SearchTest(ServerTest):
    def test_search_hides_the_stream_url(self):
        self.server.index = FakeIndex()
        status, body = self.status("/testkey12345/search?q=dune")
        self.assertEqual(status, 200)
        self.assertNotIn(b"secret", body)
        self.assertNotIn(b"http", body)
        results = json.loads(body)["results"]
        self.assertEqual([(r["kind"], r["name"]) for r in results],
                         [("Movies", "EN - Dune (2021)"), ("Series", "EN - Dune: Prophecy")])
        self.assertIn("6", results[1]["sub"])
        token = results[0]["t"]
        self.assertEqual(self.server.tokens[token]["key"], "http://host:80/movie/user/secret/7.mkv")
        body = json.dumps({"a": "open", "v": token}).encode()
        self.assertEqual(self.status("/testkey12345/cmd", body)[0], 200)
        self.assertEqual(self.server.commands.get_nowait(), ("open", token))
        self.assertEqual(json.loads(self.status("/testkey12345/search?q=")[1])["results"], [])
        self.assertEqual(self.status("/wrongkey/search?q=dune")[0], 404)
        self.server.allowed = lambda entry: entry["kind"] != "Series"      # a locked category (parental lock)
        results = json.loads(self.status("/testkey12345/search?q=dune")[1])["results"]
        self.assertEqual([r["kind"] for r in results], ["Movies"])

if __name__ == "__main__":
    unittest.main()
