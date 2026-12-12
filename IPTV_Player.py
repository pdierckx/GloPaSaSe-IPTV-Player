"""GloPaSaSe IPTV-Player: start screen -> player window (run this file).

IPTVPlayer is put together from mixin classes, one module per area:
  player_playback.py   playing streams, reconnect, controls, movies/episodes, zapping, fullscreen
  player_browse.py     content types, channel list, categories, favourites, posters, pages, library
  player_epg.py        the programme guide and recording from it
  player_scheduler.py  the recording scheduler window
  player_settings.py   the Settings window and the More menu
  player_share.py      Share to iPad / device
  player_util.py       small shared helpers (labels, app_settings.json, tooltips)
This file keeps the window itself (__init__, create_widgets, loading playlists, Home/close),
the start screen loop (main) and the data folder lookup.
"""
import json
import os
import sys
import threading
import time
import tkinter as tk
import customtkinter as ctk
import pages
import downloads
import catchup
import series_recordings
import requests
import vlc
import theme
import background
import background_radio
from radio import channel_is_radio
import i18n
import error_log
import provider_login
import m3u
import track_prefs
import reminders
from PIL import Image
from recording_scheduler import RecordingScheduler
from epg import GUIDE
from parental_lock import LOCK
from playlist_updater import PlaylistUpdater
from poster_grid import PosterGrid
from playback_overlay import PlaybackOverlay
from channel_banner import ChannelBanner
from recordings_view import RecordingsView
from theme import C
from watch_history import WatchHistory
from my_list import MyList
from series_view import SeriesView
from movie_view import MovieView
from i18n import T
from player_util import list_title, release_tk_variables, cancel_pending_afters, load_app_settings, Tooltip, local_hm
from player_playback import PlaybackMixin, SleepAndLevelMixin
from player_welcome import WelcomeMixin, needs_welcome
from player_browse import BrowseMixin
from player_epg import EpgMixin
from player_scheduler import SchedulerMixin
from player_settings import SettingsMixin
from player_share import ShareMixin


