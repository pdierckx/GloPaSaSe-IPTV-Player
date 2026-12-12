"""Radio in the background: favourite stations for the tray and its menu items."""
import json
import os
import tempfile
import unittest

import background
import background_radio
import player_util

PLAYLIST = """#EXTM3U
#EXTINF:-1 tvg-id="" tvg-logo="" group-title="BE| RADIO",BE| Radio 1
http://host/live/u/p/101.ts
#EXTINF:-1 tvg-id="" tvg-logo="" group-title="BE| GENERAL",BE| VRT 1 HD
http://host/live/u/p/102.ts
#EXTINF:-1 tvg-id="" tvg-logo="" group-title="NL| MUSIC",NL| Qmusic, live
http://host/live/u/p/103.ts
"""


class FavouritesTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.playlist = os.path.join(self.dir.name, "Live.m3u")
        self.favorites = os.path.join(self.dir.name, "favorites.json")
        with open(self.playlist, "w", encoding="utf-8") as f:
            f.write(PLAYLIST)

    def tearDown(self):
        self.dir.cleanup()

    def favourites(self, names):
        with open(self.favorites, "w", encoding="utf-8") as f:
            json.dump(names, f)
        return background_radio.radio_favourites(self.favorites, self.playlist, flagged=set())

    def test_only_radio_in_favourites_order(self):
        self.assertEqual(self.favourites(["NL| Qmusic, live", "BE| VRT 1 HD", "BE| Radio 1", "Gone"]),
                         [("NL| Qmusic, live", "http://host/live/u/p/103.ts"),
                          ("BE| Radio 1", "http://host/live/u/p/101.ts")])

    def test_missing_files(self):
        self.assertEqual(self.favourites([]), [])
        self.assertEqual(background_radio.radio_favourites(os.path.join(self.dir.name, "none.json"),
                                                           self.playlist), [])

    def test_last_station_is_a_name(self):
        old = player_util.APP_SETTINGS_FILE
        player_util.APP_SETTINGS_FILE = os.path.join(self.dir.name, "app_settings.json")
        try:
            self.assertIsNone(background_radio.last_station())
            player_util.save_app_setting(background_radio.LAST_KEY, "BE| Radio 1")
            self.assertEqual(background_radio.last_station(), "BE| Radio 1")
        finally:
            player_util.APP_SETTINGS_FILE = old


class FakeRadio:
    def __init__(self, station=None):
        self.station = station

    @property
    def playing(self):
        return self.station is not None


class TrayMenuTest(unittest.TestCase):
    def items(self, radio, hidden=True, favourites=()):
        import pystray
        controller = background.BackgroundController(scheduler=None)
        controller.radio, controller.hidden = radio, hidden
        controller.radio_favourites = list(favourites)
        return controller, [item for item in controller._radio_items(pystray)
                            if item is not pystray.Menu.SEPARATOR]

    def test_nothing_while_the_window_is_open(self):
        self.assertEqual(self.items(FakeRadio(("A", "u")), hidden=False)[1], [])

    def test_stop_while_playing(self):
        controller, items = self.items(FakeRadio(("BE| Radio 1", "u")), favourites=[("BE| Radio 1", "u")])
        self.assertIn("BE| Radio 1", items[0].text)
        items[0](None)
        self.assertEqual(controller.commands.get_nowait(), "radio_stop")
        station = items[1].submenu.items[0]
        self.assertTrue(station.checked)
        station(None)
        self.assertEqual(controller.commands.get_nowait(), ("radio", "BE| Radio 1", "u"))

    def test_play_last_station(self):
        old = background_radio.last_station
        background_radio.last_station = lambda: "NL| Radio 538"
        try:
            controller, items = self.items(FakeRadio())
        finally:
            background_radio.last_station = old
        self.assertEqual(len(items), 1)
        items[0](None)
        self.assertEqual(controller.commands.get_nowait(), ("radio", "NL| Radio 538", None))


if __name__ == "__main__":
    unittest.main()
