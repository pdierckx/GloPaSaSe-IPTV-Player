"""Recordings library shown in the player's video area: every .ts file in Recordings/ with
programme title, channel, date and size, newest first; play, rename, delete (to the
Recycle Bin) and open the folder.

File names come from the recorders: "<title> - <channel>_YYYYmmdd_HHMMSS.ts" (recorded
from the guide) or "<channel>_YYYYmmdd_HHMMSS.ts"; renamed files simply show their name.
A file changed in the last RECORDING_ACTIVE seconds is taken to be still recording
(VLC writes it continuously) and can't be renamed or deleted yet.
"""
import ctypes
import os
import re
import time
import tkinter as tk
from datetime import datetime
from tkinter import ttk

import customtkinter as ctk

from i18n import T, format_date
from theme import C

RECORDINGS_DIR = "Recordings"
EXTENSIONS = (".ts", ".mp4", ".mkv")
RECORDING_ACTIVE = 15            # seconds since the last write
STAMP_RE = re.compile(r"^(?P<name>.*)_(?P<date>\d{8})_(?P<time>\d{6})$")
INVALID_CHARS = set('\\/:*?"<>|')


def folder():
    return os.path.join(os.getcwd(), RECORDINGS_DIR)


def size_text(size):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f} {unit}" if unit in ("B", "KB") else f"{size:.1f} {unit}"
        size /= 1024


def scan():
    """Recording dicts {path, file, title, channel, when (datetime), size, active}, newest first."""
    items = []
    try:
        entries = list(os.scandir(folder()))
    except OSError:
        return items
    now = time.time()
    for entry in entries:
        if not entry.is_file() or not entry.name.lower().endswith(EXTENSIONS):
            continue
        stem = os.path.splitext(entry.name)[0]
        stat = entry.stat()
        title, channel, when = stem, "", datetime.fromtimestamp(stat.st_mtime)
        m = STAMP_RE.match(stem)
        if m:
            try:
                when = datetime.strptime(m.group("date") + m.group("time"), "%Y%m%d%H%M%S")
            except ValueError:
                pass
            name = m.group("name")
            if " - " in name:
                title, channel = name.split(" - ", 1)
            else:
                title, channel = name, name
        items.append(dict(path=entry.path, file=entry.name, title=title, channel=channel, when=when,
                          stamp=f"_{m.group('date')}_{m.group('time')}" if m else "",
                          size=stat.st_size, active=0 <= now - stat.st_mtime < RECORDING_ACTIVE))
    items.sort(key=lambda r: r["when"], reverse=True)
    return items


def move_to_recycle_bin(path):
    """Delete with undo (Recycle Bin) through the Windows shell. Raises OSError on failure."""
    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", ctypes.c_void_p), ("wFunc", ctypes.c_uint), ("pFrom", ctypes.c_wchar_p),
                    ("pTo", ctypes.c_wchar_p), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", ctypes.c_int),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", ctypes.c_wchar_p)]
    FO_DELETE, FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI = 3, 4, 0x10, 0x40, 0x400
    op = SHFILEOPSTRUCTW(None, FO_DELETE, os.path.abspath(path) + "\0", None,
                         FOF_SILENT | FOF_NOCONFIRMATION | FOF_ALLOWUNDO | FOF_NOERRORUI, 0, None, None)
    result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if result or op.fAnyOperationsAborted or os.path.exists(path):
        raise OSError(f"SHFileOperation failed ({result})")


