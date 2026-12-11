"""The recording scheduler window (schedules.json); the recordings themselves are made by
recording_scheduler.RecordingScheduler.

Mixin of IPTVPlayer: methods use the player's attributes through self."""
import json
import os
import tkinter as tk
import customtkinter as ctk
from datetime import datetime
from recording_scheduler import current_occurrence, next_five_minutes, is_over, afternoon_instead
from date_picker import DatePicker
from search_combo import SearchCombo
from i18n import T, format_date
from epg import GUIDE
from player_util import local_hm
import series_recordings


class SchedulerMixin:
    """Part of IPTVPlayer (IPTV_Player.py), which mixes this class in."""

    def load_schedules(self):
        if os.path.exists("schedules.json"):
            try:
                with open("schedules.json", "r", encoding="utf-8") as f:
                    data = json.load(f)
                for s in data:
                    if "start_datetime" not in s and "start_time" in s:
                        today = datetime.now().strftime("%Y-%m-%d")
                        s["start_datetime"] = f"{today}T{s['start_time']}:00"
                        if "start_time" in s: del s["start_time"]
                self.schedules = data
                self.save_schedules()
            except:
                self.schedules = []
        else:
            self.schedules = []

    def save_schedules(self):
        with open("schedules.json", "w", encoding="utf-8") as f:
            json.dump(self.schedules, f, indent=2)

    def schedule_filter(self, event=None):
        """Re-filter shortly after typing stops instead of on every key (big lists take seconds)."""
        if getattr(self, "_filter_job", None):
            self.after_cancel(self._filter_job)
        self._filter_job = self.after(300, self._run_scheduled_filter)

    def _run_scheduled_filter(self):
        self._filter_job = None
        self.filter_channels()

    # ====================== SCHEDULER ======================
    def show_scheduler(self):
        if not self.channels:
            self.show_auto_message("Warning", T("Please load your playlist first!"))
            return
        modal = self.pages.open(scroll=True)
        modal.help_topic = "recordings"
        modal.title(T("Recording Scheduler"))
        modal.geometry("950x720")
        if self.scheduler_only:
            # Opened from the start screen: the player window stays hidden and closing the
            # scheduler returns to the start screen.
            close_scheduler = self.go_home
            modal.protocol("WM_DELETE_WINDOW", close_scheduler)
            modal.after(100, lambda: (modal.lift(), modal.focus_force()))
        else:
            close_scheduler = modal.destroy
        modal.grab_set()

        ctk.CTkLabel(modal, text=T("Add New Scheduled Recording"), font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)

        ctk.CTkLabel(modal, text=T("Channel:")).pack(anchor="w", padx=20)
        channel_names = [ch["name"] for ch in self.channels]
        # Type part of a name: the list only shows the channels containing it
        self.schedule_combo = SearchCombo(modal, channel_names, placeholder=T("Type to search channels…"))
        self.schedule_combo.pack(pady=5, padx=20, fill="x")

        ctk.CTkLabel(modal, text=T("Date (YYYY-MM-DD):")).pack(anchor="w", padx=20, pady=(10,0))
        date_row = ctk.CTkFrame(modal, fg_color="transparent")
        date_row.pack(pady=5, padx=20, fill="x")
        self.date_entry = ctk.CTkEntry(date_row, placeholder_text="2026-04-10")
        self.date_entry.pack(side="left", fill="x", expand=True)
        self.date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
        ctk.CTkButton(date_row, text="📅", width=40, command=self.open_date_picker).pack(side="left", padx=(6, 0))
        # A click in the date field opens the calendar too (typing a date still works)
        self.date_entry.bind("<Button-1>", lambda e: self.open_date_picker())

        ctk.CTkLabel(modal, text=T("Time (HH:MM):")).pack(anchor="w", padx=20, pady=(10,0))
        self.start_time_entry = ctk.CTkEntry(modal, placeholder_text="14:30")
        self.start_time_entry.pack(pady=5, padx=20, fill="x")
        # Start from the next 5-minute mark (24-hour clock, so 2:40 in the afternoon is 14:40)
        self.start_time_entry.insert(0, next_five_minutes(datetime.now()).strftime("%H:%M"))

        ctk.CTkLabel(modal, text=T("Duration (minutes):")).pack(anchor="w", padx=20, pady=(10,0))
        self.duration_entry = ctk.CTkEntry(modal, placeholder_text="60")
        self.duration_entry.pack(pady=5, padx=20, fill="x")

        self.repeat_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(modal, text=T("Repeat daily (after this date)"), variable=self.repeat_var).pack(anchor="w", padx=20, pady=10)

        ctk.CTkButton(modal, text=T("Add Schedule"), command=lambda: self.add_schedule(modal)).pack(pady=15)

        ctk.CTkLabel(modal, text=T("Scheduled Recordings (Double-click to delete)"), font=ctk.CTkFont(size=16, weight="bold")).pack(pady=(20,5))
        self.schedule_listbox = tk.Listbox(modal, height=8, font=("Consolas", 11))  # grows with the window
        self.schedule_listbox.pack(pady=5, padx=20, fill="both", expand=True)
        self.schedule_listbox.bind("<Double-Button-1>", lambda e: self.delete_schedule(modal))

        actions = ctk.CTkFrame(modal, fg_color="transparent")
        actions.pack(pady=10)
        ctk.CTkButton(actions, text=T("Delete Selected"), fg_color="red",
                      command=lambda: self.delete_schedule(modal)).pack(side="left", padx=8)
        ctk.CTkButton(actions, text=T("Close"), command=close_scheduler).pack(side="left", padx=8)

        self.refresh_schedule_list(modal)

    def open_date_picker(self):
        picker = getattr(self, "_date_picker", None)
        if picker is not None and picker.winfo_exists():
            return
        self._date_picker = DatePicker(self.date_entry)

    def add_schedule(self, modal):
        channel_name = self.schedule_combo.get()
        date_str = self.date_entry.get().strip()
        time_str = self.start_time_entry.get().strip()
        try:
            duration = int(self.duration_entry.get().strip())
            if duration <= 0:
                raise ValueError
        except ValueError:
            self.show_auto_message("Warning", T("Duration must be a number"))
            return
        if not channel_name or not date_str or not time_str:
            self.show_auto_message("Warning", T("Please fill all fields"))
            return
        if not self.schedule_combo.is_valid():
            self.show_auto_message("Warning", T("Choose a channel from the list"))
            return
        try:
            start_dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
        except:
            self.show_auto_message("Warning", T("Use YYYY-MM-DD HH:MM"))
            return
        # A one-off recording that is already over would never start: refuse it instead of
        # saving it silently (a time like 02:40 typed for 14:40 ended up here)
        now = datetime.now()
        if is_over(start_dt, duration, self.repeat_var.get(), now):
            message = T("{date} {time} has already passed, so it would never be recorded.",
                        date=start_dt.strftime("%Y-%m-%d"), time=start_dt.strftime("%H:%M"))
            afternoon = afternoon_instead(start_dt, duration, now)
            if afternoon:
                message += "\n" + T("Did you mean {time}? Times use the 24-hour clock.",
                                    time=afternoon.strftime("%H:%M"))
            self.show_auto_message("Warning", message, duration_ms=8000)
            return

        schedule = {"channel": channel_name, "start_datetime": start_dt.isoformat(), "duration": duration, "repeat": self.repeat_var.get()}
        # Store the stream URL so the background scheduler doesn't have to search Live.m3u for it
        channel = next((ch for ch in self.channels if ch["name"] == channel_name), None)
        if channel:
            schedule["url"] = channel["url"]
        self.schedules.append(schedule)
        self.save_schedules()
        self.refresh_schedule_list(modal)
        self.show_auto_message("Success", T("Scheduled {channel} on {date} at {time}", channel=channel_name, date=date_str, time=time_str))

    def delete_schedule(self, modal):
        try:
            idx = self.schedule_listbox.curselection()[0]
            if idx >= len(self.schedules):       # a series recording (listed after the schedules)
                rule = self._listed_rules[idx - len(self.schedules)]
                self.stop_series(rule)
                return
            deleted = self.schedules.pop(idx)
            self.save_schedules()
            self.refresh_schedule_list(modal)
            self.show_auto_message("Deleted", T("Removed schedule for {channel}", channel=deleted["channel"]))
        except:
            self.show_auto_message("Warning", T("Please select a schedule to delete"))

    def refresh_schedule_list(self, modal):
        self.schedule_listbox.delete(0, tk.END)
        for s in self.schedules:
            dt = datetime.fromisoformat(s["start_datetime"])
            date_time_str = dt.strftime("%Y-%m-%d %H:%M")
            repeat_text = " " + T("(daily)") if s.get("repeat") else ""
            start, end = current_occurrence(s, datetime.now())
            if start <= datetime.now() < end:
                repeat_text += "  " + T("● recording")
            elif not s.get("repeat") and end <= datetime.now():
                repeat_text += "  " + T("(passed)")
            title = f"  |  {s['title']}" if s.get("title") else ""
            line = f"{s['channel']}{title}  |  {date_time_str}  |  {s['duration']} min{repeat_text}"
            self.schedule_listbox.insert(tk.END, line)
        self._listed_rules = series_recordings.load_rules()
        for rule in self._listed_rules:
            upcoming = series_recordings.next_broadcast(rule, GUIDE)
            if upcoming is None:
                when = T("no broadcast in the guide now")
            else:
                when = T("next: {when}", when=f"{format_date(upcoming.start.astimezone(), 'day')} {local_hm(upcoming.start)}")
            self.schedule_listbox.insert(
                tk.END, f"⏺⏺ {T('All episodes')}: {rule['title']}  |  {rule['channel']}  |  {when}")
