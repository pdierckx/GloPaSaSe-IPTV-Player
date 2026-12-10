"""The GloPaSaSe icon (assets/glopasase.ico) on every window and in the taskbar.

install() runs once before the first window: it gives the process its own taskbar identity
(APP_ID, also set on the installer's shortcuts, so a pinned shortcut and the running app are
one taskbar button) and makes Tk windows and customtkinter's windows (which otherwise put the
CustomTkinter logo on themselves 200 ms after opening) use the app icon.
make_icon() draws the icon; build_exe.py calls it.
"""
import ctypes
import os
import sys
import tkinter as tk

APP_ID = "GloPaSaSe.IPTVPlayer"
ICON_SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]


def base_dir():
    """Folder of the program files: PyInstaller's bundle folder, or this script's folder."""
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def icon_path():
    return os.path.join(base_dir(), "assets", "glopasase.ico")


def draw(size):
    """Teal rounded square with a white play triangle, like the tray icon."""
    from PIL import Image, ImageDraw
    scale = 4                                        # draw large, shrink: smooth edges
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = s * 0.04
    d.rounded_rectangle((pad, pad, s - pad, s - pad), radius=s * 0.22, fill=(0, 131, 143, 255))
    d.rounded_rectangle((pad, pad, s - pad, s * 0.5), radius=s * 0.22, fill=(0, 151, 167, 255))
    d.rectangle((pad, s * 0.3, s - pad, s * 0.5), fill=(0, 151, 167, 255))
    d.rectangle((pad, s * 0.5, s - pad, s * 0.62), fill=(0, 131, 143, 255))
    cx, cy, r = s * 0.53, s * 0.5, s * 0.25
    d.polygon([(cx - r * 0.8, cy - r), (cx - r * 0.8, cy + r), (cx + r, cy)], fill="white")
    return img.resize((size, size), Image.LANCZOS)


def make_icon(path=None):
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "glopasase.ico")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    big = draw(256)
    big.save(path, format="ICO", sizes=[(n, n) for n in ICON_SIZES],
             append_images=[draw(n) for n in ICON_SIZES[:-1]])
    return path


def install():
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass
    path = icon_path()
    if not os.path.exists(path):
        return
    import customtkinter as ctk

    def set_icon(window):
        try:
            window.iconbitmap(path)
        except tk.TclError:
            pass

    ctk.CTk._windows_set_titlebar_icon = set_icon
    ctk.CTkToplevel._windows_set_titlebar_icon = set_icon
    original_init = tk.Tk.__init__

    def tk_init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        try:
            tk.Tk.wm_iconbitmap(self, default=path)   # this window and its Toplevels
        except tk.TclError:
            pass

    tk.Tk.__init__ = tk_init
