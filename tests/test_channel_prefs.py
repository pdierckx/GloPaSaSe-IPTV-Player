"""Channel management: hidden categories/channels and the favourites order (channel_prefs.py)."""
import os
import tempfile
import unittest

import channel_prefs as cp


class HiddenTest(unittest.TestCase):
    def test_hide_and_show_again(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "channel_prefs.json")
            prefs = cp.ChannelPrefs(path)
            prefs.set_category_hidden("Live", "BE| ALGEMEEN")
            prefs.set_channel_hidden("UK| BBC 1 HD")
            again = cp.ChannelPrefs(path)                    # saved
            vrt = {"name": "BE| VRT 1", "group": "BE| ALGEMEEN"}
            self.assertTrue(again.is_hidden("Live", vrt))
            self.assertFalse(again.is_hidden("Radio", vrt))    # same group name in Radio stays
            self.assertTrue(again.is_hidden("Live", {"name": "UK| BBC 1 HD", "group": "UK| GENERAL"}))
            self.assertFalse(again.is_hidden("Movies", {"name": "UK| BBC 1 HD", "group": "x"}))
            self.assertEqual(again.hidden_count, 2)
            again.set_category_hidden("Live", "BE| ALGEMEEN", False)
            again.set_channel_hidden("UK| BBC 1 HD", False)
            self.assertEqual(cp.ChannelPrefs(path).hidden_count, 0)

    def test_broken_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "channel_prefs.json")
            with open(path, "w") as f:
                f.write('{"hidden_categories": [1], "hidden_channels": "x"}')
            self.assertEqual(cp.ChannelPrefs(path).hidden_count, 0)


class OrderTest(unittest.TestCase):
    def test_move(self):
        order = ["A", "B", "C", "D"]
        self.assertEqual(cp.move(order, "C", -1), ["A", "C", "B", "D"])
        self.assertEqual(cp.move(order, "C", None), ["C", "A", "B", "D"])
        self.assertEqual(cp.move(order, "D", 1), order)
        self.assertEqual(cp.move(order, "X", 1), order)
        self.assertEqual(cp.clean_order(["A", "A", "", 3, "B"]), ["A", "B"])

    def test_move_among_visible(self):
        order = ["TV1", "Radio1", "TV2", "Radio2", "TV3"]
        tv = {"TV1", "TV2", "TV3"}
        self.assertEqual(cp.move_among(order, "TV2", -1, tv), ["TV2", "Radio1", "TV1", "Radio2", "TV3"])
        self.assertEqual(cp.move_among(order, "TV2", 1, tv), ["TV1", "Radio1", "TV3", "Radio2", "TV2"])
        self.assertEqual(cp.move_among(order, "TV1", -1, tv), order)


if __name__ == "__main__":
    unittest.main()
