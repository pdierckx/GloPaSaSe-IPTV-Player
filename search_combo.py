"""A searchable drop-down: an entry whose list shows only the values containing what was typed.

Used for the channel field in the recording scheduler (thousands of channels). Typing
filters the list (case-insensitive; several words must all occur, in any order); a click,
or Enter on the highlighted row, picks a value. ↓/↑ move through the list, Escape closes
it, ▾ shows the whole list. The list is a borderless window below the entry, so it can
hang over the widgets underneath; keyboard focus stays in the entry while it is open.
"""
import tkinter as tk

import customtkinter as ctk

from i18n import T
from theme import C

MAX_ROWS = 300            # rows put in the list; more matches only show the count
VISIBLE_ROWS = 12


class SearchCombo(ctk.CTkFrame):
    def __init__(self, master, values, placeholder="", **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.values = list(values)
        self._lower = [v.lower() for v in self.values]
        self.matches = []
        self._hide_job = None

        # No textvariable: CTkEntry then shows no placeholder
        self.entry = ctk.CTkEntry(self, placeholder_text=placeholder)
        self.entry.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(self, text="▾", width=36, command=self.toggle_all).pack(side="left", padx=(6, 0))

        self.popup = tk.Toplevel(self)
        self.popup.withdraw()
        self.popup.overrideredirect(True)
        box = tk.Frame(self.popup, bg=C.panel, highlightthickness=1, highlightbackground=C.border)
        box.pack(fill="both", expand=True)
        self.count_label = tk.Label(box, text="", bg=C.panel, fg=C.text_muted, anchor="w", font=("Segoe UI", 9))
        self.count_label.pack(side="bottom", fill="x", padx=6)
        self.listbox = tk.Listbox(box, height=VISIBLE_ROWS, bg=C.panel, fg=C.text, relief="flat", bd=0,
                                  selectbackground=C.accent, selectforeground=C.accent_text, activestyle="none",
                                  highlightthickness=0, font=("Segoe UI", 11), exportselection=False,
                                  takefocus=0)
        scrollbar = tk.Scrollbar(box, command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.listbox.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
        self.listbox.bind("<ButtonRelease-1>", self._pick_clicked)

        inner = self.entry._entry          # the tk.Entry inside CTkEntry gets the keys
        inner.bind("<KeyRelease>", self._on_key)
        inner.bind("<Down>", lambda e: self._move(1))
        inner.bind("<Up>", lambda e: self._move(-1))
        inner.bind("<Return>", self._pick_highlighted)
        inner.bind("<Escape>", lambda e: self.hide())
        inner.bind("<FocusOut>", lambda e: self._schedule_hide())
        inner.bind("<Button-1>", lambda e: self.after(1, self.show_matches))

    # ---------- public ----------
    def get(self):
        return self.entry.get().strip()

    def set(self, value):
        self.entry.delete(0, tk.END)
        self.entry.insert(0, value)

    def is_valid(self):
        """True when the text is exactly one of the values."""
        return self.get() in self.values

    def show_matches(self):
        """Fill the list with the values matching the text and show it below the entry."""
        words = self.get().lower().split()
        matches = [v for v, low in zip(self.values, self._lower) if all(w in low for w in words)]
        self.matches = matches[:MAX_ROWS]
        self.listbox.delete(0, tk.END)
        if self.matches:
            self.listbox.insert(tk.END, *self.matches)
            self.listbox.selection_set(0)
        self.listbox.yview_moveto(0)              # a new search starts at the top
        if len(matches) > MAX_ROWS:
            self.count_label.configure(text=T("{shown} of {count} channels: type more to narrow the list",
                                              shown=MAX_ROWS, count=len(matches)))
        else:
            self.count_label.configure(text=T("{count} channels", count=len(matches)))
        self._place_popup()

    def toggle_all(self):
        if self.popup.winfo_viewable():
            self.hide()
        else:
            self.entry._entry.focus_set()
            self.show_matches()

    def hide(self):
        if self._hide_job:
            self.after_cancel(self._hide_job)
            self._hide_job = None
        self.popup.withdraw()

    # ---------- internals ----------
    def _place_popup(self):
        self.popup.attributes("-topmost", True)     # before placing: see date_picker
        self.update_idletasks()
        width = self.winfo_width()
        x, y = self.winfo_rootx(), self.winfo_rooty() + self.winfo_height() + 2
        self.popup.geometry(f"{width}x{VISIBLE_ROWS * 22 + 30}+{x}+{y}")
        self.popup.deiconify()
        self.popup.lift()

    def _on_key(self, event):
        if event.keysym in ("Up", "Down", "Return", "KP_Enter", "Escape", "Tab",
                            "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R"):
            return
        self.show_matches()

    def _move(self, step):
        if not self.popup.winfo_viewable():
            self.show_matches()
            return "break"
        if not self.matches:
            return "break"
        current = self.listbox.curselection()
        index = min(max((current[0] if current else -1) + step, 0), len(self.matches) - 1)
        self.listbox.selection_clear(0, tk.END)
        self.listbox.selection_set(index)
        self.listbox.see(index)
        return "break"

    def _pick(self, index):
        if 0 <= index < len(self.matches):
            self.set(self.matches[index])
            self.entry._entry.icursor(tk.END)
        self.hide()

    def _pick_clicked(self, event):
        index = self.listbox.nearest(event.y)
        self._pick(index)
        self.entry._entry.focus_set()

    def _pick_highlighted(self, event=None):
        if self.popup.winfo_viewable():
            current = self.listbox.curselection()
            if current:
                self._pick(current[0])
        return "break"

    def _schedule_hide(self):
        # Clicking the list takes the focus from the entry: wait so that click can still pick
        if self._hide_job:
            self.after_cancel(self._hide_job)
        self._hide_job = self.after(200, self._hide_unless_focused)

    def _hide_unless_focused(self):
        self._hide_job = None
        focus = self.focus_get()
        if focus is not self.entry._entry:
            self.popup.withdraw()
