"""Small helpers shared by the player modules: labels, app_settings.json, Tk cleanup and tooltips."""
import json
import os
import tkinter as tk
from theme import C
from i18n import T


def resolution_label(width, height):
    """'1920×1080 FHD' for the bottom bar."""
    tag = "4K" if height >= 2000 else "QHD" if height >= 1440 else "FHD" if height >= 1000         else "HD" if height >= 700 else "SD"
    return f"{width}×{height} {tag}"


def list_title(content_type):
    """Title above the channel list: what it holds for this content type, translated."""
    icon, text = {"Movies": ("🎥", "Movies"), "Series": ("📺", "Series"),
                  "Radio": ("📻", "Stations")}.get(content_type, ("📺", "Channels"))
    return f"{icon} {T(text)}"


def local_hm(dt):
    """Aware datetime -> local 'HH:MM'."""
    return dt.astimezone().strftime("%H:%M")


def open_recordings_folder():
    recordings_dir = os.path.join(os.getcwd(), "Recordings")
    os.makedirs(recordings_dir, exist_ok=True)
    if os.name == "nt":
        os.startfile(recordings_dir)


def release_tk_variables(window):
    """Unset every Tk variable (StringVar, BooleanVar, ...) of this window's interpreter now,
    on the main thread. Background threads (EPG refresh loop, workers) can hold the closed
    player a little longer; if the last reference went away there, Python would run
    Variable.__del__ on that thread and print "RuntimeError: main thread is not in main loop"."""
    import gc
    interp = window.tk
    for obj in gc.get_objects():
        if isinstance(obj, tk.Variable) and getattr(obj, "_tk", None) is interp:
            try:
                obj.__del__()
            except Exception:
                pass
            obj._tk = None              # makes the later __del__ (on any thread) a no-op


def cancel_pending_afters(widget):
    """Cancel every pending after() event of this Tk interpreter, so none fires on a
    destroyed window. Uses Tcl's `after cancel` directly instead of widget.after_cancel():
    after_cancel() also deletes the Python callback command, and when that callback was
    registered by a child widget (e.g. customtkinter hover/click animations) the child's
    later destroy() fails with "can't delete Tcl command". destroy() cleans up the
    callbacks itself."""
    for after_id in widget.tk.splitlist(widget.tk.call("after", "info")):
        try:
            widget.tk.call("after", "cancel", after_id)
        except tk.TclError:
            pass


APP_SETTINGS_FILE = "app_settings.json"


# Settings choice -> style of the bottom-bar buttons
BAR_STYLES = {"Icons + text": "both", "Icons only": "icons", "Text only": "text"}


def load_app_settings():
    try:
        with open(APP_SETTINGS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_app_setting(key, value):
    data = load_app_settings()
    data[key] = value
    with open(APP_SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


class Tooltip:
    """Small label shown under a widget while the mouse is over it (used for icon-only buttons)."""

    def __init__(self, widget, text=""):
        self.widget, self.text, self.tip = widget, text, None
        widget.bind("<Enter>", self.show, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")

    def show(self, event=None):
        if not self.text or self.tip:
            return
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.attributes("-topmost", True)
        tk.Label(self.tip, text=self.text, bg=C.panel, fg=C.text, font=("Segoe UI", 10),
                 bd=1, relief="solid", padx=6, pady=2).pack()
        self.tip.update_idletasks()
        x = self.widget.winfo_rootx() + (self.widget.winfo_width() - self.tip.winfo_width()) // 2
        y = self.widget.winfo_rooty() - self.tip.winfo_height() - 4      # above: the bar is at the bottom
        self.tip.wm_geometry(f"+{x}+{y}")

    def hide(self, event=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None
