"""Series page shown in the player's video area: cover, details, seasons and episodes.

Opened by clicking a series in the poster grid (Series mode). Clicking an episode plays
it; when playback stops the player comes back to this page.
"""
import tkinter as tk

import customtkinter as ctk

from poster_grid import POSTER_H, POSTER_W, display_title
from series_catalog import parse_episode
from watch_history import item_key
from i18n import T
from theme import C



class SeriesView(ctk.CTkFrame):
    def __init__(self, master, image_source, on_play, on_back, history=None, my_list=None, on_change=None,
                 downloads=None, on_download=None, **kwargs):
        """on_change() is called after My list or watched marks changed here.
        downloads: downloads.DownloadManager (⬇ marks); on_download(episodes) queues episodes."""
        super().__init__(master, fg_color=C.surface, **kwargs)
        self.image_source = image_source      # PosterGrid: shared image loading/cache
        self.on_play = on_play
        self.history = history                # watch_history.WatchHistory: watched marks
        self.my_list = my_list                # my_list.MyList (optional)
        self.on_change = on_change
        self.downloads = downloads
        self.on_download = on_download
        self.on_back = on_back
        self.series = None
        self.season = None
        self.season_episodes = []
        self.playing_url = None
        self._placeholder = tk.PhotoImage(width=POSTER_W, height=POSTER_H)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(10, 6))
        ctk.CTkButton(header, text=T("◀ All series"), width=110, command=self.on_back).pack(side="left")
        self.list_button = ctk.CTkButton(header, text="", width=150, height=30, fg_color=C.button,
                                         hover_color=C.button_hover, text_color=C.text, command=self._toggle_list)
        if my_list is not None:
            self.list_button.pack(side="right")
        self.download_button = ctk.CTkButton(header, text="⬇ " + T("Download season"), width=170, height=30,
                                             fg_color=C.button, hover_color=C.button_hover, text_color=C.text,
                                             command=lambda: self.on_download(self.season_episodes))
        if on_download is not None:
            self.download_button.pack(side="right", padx=(0, 10))
        self.title_label = ctk.CTkLabel(header, text="", font=ctk.CTkFont(size=20, weight="bold"), anchor="w")
        self.title_label.pack(side="left", padx=14, fill="x", expand=True)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        # Left: cover + details
        side = ctk.CTkFrame(body, fg_color="transparent", width=330)
        side.pack(side="left", fill="y", padx=(0, 16))
        side.pack_propagate(False)
        self.cover_label = tk.Label(side, image=self._placeholder, bg=C.surface, bd=0)
        self.cover_label.pack(anchor="nw", pady=(4, 10))
        self.meta_label = ctk.CTkLabel(side, text="", font=ctk.CTkFont(size=13, weight="bold"),
                                       text_color=C.highlight, anchor="w", justify="left", wraplength=320)
        self.meta_label.pack(anchor="w", fill="x")
        self.plot_label = ctk.CTkLabel(side, text="", font=ctk.CTkFont(size=12), text_color=C.text_soft,
                                       anchor="nw", justify="left", wraplength=320)
        self.plot_label.pack(anchor="w", fill="x", pady=(8, 0))

        # Right: seasons + episodes
        episodes = ctk.CTkFrame(body, fg_color="transparent")
        episodes.pack(side="left", fill="both", expand=True)
        # Scrolls sideways: long-running series have dozens of seasons
        self.season_bar = ctk.CTkScrollableFrame(episodes, orientation="horizontal", height=34,
                                                 fg_color="transparent")
        self.season_bar.pack(fill="x", pady=(0, 8))
        box = tk.Frame(episodes, bg=C.panel, highlightthickness=1, highlightbackground=C.border)
        box.pack(fill="both", expand=True)
        self.episode_list = tk.Listbox(box, bg=C.panel, fg=C.text, selectbackground=C.accent,
                                       selectforeground=C.accent_text, font=("Segoe UI", 12), relief="flat", bd=0,
                                       activestyle="none", highlightthickness=0, exportselection=False)
        scrollbar = ctk.CTkScrollbar(box, command=self.episode_list.yview, fg_color=C.panel)
        self.episode_list.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y", pady=4)
        self.episode_list.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=6)
        self.episode_list.bind("<ButtonRelease-1>", self._play_selected)
        self.episode_list.bind("<Return>", self._play_selected)
        self.episode_list.bind("<Button-3>", self._episode_menu)
        ctk.CTkLabel(episodes, text=T("Click an episode to play it · right-click to mark it watched or download it"),
                     text_color=C.text_muted,
                     font=ctk.CTkFont(size=11)).pack(anchor="w", pady=(4, 0))

    # ---------- public ----------
    def show(self, series, playing_url=None):
        """Show a series dict from series_catalog.group_series()."""
        new_series = series is not self.series
        self.series = series
        self.playing_url = playing_url
        info = series.get("info", {})
        self.title_label.configure(text=display_title(series["name"]))
        meta = [x for x in (info.get("year"), info.get("genre"),
                            f"★ {info['rating']}" if info.get("rating") not in (None, "", "0") else "") if x]
        seasons = [s for s in series["seasons"] if s]
        episodes = T("{count} episodes", count=len(series["episodes"]))
        if seasons:
            count = len(seasons)
            meta.append((T("1 season") if count == 1 else T("{count} seasons", count=count)) + " · " + episodes)
        else:
            meta.append(episodes)
        if self.history:
            watched, _, total = self.history.series_state(series["episodes"])
            if watched:
                meta.append("✓ " + (T("all watched") if watched == total
                                    else T("{watched} of {total} watched", watched=watched, total=total)))
        self.meta_label.configure(text="  ·  ".join(meta))
        if self.my_list is not None:
            self.list_button.configure(text="★ " + T("In my list") if series in self.my_list
                                       else "☆ " + T("Add to my list"))
        self.plot_label.configure(text=info.get("plot") or "")

        if new_series:
            self.cover_label.configure(image=self._placeholder)
            url = series.get("logo")
            self.image_source.request_image(
                url, lambda photo, s=series: self.series is s and self.cover_label.configure(image=photo))
            self._build_season_buttons()
            playing_season = self._season_of(playing_url)
            self.select_season(playing_season if playing_season is not None else series["seasons"][0])
        else:
            self.select_season(self.season)

    def select_season(self, season):
        self.season = season
        for s, button in self._season_buttons.items():
            button.configure(fg_color=C.accent if s == season else C.button,
                             text_color=C.accent_text if s == season else C.text)
        self.season_episodes = [ep for ep in self.series["episodes"] if parse_episode(ep)[1] == season]
        self.episode_list.delete(0, tk.END)
        labels = []
        downloaded = self.downloads.done_keys() if self.downloads else set()
        for ep in self.season_episodes:
            _, s, e, rest = parse_episode(ep)
            label = self._mark(ep) + ("⬇ " if item_key(ep) in downloaded else "") + (T("Episode {number}", number=e) if s or e else T("▶ Play"))
            if rest:
                label += f"   {rest}"
            left = self._minutes_left(ep)
            if left:
                label += "     " + T("{minutes} min left", minutes=left)
            if ep.get("url") == self.playing_url:
                label += "     " + T("● last played")
            labels.append(label)
        if labels:
            self.episode_list.insert(tk.END, *labels)
        for i, ep in enumerate(self.season_episodes):
            if ep.get("url") == self.playing_url:
                self.episode_list.selection_set(i)
                self.episode_list.see(i)

    # ---------- internals ----------
    def _mark(self, ep):
        """✓ watched, ◐ started, or blank (keeps the labels aligned)."""
        if not self.history:
            return "  "
        if self.history.is_finished(ep.get("url")):
            return "✓  "
        return "◐  " if self.history.resume_position(ep.get("url")) else "     "

    def _minutes_left(self, ep):
        if not self.history:
            return 0
        position = self.history.resume_position(ep.get("url"))
        length = (self.history.get(ep.get("url")) or {}).get("length") or 0
        return max(1, round((length - position) / 60000)) if position and length > position else 0

    def _build_season_buttons(self):
        for child in self.season_bar.winfo_children():
            child.destroy()
        self._season_buttons = {}
        for season in self.series["seasons"]:
            text = T("Season {number}", number=season) if season else T("Episodes")
            button = ctk.CTkButton(self.season_bar, text=text, width=90, height=30, fg_color=C.button,
                                   hover_color=C.button_hover, text_color=C.text,
                                   command=lambda s=season: self.select_season(s))
            button.pack(side="left", padx=(0, 6))
            self._season_buttons[season] = button

    def _season_of(self, url):
        for ep in self.series["episodes"]:
            if url and ep.get("url") == url:
                return parse_episode(ep)[1]
        return None

    def _toggle_list(self):
        if self.series and self.my_list is not None:
            self.my_list.toggle(self.series)
            self._changed()

    def _episode_menu(self, event):
        """Right-click: mark this episode, or the whole season, watched / unwatched."""
        if not self.history or not self.season_episodes:
            return
        index = self.episode_list.nearest(event.y)
        if index < 0 or index >= len(self.season_episodes):
            return
        self.episode_list.selection_clear(0, tk.END)
        self.episode_list.selection_set(index)
        episode = self.season_episodes[index]
        state, _ = self.history.state(episode)
        menu = tk.Menu(self, tearoff=0, bg=C.panel, fg=C.text, activebackground=C.accent,
                       activeforeground=C.accent_text)
        if state != "watched":
            menu.add_command(label="✓ " + T("Mark as watched"), command=lambda: self._set_watched([episode], True))
        if state:
            menu.add_command(label=T("Mark as unwatched"), command=lambda: self._set_watched([episode], False))
        menu.add_separator()
        menu.add_command(label="✓ " + T("Mark season as watched"),
                         command=lambda: self._set_watched(self.season_episodes, True))
        menu.add_command(label=T("Mark season as unwatched"),
                         command=lambda: self._set_watched(self.season_episodes, False))
        if self.on_download is not None:
            menu.add_separator()
            if not (self.downloads and self.downloads.local_path(episode)):
                menu.add_command(label="⬇ " + T("Download episode"), command=lambda: self.on_download([episode]))
            menu.add_command(label="⬇ " + T("Download season"), command=lambda: self.on_download(self.season_episodes))
            menu.add_command(label="⬇ " + T("Download all episodes"),
                             command=lambda: self.on_download(self.series["episodes"]))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _set_watched(self, episodes, watched):
        for ep in episodes:
            if watched:
                self.history.mark_finished(ep.get("url"), ep.get("name", ""))
            else:
                self.history.mark_unwatched(ep.get("url"))
        self.history.save()
        self._changed()

    def _changed(self):
        self.show(self.series, playing_url=self.playing_url)
        if self.on_change:
            self.on_change()

    def _play_selected(self, event=None):
        selection = self.episode_list.curselection()
        if selection:
            self.on_play(self.season_episodes[selection[0]])
