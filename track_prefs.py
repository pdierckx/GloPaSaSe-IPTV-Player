"""Preferred audio and subtitle language (Settings → Audio and subtitles).

Kept in app_settings.json: `audio_language` and `subtitle_language` (ISO 639-2 codes, default
English; "" = as the stream sends it / subtitles off) and `subtitles_only_other` (show subtitles
only when the audio is in another language). The languages go to VLC as media options
(:audio-language / :sub-language), which pick the track by its language tag whenever the
stream has one (most MKV movies and episodes; live channels rarely). A track without a
language tag is left as the stream sends it. The other two rules (subtitles off, or only for
another audio language) are applied once the tracks are known (`subtitle_rule`).
"""
import re

# (English name for the list, VLC language codes: ISO 639-2/B and /T where they differ)
LANGUAGES = [
    ("English", "eng"), ("Dutch", "dut,nld"), ("German", "ger,deu"), ("French", "fre,fra"),
    ("Spanish", "spa"), ("Italian", "ita"), ("Portuguese", "por"), ("Polish", "pol"),
    ("Turkish", "tur"), ("Arabic", "ara"), ("Greek", "gre,ell"), ("Swedish", "swe"),
    ("Danish", "dan"), ("Norwegian", "nor"), ("Finnish", "fin"), ("Hindi", "hin"),
    ("Japanese", "jpn"), ("Chinese", "chi,zho"),
]
DEFAULTS = {"audio_language": "eng", "subtitle_language": "eng", "subtitles_only_other": False}


def preferences(settings):
    """The three preferences from app_settings.json (a dict), with the defaults filled in."""
    return {key: settings.get(key, default) for key, default in DEFAULTS.items()}


def media_options(prefs):
    """VLC media options for the preferred languages."""
    options = []
    if prefs.get("audio_language"):
        options.append(f":audio-language={prefs['audio_language']}")
    if prefs.get("subtitle_language"):
        options.append(f":sub-language={prefs['subtitle_language']}")
    return options


_BRACKET = re.compile(r"\[([^\]]+)\]")


def track_language(name):
    """The language VLC shows in a track name ('Track 2 - [Dutch]' → 'dutch'), or ''."""
    if isinstance(name, bytes):
        name = name.decode("utf-8", "ignore")
    match = _BRACKET.search(name or "")
    return match.group(1).strip().casefold() if match else ""


def subtitle_rule(prefs, audio_name, subtitle_id, subtitle_name):
    """What to do with the subtitles once the tracks are known: -1 = switch them off, or None
    = leave them. Off when no subtitle language is wanted, and with "only for another
    language" when the chosen subtitles are in the language of the audio."""
    if subtitle_id is None or subtitle_id < 0:
        return None
    if not prefs.get("subtitle_language"):
        return -1
    if prefs.get("subtitles_only_other"):
        audio, subtitles = track_language(audio_name), track_language(subtitle_name)
        if audio and audio == subtitles:
            return -1
    return None
