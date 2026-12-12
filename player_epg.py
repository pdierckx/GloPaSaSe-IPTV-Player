"""The programme guide: Now/Next in the bottom bar, the EPG text view and timeline, recording
a programme from the guide, searching the guide (guide_search.py) and reminders (reminders.py).

Mixin of IPTVPlayer: methods use the player's attributes through self."""
import threading
import time
import tkinter as tk
import customtkinter as ctk
from datetime import datetime, timezone, timedelta
from recording_scheduler import programme_schedule, covering_schedule, GUIDE_MARGIN_AFTER, GUIDE_MARGIN_BEFORE
from epg import GUIDE
import guide_search
import reminders
from channel_prefs import PREFS
from parental_lock import LOCK
from radio import channel_is_radio
from catchup import ARCHIVE
import series_recordings
import error_log
from theme import C
from i18n import format_date, T
from player_util import resolution_label, local_hm


SEARCH = guide_search.GuideSearch(GUIDE)   # the guide linked to Live.m3u, for open_guide_search


class EpgMixin:
    """Part of IPTVPlayer (IPTV_Player.py), which mixes this class in."""

    def epg_updater_loop(self):
        while self.running:
            if self.current_channel:
                self.update_now_playing_with_epg()
            time.sleep(15)

    def update_now_playing_with_epg(self):
        """'▶ Channel   |   Now: title (20:00–21:00)   ·   Next 21:00 title' in the bottom bar."""
        channel = self.current_channel
        if not channel:
            return
        text = f"▶ {channel['name']}"
        resolution = self.stream_resolution if channel is self.current_channel else None
        if resolution:
            text += f"   ·   {resolution_label(*resolution)}"
        if not self.is_live(channel):
            pass                         # movies/episodes: the programme guide is for live TV only
        elif GUIDE.state == "loading":
            text += "   |   " + T("EPG loading…")
        else:
            current, upcoming = GUIDE.now_next(channel)
            if current:
                text += f"   |   {T('Now')}: {current.title} ({local_hm(current.start)}–{local_hm(current.stop)})"
            if upcoming:
                text += f"   ·   {T('Next')} {local_hm(upcoming.start)} {upcoming.title}"
        self.safe_after(0, lambda: self.now_playing.configure(text=text))

    def epg_unavailable_message(self, channel):
        """Why there is no guide for this channel, or None if there is one."""
        if not channel:
            return T("Play a channel first.")
        if GUIDE.state == "loading":
            return T("The programme guide is still loading, try again in a moment.")
        if GUIDE.state == "error":
            return T("Programme guide could not be loaded:\n{error}", error=GUIDE.error)
        if GUIDE.state != "ready":
            return T("No programme guide loaded (Settings → EPG).")
        if not GUIDE.programmes(channel):
            return T("No programme guide for {channel}.", channel=channel["name"])
        return None

    def show_epg(self):
        channel = self.current_channel
        problem = self.epg_unavailable_message(channel)
        if problem:
            self.show_auto_message("EPG", problem)
            return
        modal = self.pages.open()
        modal.help_topic = "guide"
        modal.title(T("EPG - {channel}", channel=channel["name"]))
        modal.geometry("900x700")
        modal.transient(self)
        days = ARCHIVE.archive_days(channel)
        hint = (T("⏪ Catch-up: programmes of the last {days} days can be watched again (▶). "
                  "Click a programme to watch or record it.", days=days) if days
                else T("Click a programme to record it"))
        top = ctk.CTkFrame(modal, fg_color="transparent")
        top.pack(fill="x", padx=15, pady=(10, 0))
        ctk.CTkButton(top, text="🔎 " + T("Search the guide"), width=170, fg_color=C.button,
                      hover_color=C.button_hover, text_color=C.text,
                      command=self.open_guide_search).pack(side="right")
        ctk.CTkLabel(top, text=hint, text_color=C.text_muted, wraplength=640, justify="left").pack(side="left")
        text = tk.Text(modal, wrap="word", font=("Segoe UI", 11), bg=C.panel, fg=C.text,
                       relief="flat", padx=15, pady=10, highlightthickness=0, cursor="arrow")
        text.pack(fill="both", expand=True, padx=15, pady=(6, 15))
        text.tag_configure("day", font=("Segoe UI", 13, "bold"), foreground=C.highlight, spacing1=12, spacing3=4)
        text.tag_configure("time", font=("Consolas", 11), foreground=C.text_muted)
        text.tag_configure("title", font=("Segoe UI", 11, "bold"))
        text.tag_configure("now", background=C.accent, foreground=C.accent_text)
        text.tag_configure("rec", foreground="#ff4444", font=("Segoe UI", 11, "bold"))
        text.tag_configure("bell", foreground=C.highlight, font=("Segoe UI", 11, "bold"))
        text.tag_configure("desc", foreground=C.text_muted, lmargin1=110, lmargin2=110, spacing3=6)
        text.tag_configure("past", foreground=C.text_soft)
        text.tag_configure("play", foreground=C.ok, font=("Segoe UI", 11, "bold"))
        archive = {"items": None, "error": None}     # past programmes of the archive (catch-up)

        def load_archive():
            try:
                archive["items"] = ARCHIVE.listings(channel)
            except Exception as e:
                archive["error"] = True
                error_log.error("Catch-up programmes could not be loaded: " + error_log.redact(e))
            self.safe_after(0, lambda: modal.winfo_exists() and render(scroll_to_now=True))

        def render(scroll_to_now=False):
            top = text.yview()[0]
            text.configure(state="normal")
            text.delete("1.0", "end")
            now = datetime.now(timezone.utc)
            last_day = None
            if days:
                past = [p for p in archive["items"] or [] if p.archived and p.stop <= now]
                if archive["items"] is None and not archive["error"]:
                    text.insert("end", "⏪ " + T("Loading the programmes you can watch again…") + "\n", "past")
                elif archive["error"]:
                    text.insert("end", "⏪ " + T("The archive of this channel could not be loaded.") + "\n", "past")
                for i, p in enumerate(past):
                    day = format_date(p.start.astimezone(), "day")
                    if day != last_day:
                        text.insert("end", day + "\n", "day")
                        last_day = day
                    tag = f"past{i}"
                    text.insert("end", f"{local_hm(p.start)} – {local_hm(p.stop)}   ", ("time", tag))
                    text.insert("end", "▶ ", ("play", tag))
                    text.insert("end", p.title + "\n", ("title", "past", tag))
                    if p.desc:
                        text.insert("end", p.desc + "\n", ("desc", tag))
                    text.tag_bind(tag, "<Button-1>", lambda e, p=p: self.programme_menu(e, channel, p, render, archived=True))
                    text.tag_bind(tag, "<Enter>", lambda e: text.configure(cursor="hand2"))
                    text.tag_bind(tag, "<Leave>", lambda e: text.configure(cursor="arrow"))
            now_index = None
            reminded = reminders.load()
            for i, p in enumerate(GUIDE.upcoming(channel, now)):
                start = p.start.astimezone()
                day = format_date(start, "day")
                if day != last_day:
                    text.insert("end", day + "\n", "day")
                    last_day = day
                tag = f"prog{i}"                 # everything of one programme: clickable together
                is_now = p.start <= now < p.stop
                extra = ("now",) if is_now else ()
                if is_now:
                    now_index = text.index("end-1c")
                text.insert("end", f"{local_hm(p.start)} – {local_hm(p.stop)}   ", ("time", tag) + extra)
                if self.programme_recording(channel, p):
                    text.insert("end", "⏺ ", ("rec", tag))
                if reminders.find(reminded, channel["name"], p.start):
                    text.insert("end", "🔔 ", ("bell", tag))
                text.insert("end", p.title + ("   ● " + T("NOW") if is_now else "") + "\n", ("title", tag) + extra)
                if p.desc:
                    text.insert("end", p.desc + "\n", ("desc", tag))
                text.tag_bind(tag, "<Button-1>", lambda e, p=p: self.programme_menu(e, channel, p, render))
                text.tag_bind(tag, "<Enter>", lambda e: text.configure(cursor="hand2"))
                text.tag_bind(tag, "<Leave>", lambda e: text.configure(cursor="arrow"))
            text.configure(state="disabled")
            if scroll_to_now and now_index:
                text.see(now_index)                  # past programmes above, today in view
                text.yview_scroll(-3, "units")
            else:
                text.yview_moveto(top)
        render()
        if days:
            threading.Thread(target=load_archive, daemon=True).start()

    def show_graphical_epg(self):
        channel = self.current_channel
        problem = self.epg_unavailable_message(channel)
        if problem:
            self.show_auto_message("EPG", problem)
            return

        modal = self.pages.open(width=None)
        modal.help_topic = "guide"
        modal.title(T("Graphical EPG - {channel}", channel=channel["name"]))
        modal.geometry("1180x300")
        modal.transient(self)

        ctk.CTkLabel(modal, text=T("Timeline EPG - {channel}", channel=channel["name"]),
                     font=ctk.CTkFont(size=16, weight="bold")).pack(pady=(8, 0))
        ctk.CTkLabel(modal, text=T("Click a programme to record it"), text_color=C.text_muted).pack()

        canvas_frame = ctk.CTkFrame(modal)
        canvas_frame.pack(fill="both", expand=True, padx=15, pady=10)

        self.epg_canvas = tk.Canvas(canvas_frame, bg=C.surface, height=350)
        self.epg_canvas.pack(fill="both", expand=True)

        hbar = tk.Scrollbar(canvas_frame, orient="horizontal", command=self.epg_canvas.xview)
        hbar.pack(side="bottom", fill="x")
        self.epg_canvas.configure(xscrollcommand=hbar.set)

        self.draw_epg_timeline(self.epg_canvas, channel)

    def draw_epg_timeline(self, canvas, channel, keep_scroll=False):
        left = canvas.xview()[0] if keep_scroll else 0
        canvas.delete("all")
        programs = GUIDE.upcoming(channel)
        if not programs:
            canvas.create_text(590, 190, text=T("No EPG data available"), fill=C.text, font=("Arial", 14))
            return

        local_now = datetime.now()
        start_time = local_now - timedelta(minutes=5)
        end_time = local_now + timedelta(hours=24)
        px_per_min = 9

        total_minutes = int((end_time - start_time).total_seconds() / 60)
        canvas_width = max(3600, total_minutes * px_per_min)
        canvas.configure(scrollregion=(0, 0, canvas_width, 280))

        # Time labels on the hour and half hour
        first_tick = start_time.replace(second=0, microsecond=0) + timedelta(minutes=-start_time.minute % 30)
        tick = first_tick
        while tick <= end_time:
            x = (tick - start_time).total_seconds() / 60 * px_per_min
            canvas.create_text(x, 25, text=tick.strftime("%H:%M"), fill=C.text_muted, font=("Consolas", 10), anchor="n")
            tick += timedelta(minutes=30)

        now_x = int((local_now - start_time).total_seconds() / 60) * px_per_min
        canvas.create_line(now_x, 48, now_x, 240, fill="#ff4444", width=3)
        canvas.create_text(now_x + 30, 38, text=T("NOW"), fill="#ff4444", font=("Arial", 10, "bold"))

        y, bar_height = 85, 78
        redraw = lambda: self.draw_epg_timeline(canvas, channel, keep_scroll=True)
        for i, p in enumerate(programs):
            tag = f"prog{i}"                     # bar and its texts: clickable together
            recording = self.programme_recording(channel, p)
            prog_start = p.start.astimezone().replace(tzinfo=None)
            prog_stop = p.stop.astimezone().replace(tzinfo=None)
            if prog_start > end_time:
                break
            bar_start_x = max(0, int((prog_start - start_time).total_seconds() / 60) * px_per_min)
            bar_end_x = int((prog_stop - start_time).total_seconds() / 60) * px_per_min
            bar_width = max(4, bar_end_x - bar_start_x)

            is_current = prog_start <= local_now < prog_stop
            color = C.accent_hover if is_current else C.accent
            canvas.create_rectangle(bar_start_x, y, bar_start_x + bar_width, y + bar_height, tags=tag,
                                    fill=color, outline="#ff4444" if recording else C.border,
                                    width=3 if recording else 2)
            if bar_width > 60:  # only label bars wide enough for text
                max_chars = max(4, (bar_width - 20) // 8)
                title = ("⏺ " if recording else "") + p.title
                title = title if len(title) <= max_chars else title[:max_chars - 1] + "…"
                canvas.create_text(bar_start_x + 12, y + 24, text=title, fill=C.accent_text,
                                   font=("Arial", 10, "bold"), anchor="w", tags=tag)
                canvas.create_text(bar_start_x + 12, y + 52, text=f"{prog_start:%H:%M} — {prog_stop:%H:%M}",
                                   fill=C.accent_text, font=("Consolas", 9), anchor="w", tags=tag)
            canvas.tag_bind(tag, "<Button-1>", lambda e, p=p: self.programme_menu(e, channel, p, redraw))
            canvas.tag_bind(tag, "<Enter>", lambda e: canvas.configure(cursor="hand2"))
            canvas.tag_bind(tag, "<Leave>", lambda e: canvas.configure(cursor=""))
        canvas.xview_moveto(left)

    # ---------- record a programme from the guide ----------
    def programme_recording(self, channel, programme):
        """The schedule that records this programme (it covers its listed times), or the series
        recording rule ({channel, title, ...}, marked "rule": True) that records it, or None."""
        sched = covering_schedule(self.schedules, channel["name"],
                                  programme.start.astimezone().replace(tzinfo=None),
                                  programme.stop.astimezone().replace(tzinfo=None))
        if sched is not None:
            return sched
        rule = series_recordings.find_rule(series_recordings.load_rules(), channel["name"], programme.title)
        return dict(rule, rule=True) if rule else None

    def programme_menu(self, event, channel, programme, redraw, archived=False, watch=False):
        """Pop-up menu at the click: watch an archived programme again (catch-up), watch the
        running one from its start, record the programme, or cancel its recording, and a
        reminder for a programme still to come. watch: offer ▶ Watch for a running programme
        (the guide search; the guide pages belong to the channel already playing)."""
        menu = tk.Menu(self, tearoff=0, bg=C.panel, fg=C.text, activebackground=C.accent,
                       activeforeground=C.accent_text, font=("Segoe UI", 11))
        times = f"{local_hm(programme.start)}–{local_hm(programme.stop)}"
        now = datetime.now(timezone.utc)
        if archived:
            menu.add_command(label="▶  " + T("Watch \"{title}\" ({times})", title=programme.title, times=times),
                             command=lambda: self.play_catchup(channel, programme))
            self._popup(menu, event)
            return
        if watch and programme.start <= now < programme.stop:
            menu.add_command(label="▶  " + T("Watch {channel}", channel=channel["name"]),
                             command=lambda: self.play_live(channel))
            if not ARCHIVE.archive_days(channel):
                menu.add_separator()
        if ARCHIVE.archive_days(channel) and programme.start <= now < programme.stop:
            menu.add_command(label="⏮  " + T("Watch \"{title}\" from the start", title=programme.title),
                             command=lambda: self.play_catchup(channel, programme))
            menu.add_separator()
        existing = self.programme_recording(channel, programme)
        if existing is None:
            menu.add_command(label="⏺  " + T("Record \"{title}\" ({times})", title=programme.title, times=times),
                             command=lambda: (self.record_programme(channel, programme), redraw()))
        if existing is None or (existing.get("title") and not existing.get("rule")):
            if programme.stop > now:
                menu.add_command(label="⏺⏺  " + T("Record all episodes of \"{title}\"", title=programme.title),
                                 command=lambda: (self.record_series(channel, programme), redraw()))
        if existing is None:
            pass
        elif existing.get("rule"):
            menu.add_command(label="✕  " + T("Stop recording all episodes of \"{title}\"", title=existing["title"]),
                             command=lambda: (self.stop_series(existing), redraw()))
        elif existing.get("title"):
            menu.add_command(label="✕  " + T("Cancel the recording of \"{title}\"", title=existing["title"]),
                             command=lambda: (self.cancel_schedule(existing), redraw()))
        else:                                   # covered by a schedule made in the scheduler
            menu.add_command(label="⏺  " + T("Already recorded by a scheduled recording"), state="disabled")
        if programme.start > now:
            menu.add_separator()
            if reminders.find(reminders.load(), channel["name"], programme.start):
                menu.add_command(label="🔕  " + T("Cancel the reminder"),
                                 command=lambda: (reminders.remove(channel["name"], programme.start), redraw()))
            else:
                menu.add_command(label="🔔  " + T("Remind me 5 minutes before it starts"),
                                 command=lambda: (self.remind_programme(channel, programme), redraw()))
        self._popup(menu, event)

    # ---------- reminders (reminders.py) ----------
    def remind_programme(self, channel, programme):
        reminders.add(channel["name"], programme.title, programme.start, programme.stop)
        start = programme.start.astimezone()
        self.show_auto_message("🔔 " + T("Reminder"),
                               T("You get a reminder 5 minutes before \"{title}\" starts ({day}, {time}).",
                                 title=programme.title, day=format_date(start, "day"), time=local_hm(programme.start)),
                               duration_ms=3500)

    def show_reminder(self, reminder):
        """A reminder came due (ReminderWatcher, through main()): ask to switch to the channel."""
        from choice_dialog import ChoiceDialog
        start = reminders.start_of(reminder)
        now = datetime.now(timezone.utc)
        when = (T("starts at {time}", time=local_hm(start)) if start > now
                else T("started at {time}", time=local_hm(start)))
        ChoiceDialog(self, "🔔 " + T("Reminder"), f"{reminder['title']}\n{reminder['channel']}  ·  {when}",
                     [("▶ " + T("Watch"), lambda: self.watch_reminder(reminder)), (T("Close"), lambda: None)])

    def watch_reminder(self, reminder):
        from recording_scheduler import find_stream_url
        url = find_stream_url(reminder["channel"])
        if not url:
            self.show_auto_message("🔔 " + T("Reminder"),
                                   T("\"{name}\" is no longer in the playlist.", name=reminder["channel"]))
            return
        self.play_live({"name": reminder["channel"], "url": url, "group": ""})

    def play_live(self, channel):
        """Play a live channel or station from anywhere (guide search, a reminder): in the list
        already shown, or after switching to Live / Radio."""
        self.pages.close_all()
        kind = "Radio" if channel_is_radio(channel) else "Live"
        self._remote_open(kind, {"kind": kind, "key": channel["url"], "name": channel["name"]})

    # ---------- searching the guide (guide_search.py) ----------
    def _guide_channel_allowed(self, channel):
        kind = "Radio" if channel_is_radio(channel) else "Live"
        return not PREFS.is_hidden(kind, channel) and not LOCK.is_locked(channel, kind)

    def open_guide_search(self, query=""):
        from tkinter import ttk
        page = self.pages.open()
        page.help_topic = "guide"
        page.title("🔎 " + T("Search the guide"))
        page.geometry("900x700")
        if self.guide_only:                     # opened from the start screen: Back returns there
            page.protocol("WM_DELETE_WINDOW", self.go_home)
        entry = ctk.CTkEntry(page, height=38, font=ctk.CTkFont(size=14),
                             placeholder_text=T("A programme title, e.g. football or the name of a series"))
        entry.pack(fill="x", padx=15, pady=(12, 4))
        status = ctk.CTkLabel(page, text="", text_color=C.text_muted, anchor="w")
        status.pack(fill="x", padx=17)

        style = ttk.Style(page)
        style.theme_use("clam")
        style.configure("Guide.Treeview", background=C.panel, fieldbackground=C.panel, foreground=C.text,
                        rowheight=30, font=("Segoe UI", 11), borderwidth=0)
        style.map("Guide.Treeview", background=[("selected", C.accent)], foreground=[("selected", C.accent_text)])
        style.configure("Guide.Treeview.Heading", background=C.button, foreground=C.text,
                        font=("Segoe UI", 10, "bold"), relief="flat", borderwidth=0)
        style.map("Guide.Treeview.Heading", background=[("active", C.button_hover)])
        style.layout("Guide.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        box = tk.Frame(page, bg=C.panel, highlightthickness=1, highlightbackground=C.border)
        box.pack(fill="both", expand=True, padx=15, pady=(4, 15))
        columns = (("when", T("When"), 230), ("mark", "", 44), ("title", T("Programme"), 360),
                   ("channel", T("Channel"), 230))
        tree = ttk.Treeview(box, columns=[c[0] for c in columns], show="headings", style="Guide.Treeview",
                            selectmode="browse")
        for key, heading, width in columns:
            tree.heading(key, text=heading, anchor="w")
            tree.column(key, width=width, anchor="center" if key == "mark" else "w", stretch=key == "title")
        tree.tag_configure("now", foreground=C.highlight)
        scrollbar = ctk.CTkScrollbar(box, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        tree.pack(fill="both", expand=True)
        hits = []
        job = {"id": None}

        def run():
            job["id"] = None
            if not tree.winfo_exists():
                return
            query = entry.get().strip()
            selected = tree.selection()
            tree.delete(*tree.get_children())
            hits.clear()
            if GUIDE.state != "ready":
                status.configure(text=T("The guide is still loading…"))
                job["id"] = self.safe_after(2000, run)
                return
            if not SEARCH.ready:
                status.configure(text=T("Preparing the search…"))
                SEARCH.prepare_async(lambda: self.safe_after(0, run))
                return
            if not query:
                status.configure(text=T("Type a title: the guide of your channels for the next days is searched."))
                return
            hits.extend(SEARCH.search(query, allowed=self._guide_channel_allowed, favourites=self.favorites))
            now = datetime.now(timezone.utc)
            reminded = reminders.load()
            for i, (p, ch) in enumerate(hits):
                running = p.start <= now < p.stop
                when = (f"{T('Now')}  ({local_hm(p.start)}–{local_hm(p.stop)})" if running
                        else f"{format_date(p.start.astimezone(), 'day')}  {local_hm(p.start)}")
                mark = ("⏺" if self.programme_recording(ch, p)
                        else "🔔" if reminders.find(reminded, ch["name"], p.start) else "")
                tree.insert("", "end", iid=str(i), values=(when, mark, p.title, ch["name"]),
                            tags=("now",) if running else ())
            if not hits:
                status.configure(text=T("Nothing found for \"{query}\".", query=query))
            elif len(hits) == guide_search.LIMIT:
                status.configure(text=T("The first {count} programmes: type more words to narrow it down.",
                                        count=len(hits)))
            else:
                status.configure(text=(T("1 programme") if len(hits) == 1
                                       else T("{count} programmes", count=len(hits)))
                                 + "   ·   " + T("Double-click or right-click a programme to watch, record or be reminded"))
            if selected and tree.exists(selected[0]):
                tree.selection_set(selected[0])
                tree.see(selected[0])

        def typed(event=None):
            if job["id"]:
                self.after_cancel(job["id"])
            job["id"] = self.safe_after(300, run)

        def menu_for(row, event):
            if row and row.isdigit() and int(row) < len(hits):
                programme, channel = hits[int(row)]
                self.programme_menu(event, channel, programme, run, watch=True)

        def at_row(event):
            row = tree.identify_row(event.y)
            if row:
                tree.selection_set(row)
            menu_for(row, event)

        def keyboard_menu(event=None):
            selection = tree.selection()
            if not selection:
                return "break"
            x, y, _, height = tree.bbox(selection[0]) or (0, 0, 0, 0)
            spot = type("Spot", (), {"x_root": tree.winfo_rootx() + x + 60, "y_root": tree.winfo_rooty() + y + height})
            menu_for(selection[0], spot)
            return "break"

        def into_list(event=None):
            children = tree.get_children()
            if children:
                tree.focus_set()
                tree.selection_set(children[0])
                tree.focus(children[0])
            return "break"

        entry.bind("<KeyRelease>", lambda e: None if e.keysym in ("Down", "Up", "Return", "Escape") else typed())
        entry.bind("<Return>", lambda e: (run(), "break")[1])
        entry.bind("<Down>", into_list)
        tree.bind("<Double-Button-1>", at_row)
        tree.bind("<Button-3>", at_row)
        tree.bind("<Return>", keyboard_menu)
        if query:
            entry.insert(0, query)
        run()
        self.after(100, entry.focus_set)

    @staticmethod
    def _popup(menu, event):
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def play_catchup(self, channel, programme):
        """Play a programme from the provider's archive (catch-up.py), from its start."""
        try:
            item = ARCHIVE.play_channel(channel, programme)
        except Exception as e:
            self.show_auto_message("Error", T("Catch-up is not available: {error}", error=error_log.redact(e)))
            return
        self.pages.close_all()
        self._play_channel(item)

    def record_programme(self, channel, programme):
        schedule = programme_schedule(channel["name"], channel.get("url"), programme.title,
                                      programme.start, programme.stop)
        self.schedules.append(schedule)
        self.save_schedules()
        self.refresh_open_schedule_list()
        start = programme.start.astimezone()
        message = (f"⏺ {programme.title}\n{channel['name']}, {format_date(start, 'day')} "
                   f"{local_hm(programme.start)}–{local_hm(programme.stop)}")
        if programme.start <= datetime.now(timezone.utc):
            message += "\n" + T("Already running: recording starts within half a minute.")
        else:
            message += "\n" + T("Recorded from {before} min before until {after} min after.",
                                 before=GUIDE_MARGIN_BEFORE, after=GUIDE_MARGIN_AFTER)
        self.show_auto_message("Recording scheduled", message, duration_ms=4000)

    def record_series(self, channel, programme):
        """Record every broadcast of this programme's title on this channel (series_recordings)."""
        rule = series_recordings.add_rule(channel, programme.title)
        # a single recording of one of its episodes made earlier is now covered by the rule
        for sched in [s for s in self.schedules if s.get("channel") == channel["name"] and s.get("title")
                      and series_recordings.title_key(s["title"]) == series_recordings.title_key(rule["title"])
                      and not s.get("repeat")]:
            self.schedules.remove(sched)
        self.save_schedules()
        self.refresh_open_schedule_list()
        count = len(series_recordings.episodes(rule, GUIDE.programmes(channel), datetime.now(timezone.utc)))
        message = f"⏺⏺ {rule['title']}\n{channel['name']}\n" + T(
            "Every broadcast is recorded; {count} are in the guide now. New ones are added as the guide lists them.",
            count=count)
        self.show_auto_message("Series recording", message, duration_ms=5000)

    def stop_series(self, rule):
        series_recordings.remove_rule(rule["channel"], rule["title"])
        self.refresh_open_schedule_list()
        self.show_auto_message("Series recording", T("No longer recording \"{title}\".", title=rule["title"]))

    def cancel_schedule(self, schedule):
        if schedule in self.schedules:
            self.schedules.remove(schedule)
            self.save_schedules()
            self.refresh_open_schedule_list()
            self.show_auto_message("Deleted", T("Removed schedule for {channel}", channel=schedule["channel"]))

    def refresh_open_schedule_list(self):
        """Update the scheduler window's list if it is open."""
        listbox = getattr(self, "schedule_listbox", None)
        if listbox is not None and listbox.winfo_exists():
            self.refresh_schedule_list(None)
