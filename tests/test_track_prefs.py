"""track_prefs.py: preferred audio/subtitle language options and the subtitle rule."""
import unittest

from track_prefs import DEFAULTS, instance_args, media_options, preferences, subtitle_rule, subtitle_size, track_language


class TrackPrefsTest(unittest.TestCase):
    def test_defaults_are_english(self):
        prefs = preferences({})
        self.assertEqual(prefs, DEFAULTS)
        self.assertEqual(media_options(prefs), [":audio-language=eng", ":sub-language=eng"])

    def test_options(self):
        self.assertEqual(media_options({"audio_language": "dut,nld", "subtitle_language": ""}),
                         [":audio-language=dut,nld"])
        self.assertEqual(media_options({"audio_language": "", "subtitle_language": ""}), [])

    def test_track_language(self):
        self.assertEqual(track_language(b"Track 2 - [Dutch]"), "dutch")
        self.assertEqual(track_language("SDH - [English]"), "english")
        self.assertEqual(track_language(b"Track 1"), "")

    def test_subtitle_rule(self):
        english = {"audio_language": "eng", "subtitle_language": "eng", "subtitles_only_other": False}
        only_other = dict(english, subtitles_only_other=True)
        off = dict(english, subtitle_language="")
        self.assertIsNone(subtitle_rule(english, b"Track 1 - [English]", 3, b"Track 1 - [English]"))
        self.assertEqual(subtitle_rule(only_other, b"Track 1 - [English]", 3, b"Track 1 - [English]"), -1)
        self.assertIsNone(subtitle_rule(only_other, b"Track 1 - [French]", 3, b"Track 1 - [English]"))
        self.assertIsNone(subtitle_rule(only_other, b"Track 1", 3, b"Track 1 - [English]"))   # unknown audio
        self.assertEqual(subtitle_rule(off, b"Track 1 - [English]", 3, b"Track 1 - [English]"), -1)
        self.assertIsNone(subtitle_rule(off, b"Track 1 - [English]", -1, b"Disable"))           # already off


class SubtitleSizeTest(unittest.TestCase):
    def test_size(self):
        self.assertEqual(subtitle_size({}), 100)
        self.assertEqual(subtitle_size({"subtitle_size": 140}), 140)
        self.assertEqual(subtitle_size({"subtitle_size": 55}), 55)
        self.assertEqual(subtitle_size({"subtitle_size": 999}), 100)        # not one of the choices
        self.assertEqual(subtitle_size({"subtitle_size": "big"}), 100)

    def test_instance_args(self):
        self.assertEqual(instance_args({}), [])
        self.assertEqual(instance_args({"subtitle_size": 100}), [])
        self.assertEqual(instance_args({"subtitle_size": 180}), ["--sub-text-scale=180"])


if __name__ == "__main__":
    unittest.main()
