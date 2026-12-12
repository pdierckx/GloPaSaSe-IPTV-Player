"""Browsing: content types, the channel list and categories, favourites, the poster grid,
movie/series pages, the recordings library and opening search results.

Mixin of IPTVPlayer: methods use the player's attributes through self."""
import json
import os
import tkinter as tk
import customtkinter as ctk
from playlist_updater import classify
from theme import C
from choice_dialog import ChoiceDialog
from series_catalog import group_series, parse_episode
from i18n import T
from player_util import list_title, open_recordings_folder
import downloads as dl
from watch_history import item_key
from downloads_page import DownloadsPage
from parental_lock import LOCK
from radio import LIVE_KINDS, channel_is_radio
import channel_prefs
from channel_prefs import PREFS
from pages import Card

MY_LIST = "My list"          # category of saved movies/series (Live keeps "Favorites")
DOWNLOADED = "Downloaded"    # category of downloaded movies/episodes (downloads.py): watch offline
SPECIAL = ("All", "Favorites", MY_LIST, DOWNLOADED)


class BrowseMixin:
    """Part of IPTVPlayer (IPTV_Player.py), which mixes this class in."""

    # ====================== LOAD / SAVE ======================
    def load_favorites(self):
        if os.path.exists("favorites.json"):
            try:
                with open("favorites.json", "r", encoding="utf-8") as f:
                    self.favorite_order = channel_prefs.clean_order(json.load(f).get("favorites", []))
            except (OSError, ValueError, AttributeError):
                self.favorite_order = []
        else:
            self.favorite_order = []
        self.favorites = set(self.favorite_order)   # for `in`; favorite_order is the Favorites order

    def save_favorites(self):
        with open("favorites.json", "w", encoding="utf-8") as f:
            json.dump({"favorites": self.favorite_order}, f, ensure_ascii=False)

    def set_content_type(self, content_type):
        if getattr(self, "pages", None):
            self.pages.close_all()           # another section: leave the open pages
        if self.video_active and content_type != self.current_content_type:
            self.stop_playback()             # another type: stop what plays (a movie keeps its position)
        self.current_content_type = content_type
        self.open_recordings = False
        if hasattr(self, "poster_grid"):
            # Until the new .m3u has loaded, self.filtered_channels still holds the previous
            # type's list: show an empty grid now; filter_channels() fills it after loading.
            self.open_series = self.open_movie = None
            self.refresh_poster_grid(items=[])

        # The list's title names what it holds: Channels, Movies or Series
        if hasattr(self, "channel_list"):
            self.channel_list.title_label.configure(text=list_title(content_type))

        # Highlight the selected button and dim others
        for btn_type, btn in self.content_buttons.items():
            if btn_type == content_type:
                btn.configure(fg_color=C.accent, hover_color=C.accent_hover, text_color=C.accent_text)
            else:
                btn.configure(fg_color=C.inactive, hover_color=C.inactive_hover, text_color=C.text)

        # Based on the button pressed, load the appropriate M3U file
        m3u_file_mapping = {
            "Live": "Live.m3u",
            "Radio": "Live.m3u",                 # the radio stations of the live playlist (radio.py)
            "Movies": "Movies.m3u",
            "Series": "Series.m3u",
        }
        selected_m3u_file = m3u_file_mapping.get(content_type)

        if selected_m3u_file and os.path.exists(selected_m3u_file):
            self.load_local_file(selected_m3u_file)
        else:
            # Shown in the window instead of the console
            self.show_auto_message("Playlist missing",
                                   T("{file} does not exist yet.\nIt is downloaded automatically; "
                                     "try again in a few minutes.", file=selected_m3u_file))
            if self.scheduler_only:
                self.after(2500, self.go_home)  # nothing to schedule: back to the start screen

    def channel_matches_content_type(self, ch):
        url = ch.get("url", "").lower()
        if self.current_content_type == "Movies":
            return "movie" in url or "vod" in url          # Fixed: catches "movie" and "vod"
        elif self.current_content_type == "Series":
            return "series" in url
        live = "movie" not in url and "vod" not in url and "series" not in url
        if self.current_content_type == "Radio":
            return live and channel_is_radio(ch)
        return live and not channel_is_radio(ch)      # Live: TV only

    # ====================== PLAYBACK ======================
    def play_selected(self):
        item = self._selected_list_item()
        if item is None:
            return
        if self.current_content_type == "Movies":
            self.show_movie_page(item)      # details first; its page has the Play button
        elif self.current_content_type == "Series":
            self.show_series_page(item)     # the list holds series: open its page
        else:
            self._play_channel(item)

    def on_channel_selected(self, event=None):
        """Movies/Series: a click (or arrow key) in the channel list shows that movie's or
        series' page, as long as nothing is playing (a double-click also stops what plays)."""
        if self.current_content_type not in ("Movies", "Series") or self.video_active:
            return
        item = self._selected_list_item()
        if item is None:
            return
        if self.current_content_type == "Movies":
            self.show_movie_page(item)
        else:
            self.show_series_page(item)

    def _selected_list_item(self):
        """The channel (or, in Series mode, the series) of the selected channel-list row."""
        selection = self.channel_list.curselection()
        if not selection or selection[0] >= len(self.list_items):
            return None
        return self.list_items[selection[0]]

    def show_movie_page(self, movie):
        if LOCK.is_locked(movie):
            self.ask_pin(lambda: self.show_movie_page(movie))
            return
        self.open_movie = movie
        self._show_page()

    def show_series_page(self, series):
        if LOCK.is_locked(series, "Series"):
            self.ask_pin(lambda: self.show_series_page(series))
            return
        self.open_series = series
        self._show_page()

    def _show_page(self):
        if self.video_active:
            self.stop_playback()            # also shows the page (refresh_poster_grid)
        else:
            self.refresh_poster_grid()

    def _series_groups(self):
        """group_series(filtered_channels), computed once per channel list (265k episodes: ~1 s)."""
        channels = self.filtered_channels       # compare the list itself: ids get reused
        cached = self._series_groups_key
        if cached is None or cached[0] is not channels or cached[1] != len(channels):
            self._series_groups_cache = group_series(channels)
            self._series_groups_key = (channels, len(channels))
        return self._series_groups_cache

    def toggle_favorite(self):
        """⭐ in the bottom bar: a live channel goes to Favorites; a playing movie, or the series
        of a playing episode, goes to My list."""
        if not self.current_channel: return
        ch = self.current_channel
        kind = classify(ch.get("url", "")) if not ch.get("recording") else None
        if kind in ("Movies", "Series"):
            item = ch if kind == "Movies" else self._series_of(ch)
            if item is None:
                return
            added = self.my_list.toggle(item)
            self.show_auto_message("My list", T("Added to my list: {name}", name=item["name"]) if added
                                   else T("Removed from my list: {name}", name=item["name"]), duration_ms=2500)
            self.on_marks_changed()
            return
        self.set_favorite(ch["name"], ch["name"] not in self.favorites)

    def set_favorite(self, name, on):
        if on and name not in self.favorites:
            self.favorite_order.append(name)
        elif not on and name in self.favorites:
            self.favorite_order.remove(name)
        self.favorites = set(self.favorite_order)
        self.save_favorites()
        self.filter_channels()

    def _series_of(self, episode):
        """The series dict an episode belongs to (from the current list), or a minimal one."""
        title = parse_episode(episode)[0]
        if self.current_content_type == "Series":
            for series in self._series_groups():
                if series["name"] == title:
                    return series
        return {"name": title, "is_series": True}

    # ---------- watched marks and My list (movies and series) ----------
    def poster_badges(self, item):
        """Marks drawn on a poster (poster_grid.PosterGrid badges)."""
        if item.get("is_series"):
            watched, started, total = self.history.series_state(item["episodes"])
            progress = (watched + 0.5 * started) / total if (watched or started) and total else None
            done = self.downloads.done_keys()
            return {"watched": total > 0 and watched == total, "progress": progress, "in_list": item in self.my_list,
                    "downloaded": bool(done) and any(item_key(ep) in done for ep in item["episodes"])}
        state, fraction = self.history.state(item)
        return {"watched": state == "watched", "progress": fraction if state == "started" else None,
                "in_list": item in self.my_list, "downloaded": item_key(item) in self.downloads.done_keys()}

    def poster_menu(self, item, event):
        """Right-click on a poster: My list, and watched / unwatched."""
        menu = tk.Menu(self, tearoff=0, bg=C.panel, fg=C.text, activebackground=C.accent,
                       activeforeground=C.accent_text)
        menu.add_command(label=("★ " + T("Remove from my list")) if item in self.my_list else "☆ " + T("Add to my list"),
                         command=lambda: (self.my_list.toggle(item), self.on_marks_changed()))
        menu.add_command(label="⬇ " + (T("Download all episodes") if item.get("is_series") else T("Download")),
                         command=lambda: self.download_items(item["episodes"] if item.get("is_series") else [item]))
        if item.get("is_series"):
            episodes = item["episodes"]
            watched, started, total = self.history.series_state(episodes)
            if watched < total:
                menu.add_command(label="✓ " + T("Mark all episodes as watched"),
                                 command=lambda: self._set_watched(episodes, True))
            if watched or started:
                menu.add_command(label=T("Mark all episodes as unwatched"),
                                 command=lambda: self._set_watched(episodes, False))
        else:
            state, _ = self.history.state(item)
            if state != "watched":
                menu.add_command(label="✓ " + T("Mark as watched"), command=lambda: self._set_watched([item], True))
            if state:
                menu.add_command(label=T("Mark as unwatched"), command=lambda: self._set_watched([item], False))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _set_watched(self, items, watched):
        for ch in items:
            if watched:
                self.history.mark_finished(ch.get("url"), ch.get("name", ""))
            else:
                self.history.mark_unwatched(ch.get("url"))
        self.history.save()
        self.on_marks_changed()

    def on_marks_changed(self):
        """My list or a watched mark changed: update the list rows and the posters, keeping
        an open movie/series page open (it updates itself)."""
        if self.current_category in (MY_LIST, DOWNLOADED) and self.open_movie is None \
                and self.open_series is None and not self.video_active:
            self.filter_channels()           # an item may have left the list
            return
        self._fill_list_rows()
        if self._video_area_widget is self.poster_grid:
            self.poster_grid.refresh()

    def _list_label(self, item):
        """Channel-list row: ⭐ favourite / on My list, ✓ watched, ◐ started, then the name."""
        mode = self.current_content_type
        if mode in LIVE_KINDS or item.get("recording"):
            if self.current_category == "Favorites" and item["name"] in self._fav_numbers:
                return f"{self._fav_numbers[item['name']]:>3}   {item['name']}"
            return ("⭐ " if item["name"] in self.favorites else "") + item["name"]
        star = "⭐ " if item in self.my_list else ""
        if item.get("is_series"):
            watched, started, total = self.history.series_state(item["episodes"])
            mark = "✓ " if total and watched == total else "◐ " if watched or started else ""
        else:
            state, _ = self.history.state(item)
            mark = {"watched": "✓ ", "started": "◐ "}.get(state, "")
            if item_key(item) in self._downloaded_keys:
                mark += "⬇ "
        return star + mark + item["name"]

    def _fill_list_rows(self):
        """(Re)write the channel-list rows for self.list_items, keeping selection and scroll."""
        selection, top = self.channel_list.curselection(), self.channel_list.yview()[0]
        self.channel_list.delete(0, tk.END)
        self._downloaded_keys = self.downloads.done_keys()
        labels = [self._list_label(item) for item in self.list_items]
        # One insert call: inserting 265k rows one by one took ~35 s, in bulk ~4 s
        if labels:
            self.channel_list.insert(tk.END, *labels)
        for index in selection:
            if index < len(labels):
                self.channel_list.selection_set(index)
        self.channel_list.yview_moveto(top)

    def show_channels(self, channels):
        """A loaded playlist (m3u.parse, done on the loading thread) becomes the channel list."""
        self.channels = channels
        self.safe_after(0, self.update_channel_list_and_filter)

    def update_channel_list_and_filter(self):
        content_channels = [ch for ch in self.channels if self.channel_matches_content_type(ch)]
        groups = sorted(set(ch["group"] for ch in content_channels
                            if not PREFS.category_hidden(self.current_content_type, ch["group"])))
        # Live has Favorites (channel names); Movies and Series have My list (my_list.py)
        live = self.current_content_type in LIVE_KINDS
        saved = "Favorites" if live else MY_LIST
        if self.current_category in ("Favorites", MY_LIST):
            self.current_category = saved
        if self.current_category == DOWNLOADED and live:
            self.current_category = "All"
        if self.current_category not in SPECIAL and self.current_category not in groups:
            self.current_category = "All"    # a hidden (or vanished) category
        self.groups = ["All", saved] + ([DOWNLOADED] if not live else []) + groups
        self.refresh_category_buttons()
        self.filter_channels()
        if getattr(self, "open_scheduler_when_loaded", False) and self.channels:
            self.open_scheduler_when_loaded = False
            self.show_scheduler()
        item = getattr(self, "open_item_when_loaded", None)
        if item and self.channels and item["kind"] == self.current_content_type:
            self.open_item_when_loaded = None
            self.open_search_result(item)

    def open_search_result(self, item):
        """Show a search result from the start screen: play a live channel, open a movie's
        or a series' page. A Continue watching card ({..., "resume": True}) plays its item."""
        if item.get("resume"):
            self.resume_item(item)
            return
        play = item.get("play")                  # chosen on the remote page: start it too
        if item["kind"] == "Series":
            series = next((s for s in self._series_groups() if s["name"] == item["key"]), None)
            if series:
                self._select_list_item(series)
                self.show_series_page(series)
                if play:
                    episode = self.episode_to_continue(series)
                    self.play_vod(episode, self.history.resume_position(episode["url"]))
                return
        else:
            channel = next((ch for ch in self.filtered_channels if ch.get("url") == item["key"]), None)
            if channel is None and item["kind"] in LIVE_KINDS:   # e.g. a hidden channel (guide search)
                channel = next((ch for ch in self.channels if ch.get("url") == item["key"]
                                and self.channel_matches_content_type(ch)), None)
            if channel:
                self._select_list_item(channel)
                if item["kind"] in LIVE_KINDS:
                    self._play_channel(channel)
                else:
                    self.show_movie_page(channel)
                    if play:
                        self.play_vod(channel, self.history.resume_position(channel["url"]))
                return
        self.show_auto_message("Search", T("\"{name}\" is no longer in the playlist.", name=item["name"]),
                               duration_ms=3500)

    def episode_to_continue(self, series):
        """The episode of a series to play next: the one watched last if unfinished, the one
        after it if finished, else the first."""
        episodes = series["episodes"]
        latest, latest_time = None, -1
        for i, ep in enumerate(episodes):
            entry = self.history.get(ep["url"])
            if entry and entry.get("updated", 0) > latest_time:
                latest, latest_time = i, entry.get("updated", 0)
        if latest is None:
            return episodes[0]
        if self.history.is_finished(episodes[latest]["url"]) and latest + 1 < len(episodes):
            return episodes[latest + 1]
        return episodes[latest]

    def resume_item(self, item):
        """A start-screen Continue watching card: continue the movie or episode where it was left
        off (an up-next episode from its start), with its page under it."""
        key = item["key"]
        channel = next((ch for ch in self.channels if item_key(ch) == key), None)
        if channel is None:
            self.show_auto_message("Continue watching", T("\"{name}\" is no longer in the playlist.",
                                                          name=item.get("name", "")), duration_ms=3500)
            return
        if item["kind"] == "Series":
            series = self._series_of(channel)
            if series.get("episodes"):
                self._select_list_item(series)
                self.show_series_page(series)
        else:
            self._select_list_item(channel)
            self.show_movie_page(channel)
        self.play_vod(channel, self.history.resume_position(channel["url"]))

    def _select_list_item(self, item):
        """Select and show item (channel or series) in the channel list."""
        for i, listed in enumerate(self.list_items):
            if listed is item:
                self.channel_list.selection_clear(0, tk.END)
                self.channel_list.selection_set(i)
                self.channel_list.see(i)
                return

    @staticmethod
    def list_style():
        """Shared look of the Categories and Channels lists, in the active theme."""
        return dict(
            bg=C.panel, fg=C.text,
            selectbackground=C.accent, selectforeground=C.accent_text,
            font=("Segoe UI", 11),
            relief="flat", bd=0, activestyle="none", highlightthickness=0,
            exportselection=False,  # keep each list's selection when the other one is clicked
        )

    def create_list_panel(self, parent, title, width):
        """A titled, scrollable tk.Listbox in the shared list_style()."""
        title_label = ctk.CTkLabel(parent, text=title, font=ctk.CTkFont(size=15, weight="bold"))
        title_label.pack(anchor="w", pady=(0, 8))
        # Bordered box in the list colour, so the text gets some inner padding
        box = tk.Frame(parent, bg=C.panel, highlightthickness=1, highlightbackground=C.border)
        box.pack(fill="both", expand=True, pady=5)
        listbox = tk.Listbox(box, width=width, height=28, **self.list_style())
        scrollbar = ctk.CTkScrollbar(box, command=listbox.yview, fg_color=C.panel)
        listbox.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y", pady=4)
        listbox.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=4)
        listbox.title_label = title_label          # e.g. renamed per content type
        return listbox

    def refresh_category_buttons(self):
        """Fill the Categories list and highlight the current category."""
        self.category_list.delete(0, tk.END)
        locked = LOCK.locked_groups(self.current_content_type) if LOCK.enabled else set()
        for group in self.groups:
            name = T(group) if group in SPECIAL else group
            if group in locked:
                name = ("🔓 " if LOCK.unlocked else "🔒 ") + name
            self.category_list.insert(tk.END, name)
        if self.current_category in self.groups:
            index = self.groups.index(self.current_category)
            self.category_list.selection_set(index)
            self.category_list.see(index)

    def on_category_selected(self, event=None):
        selection = self.category_list.curselection()
        if selection:
            self.select_category(self.groups[selection[0]])

    def select_category(self, category):
        if LOCK.group_locked(self.current_content_type, category):
            def unlocked():
                self.refresh_category_buttons()             # 🔒 -> 🔓
                self.select_category(category)
            self.ask_pin(unlocked, on_cancel=self.refresh_category_buttons)
            return
        self.current_category = category
        self.filter_channels()

    # ---------- channel management (channel_prefs.py) ----------
    def channel_list_menu(self, event):
        """Right-click in the channel list (Live / Radio): favourite, its order, hide."""
        if self.current_content_type not in LIVE_KINDS:
            return
        index = self.channel_list.nearest(event.y)
        if not 0 <= index < len(self.list_items):
            return
        self.channel_list.selection_clear(0, tk.END)
        self.channel_list.selection_set(index)
        ch = self.list_items[index]
        name, group = ch["name"], ch.get("group", "")
        menu = tk.Menu(self, tearoff=0)
        if name in self.favorites:
            if self.current_category == "Favorites":
                for label, step in ((T("Move up"), -1), (T("Move down"), 1), (T("Move to the top"), None)):
                    menu.add_command(label=label, command=lambda s=step: self.move_favorite(name, s))
                menu.add_separator()
            menu.add_command(label="☆ " + T("Remove from favorites"), command=lambda: self.set_favorite(name, False))
        else:
            menu.add_command(label="⭐ " + T("Add to favorites"), command=lambda: self.set_favorite(name, True))
        menu.add_separator()
        menu.add_command(label="🚫 " + T("Hide this channel"), command=lambda: self.hide_channel(name))
        if group:
            menu.add_command(label="🚫 " + T("Hide the category \"{name}\"", name=group),
                             command=lambda: self.hide_category(group))
        menu.tk_popup(event.x_root, event.y_root)

    def category_list_menu(self, event):
        index = self.category_list.nearest(event.y)
        if not 0 <= index < len(self.groups) or self.groups[index] in SPECIAL:
            return
        group = self.groups[index]
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="🚫 " + T("Hide the category \"{name}\"", name=group),
                         command=lambda: self.hide_category(group))
        menu.tk_popup(event.x_root, event.y_root)

    def move_favorite(self, name, step):
        visible = set(self._fav_numbers)     # only this content type's favourites change places
        self.favorite_order = channel_prefs.move_among(self.favorite_order, name, step, visible)
        self.save_favorites()
        self.filter_channels()
        for i, item in enumerate(self.list_items):
            if item["name"] == name:
                self.channel_list.selection_set(i)
                self.channel_list.see(i)
                break

    def hide_channel(self, name):
        PREFS.set_channel_hidden(name)
        self.filter_channels()
        self.show_auto_message(T("Hidden"), T("\"{name}\" is hidden. Settings → Channel management shows it again.",
                                              name=name), duration_ms=3500)

    def hide_category(self, group):
        PREFS.set_category_hidden(self.current_content_type, group)
        self.update_channel_list_and_filter()
        self.show_auto_message(T("Hidden"), T("\"{name}\" is hidden. Settings → Channel management shows it again.",
                                              name=group), duration_ms=3500)

    # ---------- parental lock (parental_lock.py) ----------
    def ask_pin(self, on_ok, on_cancel=None, text=None):
        """Ask the parental-lock PIN; on_ok runs after a correct one (then everything is
        unlocked until Home). Requests while the card is open are queued on it."""
        card = getattr(self, "_pin_card", None)
        if card is not None and card.winfo_exists():
            card.waiting.append(on_ok)
            return
        card = self._pin_card = Card(self)
        card.waiting = [on_ok]
        card.title(T("Parental lock"))
        ctk.CTkLabel(card, text="🔒 " + T("Parental lock"), font=ctk.CTkFont(size=17, weight="bold")).pack(
            padx=28, pady=(18, 4))
        ctk.CTkLabel(card, text=text or T("This category is locked. Enter the PIN."), wraplength=320).pack(padx=28)
        pin = ctk.CTkEntry(card, show="•", width=160, justify="center", font=ctk.CTkFont(size=20))
        pin.pack(pady=10)
        message = ctk.CTkLabel(card, text="", text_color=C.error)
        message.pack()
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(pady=(6, 18))

        def close(cancelled):
            self._pin_card = None
            card.destroy()
            if cancelled and on_cancel:
                on_cancel()

        def check(event=None):
            if getattr(card, "blocked", False):
                return "break"
            if LOCK.unlock(pin.get().strip()):
                waiting = card.waiting
                close(False)
                self.refresh_category_buttons()
                for callback in waiting:
                    callback()
                return "break"
            pin.delete(0, tk.END)
            if LOCK.failures >= 5:              # slow down guessing
                card.blocked = True
                message.configure(text=T("Wrong PIN. Wait 30 seconds."))
                ok.configure(state="disabled")

                def free():
                    if card.winfo_exists():
                        card.blocked = False
                        LOCK.failures = 0
                        ok.configure(state="normal")
                        message.configure(text="")
                card.after(30000, free)
            else:
                message.configure(text=T("Wrong PIN."))
            return "break"

        ok = ctk.CTkButton(row, text=T("Unlock"), width=120, command=check)
        ok.pack(side="left", padx=6)
        ctk.CTkButton(row, text=T("Cancel"), width=120, fg_color=C.button, hover_color=C.button_hover,
                      text_color=C.text, command=lambda: close(True)).pack(side="left", padx=6)
        pin.bind("<Return>", check)
        card.bind("<Return>", check)
        card.protocol("WM_DELETE_WINDOW", lambda: close(True))
        card.bind("<Escape>", lambda e: close(True))
        card.after(80, pin.focus_set)

    def filter_channels(self):
        term = self.search_entry.get().lower().strip()
        cat = self.current_category
        mode = self.current_content_type
        self.filtered_channels = []
        on_list = None
        if cat == MY_LIST and mode == "Series":
            on_list = lambda ch: self.my_list.has_series(parse_episode(ch)[0])
        elif cat == MY_LIST:
            on_list = lambda ch: ch in self.my_list
        elif cat == DOWNLOADED:
            done = self.downloads.done_keys()
            on_list = lambda ch: item_key(ch) in done

        for ch in self.channels:
            if not self.channel_matches_content_type(ch):
                continue
            if cat == "Favorites" and ch["name"] not in self.favorites:
                continue
            if cat != "Favorites" and PREFS.is_hidden(mode, ch):
                continue                     # channel management: hidden category or channel
            if on_list is not None and not on_list(ch):
                continue
            if cat not in SPECIAL and ch["group"] != cat:
                continue
            if cat in SPECIAL and LOCK.group_locked(mode, ch["group"]):
                continue                     # parental lock: only in its own (PIN) category
            if term and term not in ch["name"].lower():
                continue

            self.filtered_channels.append(ch)
        self._fav_numbers = {}
        if mode in LIVE_KINDS:               # favourites: their own order, numbered (number keys)
            position = {name: i for i, name in enumerate(self.favorite_order)}
            names = sorted({ch["name"] for ch in self.channels
                            if ch["name"] in position and self.channel_matches_content_type(ch)},
                           key=position.get)
            self._fav_numbers = {name: i + 1 for i, name in enumerate(names)}
            if cat == "Favorites":
                self.filtered_channels.sort(key=lambda ch: position.get(ch["name"], 0))
        if cat == MY_LIST and mode == "Movies":
            self.filtered_channels.sort(key=self.my_list.order)          # last added first
        elif cat == DOWNLOADED:                                           # last downloaded first
            added = {job["key"]: job.get("added", 0) for job in self.downloads.jobs}
            self.filtered_channels.sort(key=lambda ch: -added.get(item_key(ch), 0))
        if mode == "Series":
            # One row per series (265k episodes -> ~9k series); the series page lists the episodes
            self.list_items = self._series_groups()
            if cat == MY_LIST:
                self.list_items = sorted(self.list_items, key=self.my_list.order)
        else:
            self.list_items = self.filtered_channels
        self._fill_list_rows()
        self.channel_list.selection_clear(0, tk.END)
        self.channel_list.yview_moveto(0)
        self.open_series = self.open_movie = None    # a new category/search goes back to the grid
        self.refresh_poster_grid()

    # ---------- video area: video, poster grid (Movies/Series) or a series page ----------
    def refresh_poster_grid(self, items=None):
        """Show what belongs in the video area. While nothing plays: Movies -> movie posters,
        or the opened movie's page; Series -> one poster per series, or the opened series' page;
        otherwise the video."""
        mode = self.current_content_type
        if not self.video_active and self.open_recordings:
            self._set_video_area(self.recordings_view)
            self.recordings_view.show(playing_path=self.last_played_url)
            return
        if self.video_active or mode not in ("Movies", "Series"):
            self.show_video_area()
            return
        if mode == "Series" and self.open_series is not None:
            self._set_video_area(self.series_view)
            self.series_view.show(self.open_series, playing_url=self.last_played_url)
            return
        if mode == "Movies" and self.open_movie is not None:
            self._set_video_area(self.movie_view)
            self.movie_view.show(self.open_movie, last_played=self.open_movie.get("url") == self.last_played_url)
            return
        self._set_video_area(self.poster_grid)
        source = self.filtered_channels if items is None else items
        if mode == "Series":
            series = self._series_groups() if items is None else group_series(source)
            if items is None and self.current_category == MY_LIST:
                series = self.list_items                                  # sorted: last added first
            self.poster_grid.show(series, noun="series")
        else:
            self.poster_grid.show(source, noun="movies")

    def show_video_area(self):
        self._set_video_area(self.video_label)
        self._place_video_label()            # video_active may have changed: full or mini

    def _set_video_area(self, widget):
        """Pack exactly one of video_label / poster_grid / series_view / movie_view in the video area."""
        if self._video_area_widget is widget:
            return
        for other in (self.video_label, self.poster_grid, self.series_view, self.movie_view, self.recordings_view):
            if other is not widget:
                other.pack_forget()
        self._video_area_widget = widget
        if widget is not self.video_label:
            widget.pack(fill="both", expand=True)
        self._place_video_label()
        if widget is self.video_label:
            self.update_idletasks()     # map the label before VLC gets its window handle

    def _place_video_label(self):
        """The video fills the video area, or, while a page is open (pages.py), plays on as a
        mini video in the bottom-right corner over it (a click on it closes the pages)."""
        label = self.video_label
        pages_open = getattr(self, "pages", None) is not None and self.pages.active
        mini = (pages_open and self.video_active and self._video_area_widget is label
                and not self.is_fullscreen)
        if mini:
            if label.winfo_manager() != "place":
                label.pack_forget()
                self.playback_overlay.hide()
                self.channel_banner.hide()
            self._size_mini_video()
            label.lift()
        else:
            if label.winfo_manager() == "place":
                tk.Place.place_forget(label)
            if self._video_area_widget is label and label.winfo_manager() != "pack":
                label.pack(in_=self.player_frame, fill="both", expand=True)
            if pages_open and self._mini_video:
                label.lower(self.pages.pages[0])    # was lifted as mini video: back under the pages
        self._mini_video = mini

    MINI_VIDEO_SHARE = 0.34                  # of the content area's width (16:9, 480–960 px)

    def _size_mini_video(self, event=None):
        """Place the mini video at its size for the current window width (again on resizing)."""
        if not self._mini_video and event is not None:
            return
        width = min(960, max(480, int(self.main_container.winfo_width() * self.MINI_VIDEO_SHARE)))
        tk.Place.place_configure(self.video_label, in_=self.main_container, relx=1, rely=1, anchor="se",
                                 x=-24, y=-24, width=width, height=width * 9 // 16)
        if not getattr(self, "_mini_resize_bound", False):
            self._mini_resize_bound = True
            self.main_container.bind("<Configure>", self._size_mini_video, add="+")

    def _pages_changed(self, restack_only=False):
        """pages.PageHost: a page opened, the last one closed, or the stack changed."""
        self._place_video_label()

    def on_poster_clicked(self, item):
        if item.get("is_series"):
            self.show_series_page(item)
        else:
            self.show_movie_page(item)

    def close_series(self):
        self.open_series = None
        self.refresh_poster_grid()

    def close_movie(self):
        self.open_movie = None
        self.refresh_poster_grid()

    # ---------- recordings library (recordings_view.py) ----------
    def show_recordings(self):
        self.open_recordings = True
        self._show_page()                    # stops what plays, then shows the library

    def close_recordings(self):
        self.open_recordings = False
        self.refresh_poster_grid()

    def play_recording(self, rec):
        name = rec["title"] if rec["channel"] in ("", rec["title"]) else f"{rec['title']} · {rec['channel']}"
        self._play_channel({"name": name, "url": rec["path"], "recording": True})

    def playing_recording(self):
        return bool(self.video_active and self.current_channel and self.current_channel.get("recording"))

    @staticmethod
    def is_live(channel):
        """Live TV (not a movie, an episode or a recording file)."""
        return (not channel.get("recording") and not channel.get("catchup")
                and classify(channel.get("url", "")) == "Live")

    # ---------- downloads (downloads.py) ----------
    def download_items(self, items):
        """Queue movies/episodes for downloading (the series page, the poster menu)."""
        count = self.downloads.add_many(items)
        if len(items) == 1:
            text = T("Added to the downloads.") if count else T("Already in the downloads.")
        else:
            text = T("{count} episodes added to the downloads.", count=count)
        self.show_auto_message("⬇ " + T("Downloads"), text, duration_ms=3000)
        if self.open_series is not None:
            self.series_view.show(self.open_series, playing_url=self.last_played_url)

    def open_downloads(self):
        win = self.pages.open(scroll=True)
        win.title("⬇ " + T("Downloads"))
        win.help_topic = "downloads"
        DownloadsPage(win, self.downloads, on_play=self.play_download, ask=self.ask,
                      open_folder=self.open_downloads_folder)
        if self.downloads_only:              # opened from the start screen: Back returns there
            win.protocol("WM_DELETE_WINDOW", self.go_home)

    def open_downloads_folder(self):
        os.makedirs(dl.DOWNLOAD_DIR, exist_ok=True)
        os.startfile(os.path.abspath(dl.DOWNLOAD_DIR))

    def play_download(self, job):
        self.downloads_only = False          # the player stays after playing from the page
        self.pages.close_all()
        self.play_episode(self.downloads.channel(job))      # asks Continue / From the start if left off

    def ask(self, title, text, yes_text, on_yes):
        ChoiceDialog(self, title, text, [(yes_text, on_yes), (T("Cancel"), lambda: None)])

    def open_recordings_folder(self):
        open_recordings_folder()
