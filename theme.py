"""Colour themes for the start screen and the player.

`C` holds the colours of the active theme; widgets read them when they are created, so
modules use `C.panel` etc. at that moment instead of keeping copies in module constants.
`load()` applies the theme saved as "theme" in app_settings.json: it fills `C`, sets
customtkinter's appearance mode and recolours customtkinter's own "blue" theme (the colours
of widgets that get no explicit colour). A theme change only affects windows created after
it, so the player rebuilds itself when the theme is changed in Settings.

Colours that mean something (record red, pause orange, play green, the EPG "now" line) are
the same in every theme.
"""
import json
from types import SimpleNamespace

SETTINGS_FILE = "app_settings.json"
DEFAULT = "Dark"

# Shared by the dark themes: status colours readable on a dark background
_DARK_STATUS = dict(ok="#7fbf7f", warn="#ffaa33", error="#ff5555")

THEMES = {
    "Dark": dict(
        mode="dark",
        window="#0f0f0f",          # start-screen background
        surface="#1e1e1e",         # poster grid, calendar, EPG timeline
        panel="#2b2b2b",           # lists, menus, tooltips, start-screen tiles
        panel_alt="#232323",       # country checkbox area
        button="#3a3a3a", button_hover="#4a4a4a",          # secondary buttons
        inactive="#2a2a2a", inactive_hover="#3a3a3a",      # unselected Live/Movies/Series
        neutral="#5a5a5a", neutral_hover="#707070",        # Stop
        border="#4a4a4a",
        text="#ffffff", text_soft="#dddddd", text_muted="#a0a0a0",
        text_faint="#666666", text_disabled="#5a5a5a",
        accent="#1f6aa5", accent_hover="#2b7fc0", accent_text="#ffffff",
        highlight="#00d4ff", highlight_hover="#66e5ff",   # titles, today in the calendar
        logo="lightblue", clock="lightyellow", sidebar_border="lightyellow",
        tile_accents=("#ff2d55", "#00b4ff", "#39ff14", "#ffc107", "#ff7a1a", "#b388ff", "#1de9b6", "#e040fb"),
        ctk={},
        **_DARK_STATUS,
    ),
    "Light": dict(
        mode="light",
        window="#eef0f3",
        surface="#e4e6ea",
        panel="#ffffff",
        panel_alt="#f5f6f8",
        button="#d5d8dd", button_hover="#c3c7cd",
        inactive="#dde0e4", inactive_hover="#cdd1d6",
        neutral="#8d939a", neutral_hover="#787e85",
        border="#b9bec5",
        text="#1a1a1a", text_soft="#333333", text_muted="#5f6368",
        text_faint="#80868b", text_disabled="#b0b4b9",
        accent="#3b8ed0", accent_hover="#36719f", accent_text="#ffffff",
        highlight="#0b6fa4", highlight_hover="#0d86c4",
        logo="#1f6aa5", clock="#5f6368", sidebar_border="#c9b458",
        tile_accents=("#d81b44", "#0077c2", "#2e8b0f", "#b78300", "#d35400", "#6a3fd8", "#00897b", "#ad1457"),
        # darker grey behind the unselected segmented-button options, whose text is white
        ctk={"#979da2": "#737a82", "gray70": "#8a9098"},
        ok="#2e7d32", warn="#b26a00", error="#c62828",
    ),
    "Midnight": dict(          # true black, for OLED screens and dark rooms
        mode="dark",
        window="#000000",
        surface="#050505",
        panel="#0d0d0d",
        panel_alt="#0a0a0a",
        button="#1a1a1a", button_hover="#262626",
        inactive="#111111", inactive_hover="#1f1f1f",
        neutral="#333333", neutral_hover="#444444",
        border="#262626",
        text="#e6e6e6", text_soft="#c8c8c8", text_muted="#8a8a8a",
        text_faint="#555555", text_disabled="#3a3a3a",
        accent="#00838f", accent_hover="#00a3b3", accent_text="#ffffff",
        highlight="#00e5ff", highlight_hover="#80f2ff",
        logo="#4dd0e1", clock="#b0bec5", sidebar_border="#1f3a3d",
        tile_accents=("#ff2d55", "#00b4ff", "#39ff14", "#ffc107", "#ff7a1a", "#b388ff", "#1de9b6", "#e040fb"),
        ctk={"gray14": "#000000", "gray17": "#0a0a0a", "gray20": "#111111", "gray23": "#141414",
             "gray28": "#262626", "gray29": "#1a1a1a", "gray41": "#2a2a2a", "gray53": "#3a3a3a",
             "#343638": "#141414", "#565b5e": "#2a2a2a", "#1d1e1e": "#050505", "#4a4d50": "#262626",
             "#dce4ee": "#e6e6e6", "#1f6aa5": "#00838f", "#144870": "#006670", "#203a4f": "#004d55"},
        **_DARK_STATUS,
    ),
    "Cinema": dict(            # warm dark brown with amber accents
        mode="dark",
        window="#14100c",
        surface="#1b1612",
        panel="#241d17",
        panel_alt="#1f1914",
        button="#3a2f25", button_hover="#4a3c2f",
        inactive="#2a221b", inactive_hover="#3a2f25",
        neutral="#5a4a3a", neutral_hover="#6e5b48",
        border="#4a3c2f",
        text="#f3e9dc", text_soft="#e0d2bf", text_muted="#a89580",
        text_faint="#6e5f4f", text_disabled="#574a3d",
        accent="#b86e00", accent_hover="#d4860f", accent_text="#ffffff",
        highlight="#ffb74d", highlight_hover="#ffd08a",
        logo="#ffcc80", clock="#ffe0b2", sidebar_border="#6e5230",
        tile_accents=("#ff5c5c", "#ffb74d", "#c5e17a", "#ffd54f", "#ff8a50", "#d7a9ff", "#80cbc4", "#f48fb1"),
        ctk={"gray14": "#14100c", "gray17": "#1f1914", "gray20": "#241d17", "gray23": "#2a221b",
             "gray28": "#4a3c2f", "gray29": "#3a2f25", "gray41": "#4a3c2f", "gray53": "#6e5b48",
             "#343638": "#2a221b", "#565b5e": "#5a4a3a", "#1d1e1e": "#1b1612", "#4a4d50": "#4a3c2f",
             "#dce4ee": "#f3e9dc", "gray90": "#f3e9dc", "#949a9f": "#a89580",
             "#1f6aa5": "#b86e00", "#144870": "#8f5500", "#203a4f": "#5c3a0a"},
        **_DARK_STATUS,
    ),
}

C = SimpleNamespace(name=DEFAULT, **THEMES[DEFAULT])


def saved_theme():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            name = json.load(f).get("theme", DEFAULT)
    except (OSError, ValueError, AttributeError):
        name = DEFAULT
    return name if name in THEMES else DEFAULT


def save_theme(name):
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    data["theme"] = name
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def apply(name):
    """Make `name` the active theme for windows created from now on."""
    palette = THEMES.get(name) or THEMES[DEFAULT]
    C.__dict__.update(palette, name=name if name in THEMES else DEFAULT)
    try:
        import customtkinter as ctk
    except ImportError:            # the start screen alone only needs C
        return
    ctk.set_appearance_mode(C.mode)
    ctk.ThemeManager.load_theme("blue")        # fresh copy, then recolour it
    index = 0 if C.mode == "light" else 1
    remap = C.ctk
    if remap:
        for widget in ctk.ThemeManager.theme.values():
            for key, value in widget.items():
                if isinstance(value, list) and len(value) == 2 and isinstance(value[index], str):
                    value[index] = remap.get(value[index].lower(), value[index])


def load():
    """Apply the theme saved in app_settings.json (Dark when none)."""
    apply(saved_theme())