class IPTVPlayer(PlaybackMixin, SleepAndLevelMixin, WelcomeMixin, BrowseMixin, EpgMixin, SchedulerMixin, SettingsMixin, ShareMixin, ctk.CTk):
    def on_closing(self):
        self.running = False
        if self.player:
            self.player.stop()
        if hasattr(self, 'control_window') and self.control_window and self.control_window.winfo_exists():
            self.control_window.destroy()
        self.destroy()

    # ====================== START SCREEN (a page of this window) ======================
    def show_start(self):
        self.on_start = True
        self.top_bar.pack_forget()
        self.main_container.pack_forget()
        self.start_frame.pack(fill="both", expand=True)
        self.start_ui.focus_search()
        self.start_ui.refresh_continue()

    def _leave_start(self):
        if not self.on_start:
            return
        self.on_start = False
        self.start_ui.show_playing_radio(None)
        self.start_frame.pack_forget()
        self.top_bar.pack(side="top", fill="x", padx=10, pady=8)
        self.main_container.pack(fill="both", expand=True, padx=10, pady=5)

    def _start_choice(self, value):
        """A tile or search result on the start screen (iptv_frontend.IPTVPlayerUI.on_select)."""
        if value == "Exit":
            self.close_window()              # like ✕: main() goes to the tray or exits
        elif isinstance(value, dict) and "guide" in value:    # "search the guide for …"
            self.guide_query = value["guide"]
            self.enter_mode("Live", "All", "guide_only")
        elif isinstance(value, dict) and "resume" in value:   # a Continue watching card
            item = value["resume"]
            self.enter_mode(item["kind"], "All", open_item={**item, "resume": True})
        elif isinstance(value, dict):        # {"search": entry}: open the result in its own mode
            entry = value["search"]
            self.enter_mode(entry["kind"], "All", open_item=entry)
        elif value in LAUNCH_OPTIONS:
            self.enter_mode(*LAUNCH_OPTIONS[value])

    def enter_mode(self, content, category="All", dialog=None, open_item=None):
        """Show the player in `content` and `category`. dialog: None, "settings" (opened right
        away), "scheduler" (once the playlist has loaded, since it lists the channels),
        "recordings", or "settings_only" / "scheduler_only" / "downloads_only" / "help_only": that page over the player, and
        closing it returns to the start screen."""
        self._leave_start()
        self.settings_only = dialog == "settings_only"
        self.scheduler_only = dialog == "scheduler_only"
        self.downloads_only = dialog == "downloads_only"
        self.help_only = dialog == "help_only"
        self.guide_only = dialog == "guide_only"
        self.current_category = category
        if dialog == "welcome_only":         # first start: no playlists to load yet
            self.after(100, self.open_welcome)
            return
        self.open_scheduler_when_loaded = dialog in ("scheduler", "scheduler_only")
        self.open_item_when_loaded = open_item   # start-screen search result (global_search.py)
        self.set_content_type(content)
        if self.downloads_only:
            self.after(300, self.open_downloads)
        if self.help_only:
            self.after(300, lambda: self.show_help("start"))
        if self.guide_only:
            self.after(300, lambda: self.open_guide_search(getattr(self, "guide_query", "")))
        if dialog in ("settings", "settings_only"):
            self.after(300, self.open_settings)
        if dialog == "recordings":
            self.show_recordings()

    def go_home(self, keep_radio=True):
        """Back to the start screen: stop what plays (its position is kept) and sharing. A radio
        station keeps playing (keep_radio; not while shared): the start screen shows it with ⏹,
        and closing the window from there hands it to the tray (background_radio.py)."""
        radio_on = self._radio_playing() and keep_radio and not self.share_relay
        self.pages.close_all()
        if self.is_fullscreen:
            self.exit_fullscreen()
        self._cancel_zap()
        self._close_next_prompt()
        self._stop_relay()
        if self.video_active and not radio_on:
            self.stop_playback()
        self.playback_overlay.hide()
        self.channel_banner.hide()
        if self.control_window and self.control_window.winfo_exists():
            self.control_window.withdraw()
            self.control_hidden = True
        self.open_movie = self.open_series = None
        self.open_recordings = False
        self.settings_only = self.scheduler_only = self.downloads_only = self.help_only = False
        self.guide_only = False
        LOCK.relock()                        # parental lock: a PIN again after Home
        self.open_scheduler_when_loaded = False
        self.open_item_when_loaded = None
        self.show_start()
        if radio_on:
            self.start_ui.show_playing_radio("📻 " + self.current_channel["name"], self._stop_home_radio)

    def _radio_playing(self):
        """A radio station is playing (not paused)."""
        ch = self.current_channel
        return bool(self.player and ch and self.video_active and self.is_live(ch)
                    and channel_is_radio(ch) and self.player.is_playing())

    def _stop_home_radio(self):
        """⏹ next to the station on the start screen."""
        self.stop_playback()
        self.start_ui.show_playing_radio(None)

    def close_window(self):
        """End this window's mainloop (main() then rebuilds it, goes to the tray or exits)."""
        self.downloads.streaming = False
        self.pages.close_all()
        if self.is_fullscreen:
            self.exit_fullscreen()
        self.running = False
        self.playback_overlay.hide()
        self.channel_banner.hide()
        self._cancel_zap()
        self.save_progress()
        self.level_store.save()
        self._close_next_prompt()
        self._stop_relay()
        self._end_reconnect()
        self._live_watch = None
        # A radio station playing: main() may keep it going in the tray (background_radio.py)
        ch = self.current_channel
        self.radio_handover = None
        if self._radio_playing():
            self.radio_handover = (ch["name"], ch["url"], self.current_volume)
        if self.player:
            self.player.stop()
            self.player.release()
            self.player = None
        if self.vlc_instance:
            self.vlc_instance.release()
            self.vlc_instance = None
        if self.control_window and self.control_window.winfo_exists():
            self.control_window.destroy()
        cancel_pending_afters(self)
        self.quit()

    def load_last_playlist(self):
        if os.path.exists("last_playlist.json"):
            try:
                with open("last_playlist.json", "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.last_playlist_path = data.get("playlist")
                self.last_epg_path = data.get("epg")
            except:
                pass

    def save_last_playlist(self, playlist="", epg=""):
        try:
            current = {}
            if os.path.exists("last_playlist.json"):
                with open("last_playlist.json", "r", encoding="utf-8") as f:
                    current = json.load(f)
            if playlist: current["playlist"] = playlist
            if epg: current["epg"] = epg
            with open("last_playlist.json", "w", encoding="utf-8") as f:
                json.dump(current, f)
        except Exception as e:
            error_log.error("Failed to save paths", e)

    def safe_after(self, delay, func):
        # Worker threads may finish after the window is gone (closed or Home pressed)
        # Returns the after id (for after_cancel), or None when nothing was scheduled.
        if not self.running:
            return None
        try:
            return self.after(delay, func)
        except (RuntimeError, tk.TclError):
            return None

    # ====================== PLAYLIST & EPG ======================
    def _delayed_auto_load(self):
        if not self.last_playlist_path: return
        path = self.last_playlist_path
        if os.path.isfile(path) and path.lower().endswith(('.m3u', '.m3u8')):
            threading.Thread(target=self._load_local_file_thread, args=(path,), daemon=True).start()
        else:
            threading.Thread(target=self._fetch_playlist, args=(path,), daemon=True).start()

    def load_local_file(self, m3u_filename):
        path = os.path.join(os.getcwd(), m3u_filename)

        if not os.path.exists(path) or not path.lower().endswith(('.m3u', '.m3u8')):
            self.show_auto_message("Error", T("File does not exist or is not a valid M3U file: {path}", path=path))
            return

        threading.Thread(target=self._load_local_file_thread, args=(path,), daemon=True).start()
        
    def _load_local_file_thread(self, file_path):
        try:
            with open(file_path, encoding="utf-8", errors="ignore") as f:
                channels = m3u.parse(f)          # parsed here, not on the Tk thread
            self.safe_after(0, lambda c=channels: self.show_channels(c))
            self.save_last_playlist(playlist=file_path)
        except Exception as e:
            #self.safe_after(0, lambda err=str(e): self.show_auto_message("Error", f"Could not load file:\n{err}"))
            error_message = T("Could not load file:\n{error}", error=e)
            self.safe_after(0, lambda err_msg=error_message: self.show_auto_message("Error", err_msg))

    def _fetch_playlist(self, url):
        try:
            r = requests.get(url, timeout=15)
            r.raise_for_status()
            channels = m3u.parse(r.text.splitlines())
            self.save_last_playlist(playlist=url)
            self.safe_after(0, lambda c=channels: self.show_channels(c))
        except Exception as e:
            self.safe_after(0, lambda err=str(e): self.show_auto_message("Error", T("Could not load playlist:\n{error}", error=err)))

    def load_epg(self, path_or_url, force=False):
        """Load the programme guide in the background (shared by all player windows, see epg.py)."""
        GUIDE.load_async(path_or_url, force=force)
        self.save_last_playlist(epg=path_or_url)

    def show_auto_message(self, title, message, duration_ms=1500):
        """A short message at the top of the window (pages.toast), shown a little longer than
        the old pop-up since it is smaller."""
        try:
            pages.toast(self, title, message, duration_ms=max(duration_ms, 2500))
        except tk.TclError:
            pass                              # the window is closing

    def load_playlist_and_epg(self):
        playlist_input = self.url_entry.get().strip()
        epg_input = self.epg_entry.get().strip()
        if playlist_input:
            if os.path.isfile(playlist_input) and playlist_input.lower().endswith(('.m3u', '.m3u8')):
                threading.Thread(target=self._load_local_file_thread, args=(playlist_input,), daemon=True).start()
            else:
                threading.Thread(target=self._fetch_playlist, args=(playlist_input,), daemon=True).start()
        if epg_input:
            self.load_epg(epg_input, force=True)

    # ====================== CONTENT TYPE ======================
    #def set_content_type(self, content_type):
    #    self.current_content_type = content_type
    #    for btn_type, btn in self.content_buttons.items():
    #        if btn_type == content_type:
    #           btn.configure(fg_color="#1f6aa5")
    #        else:
    #            btn.configure(fg_color="#2a2a2a")

    #    self.update_channel_list_and_filter()
        

    # ====================== INIT ======================
    def __init__(self, initial_content="Live", initial_category="All", open_dialog=None, open_item=None,
                 start_screen=False):
        """The app's one window. start_screen: show the start screen (iptv_frontend.py) as its
        first page; otherwise open the player in initial_content / initial_category with
        open_dialog (see enter_mode), as after a language or theme change."""
        super().__init__()
        self.settings_only = self.scheduler_only = self.downloads_only = self.help_only = False
        self.guide_only = False
        self.initial_content = initial_content
        self.title("GloPaSaSe IPTV-Player")
        self.geometry("2200x1200")
        self.minsize(1300, 720)

        self.is_fullscreen = False
        self.return_home = False
        self.reopen_with = None          # set by change_language: main() opens a fresh player
        self.player = None
        self.vlc_instance = None

        self.channels = []
        self.filtered_channels = []
        self.list_items = []             # what each channel-list row is: a channel, or a series
        self.current_url = ""
        self.current_channel = None
        self.logo_cache = {}
        self.favorites = set()
        self.favorite_order = []             # favorites.json order: Favorites list and its numbers
        self._fav_numbers = {}
        self.schedules = []
        self.groups = ["All", "Favorites"]
        self.current_category = initial_category
        self.current_content_type = initial_content

        self.last_playlist_path = None
        self.last_epg_path = None
        self.running = True

        dummy_pil = Image.new("RGB", (28, 28), color=(0, 0, 0))
        self.empty_image = ctk.CTkImage(light_image=dummy_pil, dark_image=dummy_pil, size=(28, 28))

        self.control_window = None
        self.control_hidden = True
        self.title_label = None
        self.pause_btn = None
        self.current_volume = 80
        self.buffering_var = tk.StringVar(value="800")

        self.load_favorites()
        self.load_schedules()
        self.load_last_playlist()

        try:
            vlc_paths = [r"C:\Program Files\VideoLAN\VLC", r"C:\Program Files (x86)\VideoLAN\VLC"]
            for path in vlc_paths:
                if os.path.exists(path):
                    os.add_dll_directory(path)
                    break
            self.vlc_instance = vlc.Instance("--quiet", "--no-video-title-show",
                                             *track_prefs.instance_args(load_app_settings()))
            self.player = self.vlc_instance.media_player_new()
            # Let clicks and keys on the video reach Tk (VLC's video window swallows them otherwise)
            self.player.video_set_mouse_input(False)
            self.player.video_set_key_input(False)
            self.player.audio_set_volume(self.current_volume)
            self._init_sleep_and_level()      # sleep timer, even volume
        except Exception as e:
            self.show_auto_message("Error", T("VLC setup failed:\n{error}", error=e))
            sys.exit(1)

        self.create_widgets()
        self.pages = pages.PageHost(self, self.main_container, on_change=self._pages_changed)
        self.bind_keyboard_shortcuts()
        # The playlist for initial_content is loaded by set_content_type() in create_widgets().
        # Auto-loading last_playlist_path here as well raced with it: the slower (larger)
        # file could finish last and replace the channels of the chosen content type.
        self.open_scheduler_when_loaded = False
        self.open_item_when_loaded = None
        from iptv_frontend import IPTVPlayerUI
        self.start_frame = tk.Frame(self, bg=C.window)
        self.start_ui = IPTVPlayerUI(self, on_select=self._start_choice, container=self.start_frame,
                                     history=lambda: getattr(self, "history", None))
        self.on_start = False
        LOCK.reload()                        # parental_lock.json of the data folder
        self.after(3000, self.start_update_check)    # update_check.py, at most once a day
        if start_screen and needs_welcome():
            self.enter_mode(initial_content, "All", "welcome_only")   # first start: player_welcome.py
        elif start_screen:
            self.show_start()
        else:
            self.enter_mode(initial_content, initial_category, open_dialog, open_item)

        #self.video_label.bind("<Double-Button-1>", self.on_video_double_click)

        #if self.last_playlist_path:
        #    self.after(100, self._delayed_auto_load)

        # Online EPG (epg.EPG_URL unless another source was saved in Settings); no-op if already loaded/loading
        GUIDE.load_async(self.last_epg_path)
        threading.Thread(target=self.epg_updater_loop, daemon=True).start()
        # Scheduled recordings are run by recording_scheduler.RecordingScheduler, started in main().

        # ✕ closes like Exit: stop playback, save positions, hand a radio station to the tray
        self.protocol("WM_DELETE_WINDOW", self.close_window)

    def create_widgets(self):
        self.top_bar = ctk.CTkFrame(self, height=60)
        self.top_bar.pack(side="top", fill="x", padx=10, pady=8)

        ctk.CTkLabel(self.top_bar, text="📺 GloPaSaSe", font=ctk.CTkFont(size=24, weight="bold"),
                     text_color=C.logo).pack(side="left", padx=(10, 0))

        ctk.CTkButton(self.top_bar, text="🏠 " + T("Home"), width=100, height=38,
                      font=ctk.CTkFont(size=14, weight="bold"),
                      fg_color=C.inactive, hover_color=C.inactive_hover, text_color=C.text,
                      command=self.go_home).pack(side="left", padx=20)

        self.content_buttons = {}

        btn_live = ctk.CTkButton(self.top_bar, text="📡 " + T("Live"), width=100, height=38,
                                 font=ctk.CTkFont(size=14, weight="bold"),
                                 command=lambda: self.set_content_type("Live"))
        btn_live.pack(side="left", padx=(20, 5))
        self.content_buttons["Live"] = btn_live

        btn_movies = ctk.CTkButton(self.top_bar, text="🎥 " + T("Movies"), width=110, height=38,
                                   font=ctk.CTkFont(size=14, weight="bold"),
                                   command=lambda: self.set_content_type("Movies"))
        btn_movies.pack(side="left", padx=5)
        self.content_buttons["Movies"] = btn_movies

        btn_series = ctk.CTkButton(self.top_bar, text="📺 " + T("Series"), width=110, height=38,
                                   font=ctk.CTkFont(size=14, weight="bold"),
                                   command=lambda: self.set_content_type("Series"))
        btn_series.pack(side="left", padx=5)
        self.content_buttons["Series"] = btn_series

        btn_radio = ctk.CTkButton(self.top_bar, text="📻 " + T("Radio"), width=100, height=38,
                                  font=ctk.CTkFont(size=14, weight="bold"),
                                  command=lambda: self.set_content_type("Radio"))
        btn_radio.pack(side="left", padx=5)
        self.content_buttons["Radio"] = btn_radio

        ctk.CTkButton(self.top_bar, text="⚙️ " + T("Settings"), width=140, height=38,
                      font=ctk.CTkFont(size=14, weight="bold"),
                      command=self.open_settings).pack(side="right", padx=20)

        self.main_container = ctk.CTkFrame(self)
        self.main_container.pack(fill="both", expand=True, padx=10, pady=5)

        self.left_sidebar = ctk.CTkFrame(self.main_container, width=660, border_width=2, border_color=C.sidebar_border) #460
        self.left_sidebar.pack(side="left", fill="y", padx=(0, 10))

        search_frame = ctk.CTkFrame(self.left_sidebar)
        search_frame.pack(fill="x", padx=15, pady=(5, 10))
        ctk.CTkLabel(search_frame, text="🔍 " + T("Search")).pack(anchor="w", padx=5)
        self.search_entry = ctk.CTkEntry(search_frame, placeholder_text=T("Search channels..."))
        self.search_entry.pack(fill="x", padx=5, pady=5)
        self.search_entry.bind("<KeyRelease>", self.schedule_filter)

        channels_area = ctk.CTkFrame(self.left_sidebar)
        channels_area.pack(fill="both", expand=True, padx=15, pady=5)

        cat_frame = ctk.CTkFrame(channels_area, fg_color="transparent")
        cat_frame.pack(side="left", fill="y", padx=(0, 8))
        self.category_list = self.create_list_panel(cat_frame, "📂 " + T("Categories"), width=24)
        self.category_list.bind("<<ListboxSelect>>", self.on_category_selected)
        self.category_list.bind("<Button-3>", self.category_list_menu)

        ch_frame = ctk.CTkFrame(channels_area, fg_color="transparent")
        ch_frame.pack(side="left", fill="both", expand=True)
        self.channel_list = self.create_list_panel(ch_frame, list_title(self.current_content_type), width=34)
        self.channel_list.bind("<Double-Button-1>", lambda e: self.play_selected())
        self.channel_list.bind("<<ListboxSelect>>", self.on_channel_selected)
        self.channel_list.bind("<Button-3>", self.channel_list_menu)
        # Live: Page Up/Down and Ctrl+↑/↓ zap instead of moving through the list (other modes keep that)
        for key, step in (("<Next>", 1), ("<Prior>", -1), ("<Control-Down>", 1), ("<Control-Up>", -1)):
            self.channel_list.bind(key, lambda e, step=step: self.zap(step) and "break")

        self.player_frame = ctk.CTkFrame(self.main_container)
        self.player_frame.pack(side="left", fill="both", expand=True)

        # A child of the window (not of player_frame) packed into player_frame, so it can also be
        # placed as a mini video over a page (pages.py) without being re-created: VLC draws into it.
        self.video_label = ctk.CTkLabel(self, text=T("Select a channel to start watching"),
                                       font=ctk.CTkFont(size=16), text_color=C.text_muted,
                                       fg_color=self.player_frame.cget("fg_color"))
        self.video_label.pack(in_=self.player_frame, fill="both", expand=True)
        self._mini_video = False
        # Clicks on the video pass through VLC's window (see video_set_mouse_input) to the
        # label's inner canvas, which CTkLabel.bind covers; the frame binding is for its edges.
        for bind in (self.video_label.bind, lambda *a: tk.Frame.bind(self.video_label, *a)):
            bind("<Button-1>", self.on_video_click)
            bind("<Double-Button-1>", self.on_video_double_click)
        self.playback_overlay = PlaybackOverlay(self, get_player=self.player_view,
                                                anchor=self.video_label, on_fullscreen=self.toggle_fullscreen)
        self.channel_banner = ChannelBanner(self, anchor=self.video_label, accent=C.accent)
        self.previous_channel = None     # live channel before the current one (Backspace)
        self._zap_target = None          # channel chosen with Page Up/Down, started after a pause
        self._zap_job = None
        # Movies mode: poster grid in the video area while nothing is playing
        self.history = WatchHistory()    # where movies and episodes were left off
        self.my_list = MyList()          # movies and series saved for later (Live: favourites)
        self.downloads = downloads.get()  # movies and episodes copied to Downloads/ (downloads.py)
        self._local_source = False       # the playing movie/episode comes from a downloaded file
        self.poster_grid = PosterGrid(self.player_frame, on_play=self.on_poster_clicked,
                                      badges=self.poster_badges, on_menu=self.poster_menu)
        self.series_view = SeriesView(self.player_frame, image_source=self.poster_grid,
                                      on_play=self.play_episode, on_back=self.close_series,
                                      history=self.history, my_list=self.my_list,
                                      on_change=self.on_marks_changed, downloads=self.downloads,
                                      on_download=self.download_items)
        self.recordings_view = RecordingsView(
            self.player_frame, on_play=self.play_recording, on_back=self.close_recordings, ask=self.ask,
            message=lambda title, text: self.show_auto_message(title, text, duration_ms=3500))
        self.open_recordings = False     # the recordings library is shown while nothing plays
        self.movie_view = MovieView(self.player_frame, image_source=self.poster_grid,
                                    on_play=self.play_vod, on_back=self.close_movie,
                                    run_on_ui=lambda f: self.safe_after(0, f), history=self.history,
                                    my_list=self.my_list, on_change=self.on_marks_changed,
                                    downloads=self.downloads, on_downloads=self.open_downloads)
        self.video_active = False
        self.stream_resolution = None    # (width, height) of the playing video, from VLC
        self.open_series = None          # Series mode: the series whose page is shown
        self.open_movie = None           # Movies mode: the movie whose page is shown
        self._series_groups_key = self._series_groups_cache = None
        self.last_played_url = None      # marks the episode played last on the series page
        self.share_relay = None          # stream_share.Relay while the video is shared with a device
        self.remote = None               # remote_control.RemoteServer (the iPad's remote page) while sharing
        self.share_window = None
        self._ended_url = None           # VOD whose end was handled (next episode offered)
        self._next_prompt = None         # the next-episode countdown window
        self._progress_ticks = 0
        self.safe_after(1000, self._track_progress)
        self._live_watch = None             # reconnect state of the live stream (_watch_live)
        self.safe_after(1000, self._watch_live)
        self._video_area_widget = self.video_label

        self.bottom_bar = ctk.CTkFrame(self.player_frame, height=85)
        self.bottom_bar.pack(side="bottom", fill="x", padx=12, pady=12)

        self.now_playing = ctk.CTkLabel(self.bottom_bar, text=T("Nothing playing yet"), font=ctk.CTkFont(size=15))
        self.now_playing.pack(side="left", padx=15, fill="x", expand=True)

        btn_frame = ctk.CTkFrame(self.bottom_bar)
        btn_frame.pack(side="right", padx=10)
        # Re-pack the text after the buttons: pack gives space in packing order, so a long
        # "▶ channel · resolution | Now: …" text is cut off instead of pushing buttons out
        self.now_playing.pack_forget()
        self.now_playing.configure(anchor="w")        # cut off the end, keep channel + resolution
        self.now_playing.pack(side="left", padx=15, fill="x", expand=True)

        self.stop_btn = ctk.CTkButton(btn_frame, text="⏹ Stop", width=90, fg_color=C.neutral,
                                      hover_color=C.neutral_hover, command=self.stop_playback)
        self.stop_btn.pack(side="left", padx=3)

        self.show_controls_btn = ctk.CTkButton(btn_frame, text="🎛 Controls", width=110, command=self.toggle_controls)
        self.show_controls_btn.pack(side="left", padx=3)

        self.fav_btn = ctk.CTkButton(btn_frame, text="⭐ Favorite", width=110, command=self.toggle_favorite)
        self.fav_btn.pack(side="left", padx=3)

        self.rec_btn = ctk.CTkButton(btn_frame, text="⏺ Record", width=100, fg_color="red", hover_color="#cc0000", command=self.record_in_vlc)
        self.rec_btn.pack(side="left", padx=3)

        self.epg_btn = ctk.CTkButton(btn_frame, text="📅 EPG", width=100, command=self.show_epg)
        self.epg_btn.pack(side="left", padx=3)

        self.fullscreen_btn = ctk.CTkButton(btn_frame, text="⛶ Fullscreen", width=110, command=self.toggle_fullscreen)
        self.fullscreen_btn.pack(side="left", padx=3)

        # Less-used actions live in a drop-up menu so the bar fits on smaller screens
        self.more_btn = ctk.CTkButton(btn_frame, text="⋯ More", width=90, fg_color=C.button,
                                      hover_color=C.button_hover, text_color=C.text, command=self.show_more_menu)
        self.more_btn.pack(side="left", padx=3)
        # icon, text and width for each style (Settings -> Bottom bar buttons)
        self._bar_buttons = {
            self.stop_btn: ["⏹", "Stop", 90], self.show_controls_btn: ["🎛", "Controls", 120],
            self.fav_btn: ["⭐", "Favorite", 110], self.rec_btn: ["⏺", "Record", 100],
            self.epg_btn: ["📅", "EPG", 90], self.fullscreen_btn: ["⛶", "Fullscreen", 110],
            self.more_btn: ["⋯", "More", 90],
        }
        self._bar_tooltips = {button: Tooltip(button) for button in self._bar_buttons}
        self.apply_bar_style(load_app_settings().get("bottom_bar_style", "both"))
        self.more_menu = tk.Menu(self, tearoff=0, bg=C.panel, fg=C.text,
                                 activebackground=C.accent, activeforeground=C.accent_text,
                                 font=("Segoe UI", 11), bd=1, relief="solid")
        for label, command in (
            ("📊  Graph EPG", self.show_graphical_epg),
            ("🔎  Search the guide", self.open_guide_search),
            ("🗓  Schedule recording", self.show_scheduler),
            ("📼  Recordings", self.show_recordings),
            ("⬇  Downloads", self.open_downloads),
            (None, None),
            ("🌙  Sleep timer", self.show_sleep_timer),
            ("📝  Subtitles", self.show_subtitles_menu),
            ("🔊  Audio track", self.show_audio_menu),
            (None, None),
            ("📋  Copy stream URL", self.copy_url),
            ("📱  Share to iPad / device", self.show_share_window),
            (None, None),
            ("❓  Help", self.show_help),
        ):
            if label is None:
                self.more_menu.add_separator()
            else:
                self.more_menu.add_command(label=label[:3] + T(label[3:]), command=command)

        self.set_content_type(self.initial_content)


# Start-screen choice -> (content type, category, page to open: see IPTVPlayer.enter_mode)
LAUNCH_OPTIONS = {
    "Live": ("Live", "All", None),
    "Radio": ("Radio", "All", None),
    "Movies": ("Movies", "All", None),
    "Series": ("Series", "All", None),
    "Favorites": ("Live", "Favorites", None),
    "Scheduling": ("Live", "All", "scheduler_only"),
    "Recordings": ("Live", "All", "recordings"),
    "Settings": ("Live", "All", "settings_only"),
    "Downloads": ("Movies", "All", "downloads_only"),
    "Help": ("Live", "All", "help_only"),
}


# Closed windows (launcher Tk roots, player CTk apps) are kept referenced here. Background
# threads (account check, EPG loop, …) may hold the last reference to a closed window; if it
# were freed there, Tcl aborts the process ("Tcl_AsyncDelete: async handler deleted by the
# wrong thread"). With the tray the app keeps running after its windows close, so they are
# simply never freed (a few hundred KB each).
_closed_windows = []


def load_guide():
    """Start loading the programme guide (~30 s for a big EPG; a no-op once loaded)."""
    try:
        with open("last_playlist.json", "r", encoding="utf-8") as f:
            GUIDE.load_async(json.load(f).get("epg"))
    except (OSError, ValueError):
        GUIDE.load_async()


def main(start_hidden=False):
    """One window: the start screen, and the player behind it (Home returns to the start screen).
    The recording scheduler runs throughout. Closing the windows exits the app, or, with
    background mode on (Settings) or when started with --background (start with Windows),
    leaves it running in the tray (background.py) so scheduled recordings still happen;
    exiting stops recordings in progress. Only one copy runs: a second start shows this one."""
    controller = None
    lock = background.InstanceLock(
        lambda message: controller and message != "ping"     # ping: only "are you still running?"
        and controller.commands.put("exit" if message == "exit" else "open"))
    if not lock.acquire() and background.signal_running_copy("open"):
        return                         # the running copy shows its start screen instead
    provider_login.migrate()           # an old plain-text Provider.conf → Windows Credential Manager
    scheduler = RecordingScheduler()
    # series recording: every broadcast of a chosen title, taken from the programme guide
    scheduler.extra_schedules = lambda existing: series_recordings.schedules(GUIDE, existing)
    scheduler.start()
    reminder_watch = reminders.RUNNING = reminders.ReminderWatcher()
    reminder_watch.start()

    def reminder_toast(reminder):
        controller.notify("Reminder", f"🔔 {reminder['title']}\n{reminder['channel']}  ·  "
                          + local_hm(reminders.start_of(reminder)))
    controller = background.CONTROLLER = background.BackgroundController(scheduler, force_tray=start_hidden)
    controller.update_tray()
    # Radio in the background: the window's station keeps playing in the tray
    radio_player = controller.radio = background_radio.BackgroundRadio()
    radio_player.on_change = controller.refresh_menu
    one_connection = {}

    def recording_needs_connection():
        if not scheduler._active:
            return False
        if "limit" not in one_connection:
            one_connection["limit"] = downloads._default_limit()
        return one_connection["limit"] < 2
    radio_player.yield_to = recording_needs_connection
    radio_player.on_yield = lambda name: controller.notify(
        "Radio", T("{name} stopped: a recording needs the connection.", name=name))
    # Refresh Live.m3u weekly and Movies/Series.m3u daily from the provider (in the background)
    updater = PlaylistUpdater()
    updater.start()
    catchup.ARCHIVE.refresh_async()    # which channels keep an archive (daily, in the background)
    downloader = downloads.get()       # downloads continue on the start screen and in the tray
    downloader.hold_checks.append(lambda: bool(scheduler._active))   # a recording uses the connection
    downloader.hold_checks.append(lambda: radio_player.playing)        # and so does the radio
    downloader.night_only = bool(load_app_settings().get("downloads_night_only"))
    if not start_hidden or series_recordings.load_rules():
        load_guide()                   # while the start screen is shown; in the tray only when
                                       # series recordings need it
    i18n.load_language()
    reopen = None
    resume_radio = None    # (name, url, volume): continue the tray's radio in the window          # (content, category, dialog) when the player rebuilds itself (language change)
    hidden = start_hidden

    def go_to_tray_or_exit(radio_station=None):
        """Windows closed: True = keep running in the tray, False = exit the app.
        radio_station: (name, url, volume) the window was playing; it keeps playing."""
        if controller.tray_wanted() and not controller.exit_requested:
            controller.update_tray()
            if radio_station:
                radio_player.play(*radio_station)
                controller.notify(background.APP_NAME,
                                  T("📻 {name} keeps playing. Right-click the tray icon to stop it.",
                                    name=radio_station[0]))
            else:
                controller.tell_still_running()
            return True
        return False

    def tray_radio(command):
        """A radio command from the tray menu while the window is closed."""
        if command == "radio_stop":
            radio_player.stop()
            return
        _, name, url = command
        url = url or background_radio.find_url(name)
        if url:
            radio_player.play(name, url)
        else:
            controller.notify("Radio", T("\"{name}\" is no longer in the playlist.", name=name))

    try:
        while True:
            if hidden:
                # In the tray: recordings are reported as Windows notifications
                scheduler.notify = downloads.get().notify = controller.notify
                reminder_watch.notify = reminder_toast
                if not controller.hidden:
                    controller.hidden = True
                    controller.load_radio_favourites()     # also refreshes the menu
                command = controller.commands.get()
                if command == "exit":
                    return
                if command == "recordings":
                    background.open_recordings()
                    continue
                if command == "radio_stop" or isinstance(command, tuple):
                    tray_radio(command)
                    continue
                hidden = controller.hidden = False
                controller.refresh_menu()
                station = radio_player.stop()          # the window takes the radio over
                if station:
                    resume_radio = (*station, radio_player.volume)
                load_guide()
                continue
            scheduler.notify = downloads.get().notify = controller.notify if controller.icon else None
            reminder_watch.notify = reminder_toast if controller.icon else None
            theme.load()                        # it may have been changed in Settings
            if reopen:                          # language or theme changed: same mode, Settings open
                (content, category, dialog), reopen = reopen, None
                app = IPTVPlayer(initial_content=content, initial_category=category, open_dialog=dialog)
            elif resume_radio:                  # the radio played in the tray: go on in the window
                (name, url, volume), resume_radio = resume_radio, None
                app = IPTVPlayer(initial_content="Radio",
                                 open_item={"kind": "Radio", "key": url, "name": name})
                app.current_volume = volume
            else:
                app = IPTVPlayer(start_screen=True)
            # Show scheduler messages in the window while it is open
            notify = lambda title, msg, app=app: app.safe_after(0, lambda: app.show_auto_message(title, msg))
            scheduler.notify = updater.notify = downloads.get().notify = notify
            reminder_watch.notify = lambda reminder, app=app: app.safe_after(0, lambda: app.show_reminder(reminder))
            controller.watch(app, app.close_window)
            app.mainloop()
            app._stop_relay()                   # closed with ✕: free the shared address too
            scheduler.notify = updater.notify = downloads.get().notify = None
            reminder_watch.notify = None
            _closed_windows.append(app)
            reopen = app.reopen_with
            try:
                app.destroy()                   # (already gone when it was closed with ✕)
            except tk.TclError:
                pass
            release_tk_variables(app)           # after destroy: widgets still use them while closing
            if controller.exit_requested:
                return
            if not reopen:                      # ✕ or Exit on the start screen
                if go_to_tray_or_exit(getattr(app, "radio_handover", None)):
                    hidden = True
                    continue
                return
    finally:
        radio_player.release()
        scheduler.shutdown()
        downloader.stop()              # an unfinished download continues at the next start
        controller.stop_tray()
        lock.release()


DATA_KEY = r"Software\GloPaSaSe"          # DataFolder value, written by the installer


def data_folder():
    """Folder with the playlists, settings and Recordings/ (every data file is
    resolved relative to the working directory). The script uses its own folder; the installed
    GloPaSaSe.exe the folder chosen in the installer: [Data] Folder in GloPaSaSe.ini next to the
    exe, else HKCU\\Software\\GloPaSaSe\\DataFolder, else %LOCALAPPDATA%\\GloPaSaSe."""
    if not getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(__file__))
    import configparser
    ini = configparser.ConfigParser()
    try:                                 # Inno Setup writes it in the ANSI code page or UTF-16
        with open(os.path.join(os.path.dirname(sys.executable), "GloPaSaSe.ini"), "rb") as f:
            raw = f.read()
        if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
            text = raw.decode("utf-16")
        else:
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw.decode("mbcs")
        ini.read_string(text)
    except (OSError, configparser.Error):
        pass
    folder = ini.get("Data", "Folder", fallback="").strip()
    if folder:
        return folder
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, DATA_KEY) as key:
            folder = winreg.QueryValueEx(key, "DataFolder")[0]
        if folder:
            return folder
    except OSError:
        pass
    return os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "GloPaSaSe")


if __name__ == "__main__":
    if "--exit" in sys.argv:            # used by the installer/uninstaller: close a running copy
        if background.signal_running_copy("exit"):
            for _ in range(60):          # wait until it has stopped (lock released)
                time.sleep(0.25)
                if not background.signal_running_copy("ping"):
                    break
        sys.exit(0)
    # Data files are relative to the working directory; started with Windows it is not this folder
    folder = data_folder()
    os.makedirs(folder, exist_ok=True)
    os.chdir(folder)
    error_log.setup()                    # errors (login masked) to Logs\errors.log
    import app_icon
    app_icon.install()
    try:
        main(start_hidden="--background" in sys.argv)
    except Exception as e:
        error_log.error("Critical error", e)
        if getattr(sys, "frozen", False):            # no console to read it in: show it
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, f"{type(e).__name__}: {error_log.redact(e)}\n\n"
                                             f"Details: {error_log.log_path()}",
                                             "GloPaSaSe IPTV-Player", 0x10)
        if sys.stdin and sys.stdin.isatty():
            try:
                input("\nPress Enter to close...")
            except EOFError:
                pass