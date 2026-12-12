import tkinter as tk
from tkinter import ttk
import datetime
import json
import queue
import re
import threading

from i18n import T, format_date, load_language
from global_search import INDEX, KINDS
import theme
from theme import C
from error_log import APP_VERSION
from watch_history import WatchHistory
from parental_lock import LOCK

FAVORITES_FILE = "favorites.json"

# Colours come from the active theme (theme.C): the tiles (C.panel) stand out against
# the C.window background.


class IPTVPlayerUI:
    def __init__(self, root, on_select=None, container=None, history=None):
        """on_select(choice) is called with "Live", "Movies", "Series", "Favorites",
        "Recordings", "Scheduling", "Settings" or "Exit" when a button is clicked.
        container: build the start screen in this frame of an existing window (the player's,
        so the app has one window); without it, `root` is set up as a window of its own.
        history: function returning the player's WatchHistory (for the Continue watching row,
        whose ✕ must change the player's copy); without it the file is read."""
        self.root = root
        self.get_history = history
        self.container = container or root
        self.on_select = on_select
        load_language()
        theme.load()
        if container is None:
            self.root.title("GloPaSaSe IPTV-Player")
            self.root.geometry("1280x720")
            self.root.configure(bg=C.window)
            self.root.minsize(1024, 600)
        
        # Fonts
        self.font_large = ("Segoe UI", 24, "bold")
        self.font_medium = ("Segoe UI", 14)
        self.font_small = ("Segoe UI", 11)
        self.font_tile = ("Segoe UI", 15, "bold")
        
        self.setup_ui()
        
    def setup_ui(self):
        main_frame = tk.Frame(self.container, bg=C.window)
        main_frame.pack(fill="both", expand=True, padx=30, pady=30)
        
        # === HEADER ===
        header = tk.Frame(main_frame, bg=C.window, height=110)
        header.pack(fill="x", pady=(0, 16))
        header.pack_propagate(False)
        
        # Logo (centered)
        logo_frame = tk.Frame(header, bg=C.window)
        logo_frame.place(relx=0.5, rely=0.5, anchor="center")
        
        self.logo_label = tk.Label(
            logo_frame,
            text="GloPaSaSe IPTV-Player",
            font=("Segoe UI", 32, "bold"),
            fg=C.highlight,
            bg=C.window
        )
        self.logo_label.pack()
        
        tk.Label(
            logo_frame,
            text=T("PREMIUM PLAYER"),
            font=("Segoe UI", 11),
            fg=C.text_faint,
            bg=C.window
        ).pack()
        
        # Settings button (top right)
        settings_btn = tk.Button(
            header,
            text="⚙️  " + T("Settings"),
            font=self.font_medium,
            fg=C.text_soft,
            bg=C.panel,
            activebackground=C.button,
            activeforeground=C.text,
            relief="flat",
            padx=25,
            pady=10,
            command=self.open_settings
        )
        settings_btn.place(relx=1.0, rely=0.5, anchor="e", x=-20)

        # Help button (left of Settings)
        header.update_idletasks()
        tk.Button(
            header,
            text="❓  " + T("Help"),
            font=self.font_medium,
            fg=C.text_soft,
            bg=C.panel,
            activebackground=C.button,
            activeforeground=C.text,
            relief="flat",
            padx=25,
            pady=10,
            command=self.show_help
        ).place(relx=1.0, rely=0.5, anchor="e", x=-40 - settings_btn.winfo_reqwidth())

        # Exit button (top left, mirrors Settings)
        tk.Button(
            header,
            text="⏻  " + T("Exit"),
            font=self.font_medium,
            fg=C.text_soft,
            bg=C.panel,
            activebackground="#8b1e1e",
            activeforeground="white",
            relief="flat",
            padx=25,
            pady=10,
            command=self.exit_app
        ).place(relx=0.0, rely=0.5, anchor="w", x=20)
        
        # === MAIN BUTTONS AREA ===
        # Fixed-size tiles, centered in the available space
        self.build_search(main_frame)

        buttons_area = tk.Frame(main_frame, bg=C.window)
        buttons_area.pack(fill="both", expand=True)
        self.buttons_area = buttons_area

        buttons_frame = tk.Frame(buttons_area, bg=C.window)
        buttons_frame.place(relx=0.5, rely=0.5, anchor="center")

        fav_count = len(self.load_favorites())
        rows = [
            # Row 1: content
            [
                (T("LIVE"), "📡", C.tile_accents[0], self.show_live),
                (T("MOVIES"), "🎥", C.tile_accents[1], self.show_movies),
                (T("SERIES"), "📺", C.tile_accents[2], self.show_series),
                (T("RADIO"), "📻", C.tile_accents[7], self.show_radio),
            ],
            # Row 2: personal
            [
                (T("FAVORITES ({count})", count=fav_count), "⭐", C.tile_accents[3], self.show_favorites),
                (T("RECORDINGS"), "📁", C.tile_accents[4], self.show_recordings),
                (T("DOWNLOADS"), "⬇", C.tile_accents[6], self.show_downloads),
                (T("SCHEDULING"), "🗓", C.tile_accents[5], self.show_scheduling),
            ],
        ]
        for tiles in rows:                   # each row centred on its own
            row_frame = tk.Frame(buttons_frame, bg=C.window)
            row_frame.pack()
            for col, (text, icon, accent, command) in enumerate(tiles):
                self.create_category_button(row_frame, col, 0, text, icon, accent, command)

        # Row 3: Continue watching (movies and episodes left off; hidden when there are none)
        self.continue_frame = tk.Frame(buttons_frame, bg=C.window)
        self.continue_frame.pack(pady=(12, 0))
        self._poster_results = queue.Queue()
        self._poster_photos = {}
        self.root.after(0, self.refresh_continue)
        
        # === FOOTER ===
        footer = tk.Frame(main_frame, bg=C.window, height=60)
        footer.pack(fill="x", side="bottom", pady=(30, 0))
        footer.pack_propagate(False)
        
        # Left status
        # Left: subscription end date (fetched from the provider in the background)
        self.account_label = tk.Label(footer, text=T("Subscription: checking…"), fg=C.text_faint, bg=C.window,
                                      font=self.font_small)
        self.account_label.pack(side="left", padx=15)
        # The radio station still playing after Home, with ⏹ (show_playing_radio)
        self.radio_box = tk.Frame(footer, bg=C.window)
        self.radio_label = tk.Label(self.radio_box, text="", fg=C.text, bg=C.window, font=self.font_small)
        self.radio_label.pack(side="left")
        self.radio_stop = tk.Label(self.radio_box, text="⏹ " + T("Stop"), fg=C.accent, bg=C.window,
                                   font=self.font_small, cursor="hand2")
        self.radio_stop.pack(side="left", padx=(10, 0))
        self._account_result = None
        threading.Thread(target=self._fetch_account, daemon=True).start()
        self.root.after(200, self._show_account)
        
        # Right: Date & Time (dynamic)
        self.datetime_label = tk.Label(
            footer,
            text="",
            fg=C.clock,
            bg=C.window,
            font=self.font_small
        )
        self.datetime_label.pack(side="right", padx=15)

        # Center: Version
        self.version_label = tk.Label(footer, text="v" + APP_VERSION, fg=C.text_faint, bg=C.window,
                                      font=self.font_small)
        self.version_label.pack(side="left", expand=True)
        
        # Start the clock
        self.update_datetime()
        self.build_results(buttons_area)
    
    def show_playing_radio(self, text, on_stop=None):
        """Footer: the radio station still playing (text) with ⏹ calling on_stop; None hides it."""
        if not text:
            self.radio_box.pack_forget()
            return
        self.radio_label.configure(text=text)
        self.radio_stop.bind("<Button-1>", lambda e: on_stop and on_stop())
        self.radio_box.pack(side="left", padx=15, after=self.account_label)

    def show_update(self, version, on_click):
        """Footer: "⬆ Version x available" (update_check.py); version None puts back the version."""
        if version:
            self.version_label.configure(text=f"v{APP_VERSION}   ⬆ " + T("Version {version} available", version=version),
                                         fg=C.accent, cursor="hand2")
            self.version_label.bind("<Button-1>", lambda e: on_click())
        else:
            self.version_label.configure(text="v" + APP_VERSION, fg=C.text_faint, cursor="")
            self.version_label.unbind("<Button-1>")

    TILE_WIDTH = 200
    TILE_HEIGHT = 130

    def create_category_button(self, parent, col, row, text, icon, accent_color, command):
        frame = tk.Frame(parent, bg=C.panel, relief="flat", bd=0,
                         highlightthickness=1, highlightbackground=C.border,
                         width=self.TILE_WIDTH, height=self.TILE_HEIGHT)
        frame.grid(row=row, column=col, padx=10, pady=10)
        frame.pack_propagate(False)  # keep the tile at a fixed size

        # Accent strip first so the button fills the remaining space above it
        tk.Frame(frame, bg=accent_color, height=4).pack(fill="x", side="bottom")

        btn = tk.Button(
            frame,
            text=f"{icon}\n{text}",
            font=self.font_tile,
            fg=C.text,
            bg=C.panel,
            activebackground=accent_color,
            activeforeground="white",
            relief="flat",
            bd=0,
            cursor="hand2",
            command=command
        )
        btn.pack(fill="both", expand=True, padx=2, pady=(2, 0))

        btn.bind("<Enter>", lambda e: btn.config(bg=C.button, fg=accent_color))
        btn.bind("<Leave>", lambda e: btn.config(bg=C.panel, fg=C.text))

        return frame

    # ---------- search everything at once (global_search.py) ----------
    KIND_ICONS = {"Live": "📡", "Radio": "📻", "Movies": "🎥", "Series": "📺"}
    KIND_TITLES = {"Live": "LIVE", "Radio": "RADIO", "Movies": "MOVIES", "Series": "SERIES"}

    def build_search(self, parent):
        """Search box under the title; results replace the tiles while it holds text."""
        row = tk.Frame(parent, bg=C.window)
        row.pack(fill="x", pady=(0, 18))
        box = tk.Frame(row, bg=C.panel, highlightthickness=1, highlightbackground=C.border,
                       highlightcolor=C.highlight)
        box.pack(anchor="center")
        tk.Label(box, text="🔍", bg=C.panel, fg=C.text_muted, font=("Segoe UI", 14)).pack(side="left", padx=(12, 4))
        self.search_var = tk.StringVar()
        self.search_entry = tk.Entry(box, textvariable=self.search_var, width=46, font=("Segoe UI", 15),
                                     bg=C.panel, fg=C.text, insertbackground=C.text, relief="flat", bd=0)
        self.search_entry.pack(side="left", ipady=9, padx=(0, 6))
        self.search_hint = tk.Label(box, text=T("Search channels, movies and series…"), bg=C.panel,
                                    fg=C.text_faint, font=("Segoe UI", 15), cursor="xterm")
        self.search_hint.place(in_=self.search_entry, x=1, rely=0.5, anchor="w")
        self.search_hint.bind("<Button-1>", lambda e: self.search_entry.focus_set())
        self.clear_button = tk.Label(box, text="✕", bg=C.panel, fg=C.text_muted, font=("Segoe UI", 13),
                                     cursor="hand2")
        self.clear_button.pack(side="left", padx=(0, 12))
        self.clear_button.bind("<Button-1>", lambda e: self.clear_search())
        self.search_var.trace_add("write", lambda *a: self._schedule_search())
        self.search_entry.bind("<Down>", lambda e: self._move_into_results(1))
        self.search_entry.bind("<Return>", lambda e: self._open_result(self._first_result()))
        self.search_entry.bind("<Escape>", lambda e: self.clear_search())
        self._search_job = None
        self.result_items = []
        self.root.after(100, self.search_entry.focus_set)   # just start typing
        INDEX.load_async()                                   # ~1 s; instant once built

    def build_results(self, parent):
        self.results_frame = tk.Frame(parent, bg=C.panel, highlightthickness=1, highlightbackground=C.border)
        self.results_list = tk.Listbox(self.results_frame, bg=C.panel, fg=C.text, font=("Segoe UI", 13),
                                       selectbackground=C.accent, selectforeground=C.accent_text,
                                       relief="flat", bd=0, activestyle="none", highlightthickness=0)
        style = ttk.Style(self.root)
        style.theme_use("clam")              # the ttk theme whose scrollbar colours can be set
        style.configure("Search.Vertical.TScrollbar", background=C.button, troughcolor=C.panel,
                        bordercolor=C.panel, arrowcolor=C.text_muted, lightcolor=C.button, darkcolor=C.button)
        style.map("Search.Vertical.TScrollbar", background=[("active", C.button_hover)])
        scrollbar = ttk.Scrollbar(self.results_frame, command=self.results_list.yview,
                                  style="Search.Vertical.TScrollbar")
        self.results_list.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.results_list.pack(fill="both", expand=True, padx=8, pady=8)
        self.results_list.bind("<Double-Button-1>", lambda e: self._open_result(self._selected_result()))
        self.results_list.bind("<Return>", lambda e: self._open_result(self._selected_result()))
        self.results_list.bind("<Escape>", lambda e: (self.search_entry.focus_set(), "break")[1])
        self.results_list.bind("<Up>", lambda e: self._step(-1))
        self.results_list.bind("<Down>", lambda e: self._step(1))
        self.results_list.bind("<<ListboxSelect>>", lambda e: self._skip_headers())

    def clear_search(self):
        self.search_var.set("")
        self.search_entry.focus_set()

    def _schedule_search(self):
        text = self.search_var.get()
        if text:
            self.search_hint.place_forget()
        else:
            self.search_hint.place(in_=self.search_entry, x=1, rely=0.5, anchor="w")
        if self._search_job:
            self.root.after_cancel(self._search_job)
        self._search_job = self.root.after(150, self._run_search)

    def _run_search(self):
        self._search_job = None
        query = self.search_var.get().strip()
        if not query:
            self.results_frame.place_forget()
            return
        self.results_frame.place(relx=0.5, y=0, relwidth=0.8, relheight=1.0, anchor="n")
        self.results_frame.lift()
        lb = self.results_list
        lb.delete(0, tk.END)
        self.result_items = []
        if INDEX.state != "ready":
            INDEX.load_async()
            self._add_row("   " + T("Preparing the search…"), None, C.text_muted)
            self._search_job = self.root.after(300, self._run_search)
            return
        results = INDEX.search(query, allowed=LOCK.allows_entry if LOCK.active else None)
        if not any(total for _, total in results.values()):
            self._add_row("   " + T("Nothing found for \"{query}\".", query=query), None, C.text_muted)
            self._add_guide_row(query)
            return
        for kind in KINDS:
            shown, total = results[kind]
            if not total:
                continue
            if self.result_items:
                self._add_row("", None, C.text)
            self._add_row(f"{self.KIND_ICONS[kind]}  {T(self.KIND_TITLES[kind])}   ·   "
                          + (T("1 result") if total == 1 else T("{count} results", count=total)),
                          None, C.highlight)
            for entry in shown:
                extra = entry["group"]
                if kind == "Series":
                    extra = (T("1 episode") if entry["episodes"] == 1
                             else T("{count} episodes", count=entry["episodes"])) + "   ·   " + extra
                self._add_row(f"      {entry['name']}" + (f"      —  {extra}" if extra else ""), entry, C.text)
            if total > len(shown):
                self._add_row("      " + T("… {count} more: type more words to narrow it down",
                                         count=total - len(shown)), None, C.text_faint)
        self._add_guide_row(query)

    def _add_guide_row(self, query):
        """Last row: the same words in the programme guide (player_epg.open_guide_search)."""
        self._add_row("", None, C.text)
        self._add_row("🔎  " + T("Search the programme guide for \"{query}\"", query=query),
                      {"guide": query}, C.highlight)

    def _add_row(self, text, entry, colour):
        lb = self.results_list
        lb.insert(tk.END, text)
        index = lb.size() - 1
        if entry is None:      # headers and notes: not selectable-looking
            lb.itemconfigure(index, fg=colour, selectbackground=C.panel, selectforeground=colour)
        self.result_items.append(entry)

    def _first_result(self):
        return next((e for e in self.result_items if e), None)

    def _selected_result(self):
        selection = self.results_list.curselection()
        return self.result_items[selection[0]] if selection else None

    def _select_row(self, index):
        lb = self.results_list
        lb.selection_clear(0, tk.END)
        lb.selection_set(index)
        lb.activate(index)
        lb.see(index)

    def _move_into_results(self, step):
        first = next((i for i, e in enumerate(self.result_items) if e), None)
        if first is not None:
            self.results_list.focus_set()
            self._select_row(first)
        return "break"

    def _step(self, step):
        selection = self.results_list.curselection()
        i = selection[0] if selection else -1
        j = i + step
        while 0 <= j < len(self.result_items) and self.result_items[j] is None:
            j += step
        if 0 <= j < len(self.result_items):
            self._select_row(j)
        elif step < 0:                       # above the first result: back to the box
            self.results_list.selection_clear(0, tk.END)
            self.search_entry.focus_set()
        return "break"

    def _skip_headers(self):
        selection = self.results_list.curselection()
        if selection and self.result_items[selection[0]] is None:
            self.results_list.selection_clear(0, tk.END)

    def _open_result(self, entry):
        if entry and "guide" in entry:
            self._select(entry)
        elif entry:
            self._select({"search": entry})
        return "break"

    def load_favorites(self):
        try:
            with open(FAVORITES_FILE, "r", encoding="utf-8") as f:
                return json.load(f).get("favorites", [])
        except (OSError, ValueError):
            return []
    
    def _fetch_account(self):
        try:
            from playlist_updater import fetch_account_info, subscription_text
            self._account_result = subscription_text(fetch_account_info())
        except Exception as e:
            self._account_result = (T("Subscription: unknown ({error})", error=type(e).__name__), C.text_faint)

    def _show_account(self):
        """Poll for the background result (Tk must only be touched from this thread)."""
        if self._account_result is None:
            self.root.after(200, self._show_account)
            return
        text, colour = self._account_result
        try:
            self.account_label.configure(text=text, fg=colour)
        except tk.TclError:
            pass

    def update_datetime(self):
        now = datetime.datetime.now()
        date_str = format_date(now, "long")
        time_str = now.strftime("%H:%M:%S")
        self.datetime_label.config(text=f"{date_str}   |   {time_str}")
        # Update every second
        self.root.after(1000, self.update_datetime)
    
    # ---------- Continue watching (watch_history.py) ----------
    CARD_POSTER = (64, 96)
    CARDS = 4
    EPISODE_RE = re.compile(r"\b[Ss](\d{1,2})\s*[Ee](\d{1,3})\b")

    def _history(self):
        history = self.get_history() if self.get_history else None
        return history if history is not None else WatchHistory()

    def refresh_continue(self):
        """(Re)build the Continue watching row from the watch history (also when Home shows
        the start screen again)."""
        frame = self.continue_frame
        for child in frame.winfo_children():
            child.destroy()
        try:
            items = [item for item in self._history().continue_watching(self.CARDS * 3)
                     if not LOCK.is_locked({"group": item.get("group")}, item["kind"])][:self.CARDS]
        except Exception:
            items = []
        if not items:
            return
        tk.Label(frame, text="▶  " + T("Continue watching"), font=("Segoe UI", 13, "bold"),
                 fg=C.text_soft, bg=C.window).pack(anchor="w", padx=12, pady=(0, 4))
        cards = tk.Frame(frame, bg=C.window)
        cards.pack()
        for col, item in enumerate(items):
            self._make_card(cards, col, item)
        self.root.after(100, self._poll_posters)

    def _card_texts(self, item):
        """(title, subtitle, fraction played or None) of a Continue watching card."""
        from poster_grid import display_title
        name = item.get("name", "")
        match = self.EPISODE_RE.search(name) if item["kind"] == "Series" else None
        if item["kind"] == "Series":
            episode = f"S{int(match.group(1)):02d} E{int(match.group(2)):02d}" if match else ""
            # entries saved before 1.5 have no series title: the name before "S01 E03"
            title = display_title(item.get("series") or (name[:match.start()] if match else name).strip(" -"))
        else:
            title, episode = display_title(name), ""
        if item.get("up_next"):
            detail = T("Next episode")
            fraction = None
        else:
            minutes = max(1, round(item.get("left", 0) / 60000)) if item.get("left") else 0
            detail = T("{minutes} min left", minutes=minutes) if minutes else T("Continue")
            length = item.get("length") or 0
            fraction = min(1.0, item.get("position", 0) / length) if length else None
        return title, "  ·  ".join(x for x in (episode, detail) if x), fraction

    def _make_card(self, parent, col, item):
        title, subtitle, fraction = self._card_texts(item)
        card = tk.Frame(parent, bg=C.panel, highlightthickness=1, highlightbackground=C.border,
                        width=290, height=112, cursor="hand2")
        card.grid(row=0, column=col, padx=8, pady=4)
        card.pack_propagate(False)
        width, height = self.CARD_POSTER
        poster = tk.Label(card, bg=C.button, bd=0, text="📺" if item["kind"] == "Series" else "🎥",
                          font=("Segoe UI", 20), fg=C.text_faint)          # until the poster loads
        poster.place(x=8, y=8, width=width, height=height)
        text = tk.Frame(card, bg=C.panel)
        text.place(x=width + 18, y=10, width=290 - width - 40)
        tk.Label(text, text=title, font=("Segoe UI", 11, "bold"), fg=C.text, bg=C.panel, anchor="w",
                 justify="left", wraplength=290 - width - 44).pack(anchor="w")
        tk.Label(text, text=subtitle, font=("Segoe UI", 10), fg=C.text_muted, bg=C.panel,
                 anchor="w").pack(anchor="w", pady=(2, 0))
        if fraction is not None:
            bar = tk.Canvas(card, height=4, bg=C.button, highlightthickness=0, bd=0)
            bar.place(x=width + 18, y=96, width=290 - width - 34)
            bar.update_idletasks()
            bar.create_rectangle(0, 0, int((290 - width - 34) * fraction), 4, fill=C.highlight, width=0)
        close = tk.Label(card, text="✕", font=("Segoe UI", 10), fg=C.text_faint, bg=C.panel, cursor="hand2")
        close.place(relx=1.0, x=-6, y=4, anchor="ne")
        close.bind("<Button-1>", lambda e: (self._remove_continue(item), "break")[1])
        open_it = lambda e: self._select({"resume": item})
        for widget in [card, poster, text] + list(text.winfo_children()):
            widget.bind("<Button-1>", open_it)
            widget.bind("<Button-3>", lambda e: self._remove_continue(item))
            widget.bind("<Enter>", lambda e: card.configure(highlightbackground=C.highlight))
            widget.bind("<Leave>", lambda e: card.configure(highlightbackground=C.border))
        logo = item.get("logo")
        if logo:
            photo = self._poster_photos.get(logo)
            if photo:
                poster.configure(image=photo, text="")
            else:
                threading.Thread(target=self._load_poster, args=(logo, poster), daemon=True).start()

    def _remove_continue(self, item):
        history = self._history()
        history.dismiss(item["key"])
        history.save()
        self.refresh_continue()

    def _load_poster(self, url, label):
        from poster_grid import fetch_poster
        image = fetch_poster(url)
        if image is not None:
            image = image.resize(self.CARD_POSTER)
        self._poster_results.put((url, label, image))

    def _poll_posters(self):
        from PIL import ImageTk
        try:
            while True:
                url, label, image = self._poster_results.get_nowait()
                if image is None:
                    continue
                photo = self._poster_photos.get(url) or ImageTk.PhotoImage(image)
                self._poster_photos[url] = photo
                if label.winfo_exists():
                    label.configure(image=photo, text="")
        except queue.Empty:
            pass
        if self.continue_frame.winfo_exists() and self.continue_frame.winfo_children():
            self.root.after(150, self._poll_posters)

    def focus_search(self):
        """Back on the start screen: clear an old search and put the cursor in the box."""
        self.clear_search()
        self.root.after(100, self.search_entry.focus_set)

    def _select(self, choice):
        if self.on_select:
            self.on_select(choice)
            return True
        return False

    def exit_app(self):
        """Close the start screen without a choice: the app ends the same way as with ✕."""
        if not self._select("Exit"):
            self.root.destroy()

    def open_settings(self):
        if self._select("Settings"):
            return
        win = tk.Toplevel(self.root)
        win.title("Settings")
        win.geometry("700x500")
        win.configure(bg=C.window)
        tk.Label(win, text="Settings Panel\n(Your preferences, playback, providers, etc.)", 
                fg=C.text, bg=C.window, font=("Segoe UI", 18)).pack(pady=100)
    
    def show_live(self):
        self._select("Live")

    def show_radio(self):
        self._select("Radio")

    def show_movies(self):
        self._select("Movies")

    def show_series(self):
        self._select("Series")

    def show_favorites(self):
        self._select("Favorites")

    def show_recordings(self):
        self._select("Recordings")

    def show_help(self):
        self._select("Help")

    def show_downloads(self):
        self._select("Downloads")

    def show_scheduling(self):
        self._select("Scheduling")

if __name__ == "__main__":
    root = tk.Tk()
    app = IPTVPlayerUI(root)
    root.mainloop()