class RecordingsView(ctk.CTkFrame):
    COLUMNS = (("title", "Programme", 420), ("channel", "Channel", 260), ("when", "Recorded", 230),
               ("size", "Size", 110))

    def __init__(self, master, on_play, on_back, ask, message, **kwargs):
        """on_play(recording dict); ask(title, text, yes_text, on_yes) shows a confirmation;
        message(title, text) a short notice."""
        super().__init__(master, fg_color=C.surface, **kwargs)
        self.on_play, self.on_back, self.ask, self.message = on_play, on_back, ask, message
        self.items = []
        self._refresh_job = None
        self.playing_path = None

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(10, 6))
        ctk.CTkButton(header, text="◀ " + T("Back"), width=90, command=self.on_back).pack(side="left")
        ctk.CTkLabel(header, text="📼 " + T("Recordings"), font=ctk.CTkFont(size=20, weight="bold")).pack(
            side="left", padx=14)
        self.summary_label = ctk.CTkLabel(header, text="", text_color=C.text_muted)
        self.summary_label.pack(side="left", padx=6)
        ctk.CTkButton(header, text="📁 " + T("Open folder"), width=130, fg_color=C.button,
                      hover_color=C.button_hover, text_color=C.text, command=self.open_folder).pack(side="right")

        style = ttk.Style(self)
        style.theme_use("clam")              # the only theme whose colours can all be set
        style.configure("Recordings.Treeview", background=C.panel, fieldbackground=C.panel, foreground=C.text,
                        rowheight=30, font=("Segoe UI", 11), borderwidth=0)
        style.map("Recordings.Treeview", background=[("selected", C.accent)],
                  foreground=[("selected", C.accent_text)])
        style.configure("Recordings.Treeview.Heading", background=C.button, foreground=C.text,
                        font=("Segoe UI", 10, "bold"), relief="flat", borderwidth=0)
        style.map("Recordings.Treeview.Heading", background=[("active", C.button_hover)])
        style.layout("Recordings.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])   # no border

        box = tk.Frame(self, bg=C.panel, highlightthickness=1, highlightbackground=C.border)
        box.pack(fill="both", expand=True, padx=12, pady=(0, 6))
        self.tree = ttk.Treeview(box, columns=[c[0] for c in self.COLUMNS], show="headings",
                                 style="Recordings.Treeview", selectmode="browse")
        for key, heading, width in self.COLUMNS:
            self.tree.heading(key, text=T(heading), anchor="w")
            self.tree.column(key, width=width, anchor="e" if key == "size" else "w", stretch=key == "title")
        self.tree.tag_configure("active", foreground="#ff6b6b")
        scrollbar = ctk.CTkScrollbar(box, command=self.tree.yview, fg_color=C.panel)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True, padx=4, pady=4)
        self.tree.bind("<Double-Button-1>", lambda e: self.play())
        self.tree.bind("<Return>", lambda e: self.play())
        self.tree.bind("<F2>", lambda e: self.rename())
        self.tree.bind("<Delete>", lambda e: self.delete())

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=12, pady=(0, 10))
        ctk.CTkButton(actions, text="▶ " + T("Play"), width=120, command=self.play).pack(side="left")
        ctk.CTkButton(actions, text="✎ " + T("Rename"), width=120, fg_color=C.button, hover_color=C.button_hover,
                      text_color=C.text, command=self.rename).pack(side="left", padx=8)
        ctk.CTkButton(actions, text="🗑 " + T("Delete"), width=120, fg_color=C.button, hover_color=C.button_hover,
                      text_color=C.text, command=self.delete).pack(side="left")
        ctk.CTkLabel(actions, text=T("Double-click: play   ·   F2: rename   ·   Del: delete"),
                     text_color=C.text_muted, font=ctk.CTkFont(size=11)).pack(side="left", padx=16)
        self.empty_label = ctk.CTkLabel(self, text="", text_color=C.text_muted)

    # ---------- public ----------
    def show(self, playing_path=None):
        """Rescan and show; keeps rescanning every few seconds while visible."""
        self.playing_path = playing_path
        self.refresh(select=playing_path)
        if self._refresh_job is None:
            self._refresh_job = self.after(5000, self._auto_refresh)

    def refresh(self, select=None):
        if select is None:
            current = self.selected()
            select = current["path"] if current else None
        self.items = scan()
        self.tree.delete(*self.tree.get_children())
        for i, rec in enumerate(self.items):
            title = rec["title"] + ("   ● " + T("recording") if rec["active"] else "")
            if rec["path"] == self.playing_path:
                title += "   ▶ " + T("last played")
            when = format_date(rec["when"], "short") + rec["when"].strftime("  %H:%M")
            self.tree.insert("", "end", iid=str(i), values=(title, rec["channel"], when, size_text(rec["size"])),
                             tags=("active",) if rec["active"] else ())
        index = next((i for i, r in enumerate(self.items) if r["path"] == select), 0 if self.items else None)
        if index is not None:
            self.tree.selection_set(str(index))
            self.tree.see(str(index))
        total = sum(r["size"] for r in self.items)
        try:
            free = ctypes.c_ulonglong(0)
            ctypes.windll.kernel32.GetDiskFreeSpaceExW(folder() if os.path.isdir(folder()) else os.getcwd(),
                                                       ctypes.byref(free), None, None)
            free_text = "   ·   " + T("{size} free", size=size_text(free.value))
        except Exception:
            free_text = ""
        count = len(self.items)
        self.summary_label.configure(
            text=(T("1 recording") if count == 1 else T("{count} recordings", count=count))
            + f"   ·   {size_text(total)}" + free_text)
        if self.items:
            self.empty_label.place_forget()
        else:
            self.empty_label.configure(text=T("No recordings yet. Record a programme from the guide, "
                                              "the scheduler or the ⏺ Record button."))
            self.empty_label.place(relx=0.5, rely=0.45, anchor="center")

    def selected(self):
        selection = self.tree.selection()
        if not selection:
            return None
        index = int(selection[0])
        return self.items[index] if index < len(self.items) else None

    # ---------- actions ----------
    def play(self):
        rec = self.selected()
        if rec:
            self.on_play(rec)

    def rename(self):
        rec = self.selected()
        if not rec:
            return
        if rec["active"]:
            self.message("Rename", T("This recording is still in progress."))
            return
        # Only the programme title is edited; channel and date stay in the file name
        ext = os.path.splitext(rec["file"])[1]
        suffix = (f" - {rec['channel']}" if rec["channel"] else "") + rec["stamp"] if rec["stamp"] else ""
        RenameDialog(self, rec["title"], lambda new: self._do_rename(rec, new + suffix + ext))

    def _do_rename(self, rec, new_file):
        target = os.path.join(os.path.dirname(rec["path"]), new_file)
        if os.path.exists(target):
            self.message("Rename", T("A recording with that name already exists."))
            return
        try:
            os.rename(rec["path"], target)
        except OSError as e:
            self.message("Rename", T("Could not rename it ({error}). Is it still playing or recording?",
                                     error=type(e).__name__))
            return
        if self.playing_path == rec["path"]:
            self.playing_path = target
        self.refresh(select=target)

    def delete(self):
        rec = self.selected()
        if not rec:
            return
        if rec["active"]:
            self.message("Delete", T("This recording is still in progress."))
            return
        self.ask(T("Delete recording?"),
                 T("\"{title}\" ({size}) goes to the Recycle Bin.", title=rec["title"], size=size_text(rec["size"])),
                 "🗑 " + T("Delete"), lambda: self._do_delete(rec))

    def _do_delete(self, rec):
        try:
            move_to_recycle_bin(rec["path"])
        except OSError:
            self.message("Delete", T("Could not delete it. Is it still playing or recording?"))
            return
        self.refresh()

    def open_folder(self):
        os.makedirs(folder(), exist_ok=True)
        os.startfile(folder())

    # ---------- internals ----------
    def _auto_refresh(self):
        self._refresh_job = None
        if not self.winfo_exists() or not self.winfo_ismapped():
            return                           # show() starts it again
        if any(r["active"] for r in self.items) or len(scan()) != len(self.items):
            self.refresh()
        self._refresh_job = self.after(5000, self._auto_refresh)


