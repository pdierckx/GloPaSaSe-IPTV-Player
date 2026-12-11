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

    def test_refused(self):
        for body in (b"", b"nonsense", b"[]", b'{"a": "quit"}', b'{"a": "seek"}',
                     b'{"a": "seek", "v": "10"}', b'{"a": "seek", "v": true}', b'{"a": "seek", "v": 99999}',
                     b'{"a": "seek_to", "v": 1.5}', b'{"a": "volume", "v": 101}', b'{"a": "volume", "v": -1}',
                     b'{"a": "zap", "v": 5}', b'{"a": "channel", "v": ""}', b'{"a": "channel", "v": 3}'):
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


if __name__ == "__main__":
    unittest.main()
