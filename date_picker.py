"""A small pop-up month calendar for picking a date (used by the recording scheduler).

DatePicker(entry, on_pick=None) opens just below the entry, on the month of the date in it
(today when empty or invalid). Clicking a day writes it into the entry as YYYY-MM-DD and
closes the calendar; ◀ / ▶ change the month; Escape or ✕ closes it. Days before
earliest (default: today) are greyed out and can't be picked.
"""
import calendar
import tkinter as tk
from datetime import date, datetime

import customtkinter as ctk

import i18n
from theme import C

DATE_FORMAT = "%Y-%m-%d"


class DatePicker(tk.Toplevel):
    def __init__(self, entry, on_pick=None, earliest=None):
        super().__init__(entry, bg=C.surface, highlightthickness=1, highlightbackground=C.border)
        self.entry = entry
        self.on_pick = on_pick
        self.today = date.today()
        self.earliest = earliest or self.today
        try:
            self.selected = datetime.strptime(entry.get().strip(), DATE_FORMAT).date()
        except ValueError:
            self.selected = None
        shown = self.selected or self.today
        self.year, self.month = shown.year, shown.month

        self.overrideredirect(True)
        self.transient(entry.winfo_toplevel())

        header = tk.Frame(self, bg=C.surface)
        header.pack(fill="x", padx=8, pady=(8, 4))
        nav = dict(width=32, height=28, fg_color=C.button, hover_color=C.button_hover, text_color=C.text, bg_color=C.surface)
        ctk.CTkButton(header, text="◀", command=lambda: self.change_month(-1), **nav).pack(side="left")
        self.month_label = ctk.CTkLabel(header, text="", font=ctk.CTkFont(size=14, weight="bold"),
                                        fg_color=C.surface, text_color=C.text)
        self.month_label.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(header, text="✕", command=self.close, **nav).pack(side="right")
        ctk.CTkButton(header, text="▶", command=lambda: self.change_month(1), **nav).pack(side="right", padx=(0, 4))

        self.grid_frame = tk.Frame(self, bg=C.surface)
        self.grid_frame.pack(padx=8, pady=(0, 8))

        self.bind("<Escape>", lambda e: self.close())
        self.render()
        # Above the scheduler window, which lifts itself. Set before placing: on a borderless
        # window that isn't shown yet, -topmost / lift move it back to the screen's corner.
        self.attributes("-topmost", True)
        self.lift()
        self.place_below_entry()
        # The scheduler window holds a grab: take it while open so the days can be clicked
        self.previous_grab = self.grab_current()
        self.grab_set()
        self.focus_force()

    # ---------- layout ----------
    def place_below_entry(self):
        self.update_idletasks()
        x = self.entry.winfo_rootx()
        y = self.entry.winfo_rooty() + self.entry.winfo_height() + 2
        self.geometry(f"+{x}+{y}")

    def render(self):
        for child in self.grid_frame.winfo_children():
            child.destroy()
        language = i18n.get_language()
        self.month_label.configure(text=f"{i18n.MONTHS[language][self.month - 1]} {self.year}")
        for column, name in enumerate(i18n.WEEKDAYS[language]):
            tk.Label(self.grid_frame, text=name[:2].capitalize(), bg=C.surface, fg=C.text_muted,
                     font=("Segoe UI", 10, "bold"), width=4).grid(row=0, column=column, pady=(0, 2))
        weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(self.year, self.month)
        for row, week in enumerate(weeks, start=1):
            for column, day in enumerate(week):
                if day:
                    self._day_button(date(self.year, self.month, day)).grid(row=row, column=column, padx=2, pady=2)

    def _day_button(self, day):
        allowed = day >= self.earliest
        selected = day == self.selected
        button = ctk.CTkButton(
            self.grid_frame, text=str(day.day), width=38, height=32, corner_radius=6,
            fg_color=C.accent if selected else C.panel,
            hover_color=C.accent_hover if allowed else C.panel,
            text_color=(C.accent_text if selected else C.text) if allowed else C.text_disabled,
            border_width=2 if day == self.today else 0, border_color=C.highlight,
            bg_color=C.surface, state="normal" if allowed else "disabled",
            command=lambda d=day: self.pick(d))
        return button

    # ---------- actions ----------
    def change_month(self, step):
        month = self.month + step
        self.year += (month - 1) // 12
        self.month = (month - 1) % 12 + 1
        self.render()

    def pick(self, day):
        self.entry.delete(0, tk.END)
        self.entry.insert(0, day.strftime(DATE_FORMAT))
        if self.on_pick:
            self.on_pick(day)
        self.close()

    def close(self):
        try:
            self.grab_release()
            if self.previous_grab and self.previous_grab.winfo_exists():
                self.previous_grab.grab_set()
        except tk.TclError:
            pass
        self.destroy()