class RenameDialog(ctk.CTkToplevel):
    def __init__(self, parent, name, on_ok):
        super().__init__(parent)
        self.on_ok = on_ok
        self.title(T("Rename"))
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        ctk.CTkLabel(self, text=T("New name:")).pack(anchor="w", padx=20, pady=(16, 4))
        self.entry = ctk.CTkEntry(self, width=460)
        self.entry.insert(0, name)
        self.entry.pack(padx=20)
        self.error = ctk.CTkLabel(self, text="", text_color=C.error)
        self.error.pack(anchor="w", padx=20)
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=(4, 16))
        ctk.CTkButton(row, text=T("Rename"), width=120, command=self.ok).pack(side="left", padx=6)
        ctk.CTkButton(row, text=T("Cancel"), width=120, fg_color=C.button, hover_color=C.button_hover,
                      text_color=C.text, command=self.destroy).pack(side="left", padx=6)
        self.entry.bind("<Return>", lambda e: self.ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.update_idletasks()
        top = parent.winfo_toplevel()
        self.geometry(f"+{top.winfo_rootx() + (top.winfo_width() - self.winfo_reqwidth()) // 2}"
                      f"+{top.winfo_rooty() + (top.winfo_height() - self.winfo_reqheight()) // 2}")
        self.after(80, lambda: (self.lift(), self.entry.focus_force(), self.entry.select_range(0, "end")))
        self.grab_set()

    def ok(self):
        name = self.entry.get().strip().rstrip(".")
        if not name:
            self.error.configure(text=T("Enter a name."))
            return
        if any(c in INVALID_CHARS for c in name):
            self.error.configure(text=T("A name can't contain any of these: {chars}", chars=' \\ / : * ? " < > |'))
            return
        self.destroy()
        self.on_ok(name)
