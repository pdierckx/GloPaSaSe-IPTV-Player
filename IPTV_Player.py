import json
import os
import sys
import threading
import time
import subprocess
from datetime import datetime, timedelta, timezone

import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
import requests
import vlc
from PIL import Image
import io

from recording_scheduler import (RecordingScheduler, current_occurrence, get_vlc_path, recording_sout,
                                 programme_schedule, covering_schedule, GUIDE_MARGIN_BEFORE, GUIDE_MARGIN_AFTER)
from epg import GUIDE, EPG_URL
import playlist_updater
from playlist_updater import PlaylistUpdater, classify, fetch_account_info, subscription_text
from poster_grid import PosterGrid, display_title
from playback_overlay import PlaybackOverlay
from channel_banner import ChannelBanner
from recordings_view import RecordingsView
from date_picker import DatePicker
from search_combo import SearchCombo
import theme
from theme import C
import stream_share
import background
from watch_history import WatchHistory, watch_key
from choice_dialog import ChoiceDialog
from playback_overlay import clock
from series_catalog import parse_episode
from series_view import SeriesView
from movie_view import MovieView
from series_catalog import group_series
from i18n import T, format_date
import i18n
import error_log
import provider_login


def resolution_label(width, height):
    """'1920×1080 FHD' for the bottom bar."""
    tag = "4K" if height >= 2000 else "QHD" if height >= 1440 else "FHD" if height >= 1000         else "HD" if height >= 700 else "SD"
    return f"{width}×{height} {tag}"


def list_title(content_type):
    """Title above the channel list: what it holds for this content type, translated."""
    icon, text = {"Movies": ("🎥", "Movies"), "Series": ("📺", "Series")}.get(content_type, ("📺", "Channels"))
    return f"{icon} {T(text)}"


def local_hm(dt):
    """Aware datetime -> local 'HH:MM'."""
    return dt.astimezone().strftime("%H:%M")


def open_recordings_folder():
    recordings_dir = os.path.join(os.getcwd(), "Recordings")
    os.makedirs(recordings_dir, exist_ok=True)
    if os.name == "nt":
        os.startfile(recordings_dir)


def release_tk_variables(window):
    """Unset every Tk variable (StringVar, BooleanVar, ...) of this window's interpreter now,
    on the main thread. Background threads (EPG refresh loop, workers) can hold the closed
    player a little longer; if the last reference went away there, Python would run
    Variable.__del__ on that thread and print "RuntimeError: main thread is not in main loop"."""
    import gc
    interp = window.tk
    for obj in gc.get_objects():
        if isinstance(obj, tk.Variable) and getattr(obj, "_tk", None) is interp:
            try:
                obj.__del__()
            except Exception:
                pass
            obj._tk = None              # makes the later __del__ (on any thread) a no-op


def cancel_pending_afters(widget):
    """Cancel every pending after() event of this Tk interpreter, so none fires on a
    destroyed window. Uses Tcl's `after cancel` directly instead of widget.after_cancel():
    after_cancel() also deletes the Python callback command, and when that callback was
    registered by a child widget (e.g. customtkinter hover/click animations) the child's
    later destroy() fails with "can't delete Tcl command". destroy() cleans up the
    callbacks itself."""
    for after_id in widget.tk.splitlist(widget.tk.call("after", "info")):
        try:
            widget.tk.call("after", "cancel", after_id)
        except tk.TclError:
            pass

theme.load()


class IPTVPlayer(ctk.CTk):

    def on_closing(self):
        self.running = False
        if self.player:
            self.player.stop()
        if hasattr(self, 'control_window') and self.control_window and self.control_window.winfo_exists():
            self.control_window.destroy()
        self.destroy()

    def go_home(self):
        """Close the player and return to the start screen (see the loop in __main__)."""
        self.return_home = True
        if self.is_fullscreen:
            self.exit_fullscreen()
        self.running = False
        self.playback_overlay.hide()
        self.channel_banner.hide()
        self._cancel_zap()
        self.save_progress()
        self._close_next_prompt()
        self._stop_relay()
        self._end_reconnect()
        self._live_watch = None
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

    # ====================== LOAD / SAVE ======================
    def load_favorites(self):
        if os.path.exists("favorites.json"):
            try:
                with open("favorites.json", "r", encoding="utf-8") as f:
                    self.favorites = set(json.load(f).get("favorites", []))
            except:
                self.favorites = set()

    def save_favorites(self):
        with open("favorites.json", "w", encoding="utf-8") as f:
            json.dump({"favorites": list(self.favorites)}, f)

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
                text = f.read()
            self.safe_after(0, lambda t=text: self.parse_and_show_channels(t))
            self.save_last_playlist(playlist=file_path)
        except Exception as e:
            #self.safe_after(0, lambda err=str(e): self.show_auto_message("Error", f"Could not load file:\n{err}"))
            error_message = T("Could not load file:\n{error}", error=e)
            self.safe_after(0, lambda err_msg=error_message: self.show_auto_message("Error", err_msg))


    def _fetch_playlist(self, url):
        try:
            r = requests.get(url, timeout=15)
            r.raise_for_status()
            text = r.text
            self.save_last_playlist(playlist=url)
            self.safe_after(0, lambda t=text: self.parse_and_show_channels(t))
        except Exception as e:
            self.safe_after(0, lambda err=str(e): self.show_auto_message("Error", T("Could not load playlist:\n{error}", error=err)))

    def load_epg(self, path_or_url, force=False):
        """Load the programme guide in the background (shared by all player windows, see epg.py)."""
        GUIDE.load_async(path_or_url, force=force)
        self.save_last_playlist(epg=path_or_url)

    def show_auto_message(self, title, message, duration_ms=1500):
        try:
            msg = ctk.CTkToplevel(self)
            msg.title(T(title))
            msg.geometry("400x150")
            ctk.CTkLabel(msg, text=message, wraplength=380).pack(pady=20, padx=20)
            msg.after(100, msg.lift)          # above a scheduler or settings window
            msg.after(duration_ms, msg.destroy)
        except:
            pass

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
        
    def set_content_type(self, content_type):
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
        else:  # Live
            return "movie" not in url and "vod" not in url and "series" not in url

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
        self.open_movie = movie
        self._show_page()

    def show_series_page(self, series):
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

    def _play_channel(self, ch, reconnect=False):
        """reconnect: the watchdog restarts the same live stream (_watch_live)."""
        if not reconnect:
            self._end_reconnect()
        prev = self.current_channel
        if not ch.get("recording"):
            self.open_recordings = False     # a channel/movie from the list: Stop no longer returns to the library
        if prev and prev.get("url") != ch.get("url") and self.is_live(prev) and self.is_live(ch):
            self.previous_channel = prev
        self.save_progress()                 # of what played until now
        self._close_next_prompt()
        self._ended_url = None
        self.current_channel = ch
        self.current_url = ch["url"]

        self.safe_after(0, self.clear_logo)
        self.safe_after(0, lambda: self.now_playing.configure(text=f"▶ {ch['name']}"))

        if ch.get("logo"):
            self.load_and_show_logo(ch["logo"])

        self.update_now_playing_with_epg()

        self.playback_overlay.hide()
        self.player.stop()
        media = self.vlc_instance.media_new(ch["url"])
        buffering_ms = int(self.buffering_var.get() or 800)
        media.add_option(f":network-caching={buffering_ms}")
        if self.share_relay:                # also send it to the iPad / other device (via the relay)
            media.add_option(stream_share.sout_option(self.share_relay.source_port))

        self.player.set_media(media)
        self.video_active = True
        self.last_played_url = ch["url"]
        self.show_video_area()
        self.player.set_hwnd(self.video_label.winfo_id())
        self.player.audio_set_volume(self.current_volume)
        self.player.play()
        self.stream_resolution = None
        self.safe_after(1000, lambda url=ch["url"]: self._poll_resolution(url))
        self._fill_share_window()           # its status line depends on whether video plays
        if reconnect:
            pass                             # the reconnect message stays on screen
        elif self.is_live(ch):
            self.show_channel_banner(ch)
        else:
            self.channel_banner.hide()
        self._live_watch = dict(url=ch["url"], bytes=0, last_progress=time.monotonic(), started=time.monotonic(),
                                attempt=self._live_watch["attempt"] if reconnect and self._live_watch else 0,
                                retry_job=None, healthy_since=None) if self.is_live(ch) else None

    # ---------- reconnect a live stream that drops or freezes ----------
    STALL_AFTER = 10        # s without new data while playing
    START_TIMEOUT = 15      # s for a (re)started stream to deliver its first data
    RECOVERED_AFTER = 5     # s of steady data before a reconnect counts as successful
    RETRY_DELAYS = (2, 4, 8, 15, 30)   # s before attempt 1, 2, ...; then every 30 s

    def _watch_live(self):
        """Every second: a live stream that ended, failed or stopped delivering data is
        restarted after a growing delay, until it plays again or the user stops/changes it."""
        self.safe_after(1000, self._watch_live)
        watch, ch = self._live_watch, self.current_channel
        if not (watch and self.video_active and ch and self.player and ch.get("url") == watch["url"]):
            return
        if watch["retry_job"] or self._zap_job:
            return                               # a retry is already waiting, or the user is zapping
        state = self.player.get_state()
        now = time.monotonic()
        if state == vlc.State.Paused:            # paused on purpose: not a drop
            watch["last_progress"] = now
            return
        media = self.player.get_media()
        received = 0
        if media:
            stats = vlc.MediaStats()
            if media.get_stats(stats):
                received = stats.demux_read_bytes or stats.read_bytes
        if received > watch["bytes"]:
            watch["bytes"] = received
            watch["last_progress"] = now
            if watch["attempt"]:
                watch["healthy_since"] = watch["healthy_since"] or now
                if now - watch["healthy_since"] >= self.RECOVERED_AFTER:
                    self._end_reconnect(recovered=True)
            return
        watch["healthy_since"] = None
        limit = self.START_TIMEOUT if watch["bytes"] == 0 else self.STALL_AFTER
        if state in (vlc.State.Ended, vlc.State.Error) or now - watch["last_progress"] >= limit:
            self._schedule_reconnect()

    def _schedule_reconnect(self):
        watch, ch = self._live_watch, self.current_channel
        delay = self.RETRY_DELAYS[min(watch["attempt"], len(self.RETRY_DELAYS) - 1)]
        watch["attempt"] += 1
        watch["retry_at"] = time.monotonic() + delay
        self._show_reconnect_status()

        def retry(url=ch["url"]):
            watch["retry_job"] = None
            if self.video_active and self.current_channel is ch and self._live_watch is watch:
                self._play_channel(ch, reconnect=True)
                self._show_reconnect_status(connecting=True)
        watch["retry_job"] = self.safe_after(delay * 1000, retry)
        self._tick_reconnect_status()

    def _tick_reconnect_status(self):
        """Count the seconds down in the message until the next attempt."""
        watch = self._live_watch
        if watch and watch["retry_job"]:
            self._show_reconnect_status()
            self.safe_after(1000, self._tick_reconnect_status)

    def _show_reconnect_status(self, connecting=False):
        watch, ch = self._live_watch, self.current_channel
        if not (watch and ch):
            return
        if connecting:
            detail = T("Connecting again… (attempt {attempt})", attempt=watch["attempt"])
        else:
            seconds = max(1, round(watch["retry_at"] - time.monotonic()))
            detail = T("Trying again in {seconds} s (attempt {attempt})", seconds=seconds, attempt=watch["attempt"])
        self.video_label.configure(text="⟳  " + T("Reconnecting…") + "\n\n" + detail)   # seen once VLC's picture is gone
        self.channel_banner.show("⟳ " + T("The stream stopped"), ch["name"], detail,
                                 T("This happens with IPTV now and then; it reconnects by itself."),
                                 T("Stop or choose another channel to cancel."), hide_after=None)
        self.now_playing.configure(text=f"⟳ {ch['name']}   |   {detail}")

    def _end_reconnect(self, recovered=False):
        """Cancel a waiting retry (channel change, Stop) or finish a successful reconnect."""
        watch = self._live_watch
        if not watch:
            return
        if watch.get("retry_job"):
            try:
                self.after_cancel(watch["retry_job"])
            except tk.TclError:
                pass
            watch["retry_job"] = None
        if watch["attempt"]:
            watch["attempt"] = 0
            watch["healthy_since"] = None
            self.video_label.configure(text=T("Select a channel to start watching"))
            if recovered and self.current_channel:
                self.channel_banner.show("✓ " + T("Reconnected"), self.current_channel["name"], hide_after=2500)
                self.update_now_playing_with_epg()
            else:
                self.channel_banner.hide()

    def _poll_resolution(self, url):
        """Read the video size from VLC once the stream has started (it is (0, 0) until the
        first frame) and keep checking every few seconds: adaptive streams can switch quality."""
        if not self.video_active or self.current_url != url or not self.player:
            return
        try:
            width, height = self.player.video_get_size(0)
        except Exception:                     # no video track (yet), e.g. a radio stream
            width = height = 0
        size = (width, height) if width and height else None
        if size and size != self.stream_resolution:
            self.stream_resolution = size
            self.update_now_playing_with_epg()
        self.safe_after(1000 if size is None else 5000, lambda: self._poll_resolution(url))


    def clear_logo(self):
        try:
            self.now_playing.configure(image=self.empty_image, compound="left")
        except:
            pass

    def load_and_show_logo(self, logo_url):
        if logo_url in self.logo_cache:
            self.safe_after(0, lambda img=self.logo_cache[logo_url]: self.now_playing.configure(image=img, compound="left"))
            return
        threading.Thread(target=self._download_logo, args=(logo_url,), daemon=True).start()

    def _download_logo(self, logo_url):
        try:
            r = requests.get(logo_url, timeout=8)
            if r.status_code == 200:
                pil_img = Image.open(io.BytesIO(r.content)).resize((28, 28))
                ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(28, 28))
                self.logo_cache[logo_url] = ctk_img
                self.safe_after(0, lambda img=ctk_img: self.now_playing.configure(image=img, compound="left"))
        except:
            pass

    # ====================== OTHER METHODS (unchanged but included) ======================
    def toggle_controls(self):
        if hasattr(self, 'control_window') and self.control_window and self.control_window.winfo_exists():
            if self.control_hidden:
                self.control_window.deiconify()
                self.control_hidden = False
                self.set_bar_text(self.show_controls_btn, "Hide Controls")
            else:
                self.control_window.withdraw()
                self.control_hidden = True
                self.set_bar_text(self.show_controls_btn, "Show Controls")
        else:
            self.show_movie_controls()
            self.set_bar_text(self.show_controls_btn, "Hide Controls")

    def show_movie_controls(self):
        if hasattr(self, 'control_window') and self.control_window and self.control_window.winfo_exists():
            if self.control_hidden:
                self.control_window.deiconify()
                self.control_hidden = False
            self.update_controls_title()
            self.control_window.lift()
            return

        self.control_window = ctk.CTkToplevel(self)
        self.control_window.title("🎬 " + T("Controls"))
        self.control_window.geometry("540x210")
        self.control_window.resizable(False, False)
        self.control_hidden = False

        self.title_label = ctk.CTkLabel(self.control_window, text="", font=ctk.CTkFont(size=14, weight="bold"))
        self.title_label.pack(pady=10)

        btn_frame = ctk.CTkFrame(self.control_window)
        btn_frame.pack(pady=8)

        ctk.CTkButton(btn_frame, text="⏪ " + T("Rewind 10s"), width=120, command=lambda: self.seek_relative(-10)).pack(side="left", padx=6)
        self.pause_btn = ctk.CTkButton(btn_frame, text="⏸ " + T("Pause"), width=120, fg_color="#FF9800", command=self.toggle_pause)
        self.pause_btn.pack(side="left", padx=6)
        ctk.CTkButton(btn_frame, text="⏩ " + T("Forward 10s"), width=120, command=lambda: self.seek_relative(10)).pack(side="left", padx=6)

        self.volume_label = ctk.CTkLabel(self.control_window, text=T("Volume: {volume}%", volume=self.current_volume))
        self.volume_label.pack(pady=5)

        bottom_frame = ctk.CTkFrame(self.control_window)
        bottom_frame.pack(pady=12)

        ctk.CTkButton(bottom_frame, text="⏹ " + T("Stop"), fg_color="#f44336", width=140, command=self.stop_playback).pack(side="left", padx=10)
        ctk.CTkButton(bottom_frame, text=T("Close Controls"), width=140, command=self.hide_controls).pack(side="left", padx=10)

        self.update_controls_title()

    def update_controls_title(self):
        if hasattr(self, 'control_window') and self.control_window and self.control_window.winfo_exists() and self.title_label:
            title_text = self.current_channel["name"] if self.current_channel else T("Play")
            self.title_label.configure(text=title_text)

    def hide_controls(self):
        if hasattr(self, 'control_window') and self.control_window and self.control_window.winfo_exists():
            self.control_window.withdraw()
            self.control_hidden = True

    def toggle_pause(self):
        if not self.player.get_media(): return
        if self.player.is_playing():
            self.player.pause()
            if hasattr(self, 'pause_btn') and self.pause_btn and self.pause_btn.winfo_exists():
                self.pause_btn.configure(text="▶ " + T("Play"), fg_color="#4CAF50")
        else:
            self.player.play()
            if hasattr(self, 'pause_btn') and self.pause_btn and self.pause_btn.winfo_exists():
                self.pause_btn.configure(text="⏸ " + T("Pause"), fg_color="#FF9800")

    def seek_relative(self, seconds: int):
        if not self.player.get_media(): return
        current = self.player.get_time()
        new_time = max(0, current + seconds * 1000)
        self.player.set_time(new_time)

    def show_more_menu(self):
        """Open the ⋯ More menu just above its button (the bar sits at the bottom of the window)."""
        self.more_menu.update_idletasks()
        x = self.more_btn.winfo_rootx()
        y = self.more_btn.winfo_rooty() - self.more_menu.winfo_reqheight() - 4
        try:
            self.more_menu.tk_popup(x, y)
        finally:
            self.more_menu.grab_release()

    # ---------- bottom bar button style ----------
    def apply_bar_style(self, style):
        """'both' (icon + text), 'icons' (icon only, text as tooltip) or 'text'."""
        if style not in BAR_STYLES.values():
            style = "both"
        self.bar_style = style
        for button in self._bar_buttons:
            self._render_bar_button(button)

    def set_bar_text(self, button, text):
        self._bar_buttons[button][1] = text
        self._render_bar_button(button)

    def _render_bar_button(self, button):
        icon, text, width = self._bar_buttons[button]
        text = T(text)
        if self.bar_style == "icons":
            button.configure(text=icon, width=44, font=ctk.CTkFont(size=17))
            self._bar_tooltips[button].text = text
        else:
            label = text if self.bar_style == "text" else f"{icon} {text}"
            # translated labels can be longer than the English ones the widths were made for
            extra = max(0, len(text) - len(self._bar_buttons[button][1])) * 8
            button.configure(text=label, width=width - (15 if self.bar_style == "text" else 0) + extra,
                             font=ctk.CTkFont(size=13))
            self._bar_tooltips[button].text = ""

    def build_bottom_bar_settings(self, parent):
        section = ctk.CTkFrame(parent)
        section.pack(fill="x", padx=30, pady=(0, 8))
        ctk.CTkLabel(section, text=T("Bottom bar buttons"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(side="left", padx=12, pady=10)
        names = {T(name): value for name, value in BAR_STYLES.items()}    # shown name -> style
        current = next(name for name, value in names.items() if value == self.bar_style)
        choice = ctk.StringVar(value=current)

        def changed(name):
            self.apply_bar_style(names[name])
            save_app_setting("bottom_bar_style", names[name])

        ctk.CTkSegmentedButton(section, values=list(names), variable=choice,
                               command=changed).pack(side="left", padx=12, pady=10)

    # ---------- interface language ----------
    def build_language_settings(self, parent):
        section = ctk.CTkFrame(parent)
        section.pack(fill="x", padx=30, pady=(0, 8))
        ctk.CTkLabel(section, text=T("Language"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(side="left", padx=12, pady=10)
        codes = {name: code for code, name in i18n.LANGUAGES.items()}
        choice = ctk.StringVar(value=i18n.LANGUAGES[i18n.get_language()])
        ctk.CTkSegmentedButton(section, values=list(codes), variable=choice,
                               command=lambda name: self.change_language(codes[name])).pack(
            side="left", padx=12, pady=10)

    def change_language(self, code):
        """Save the language and rebuild the player in it."""
        if code == i18n.get_language():
            return
        i18n.save_language(code)
        self.rebuild_with_settings()

    # ---------- background mode (background.py) ----------
    def build_background_settings(self, parent):
        section = ctk.CTkFrame(parent)
        section.pack(fill="x", padx=30, pady=(0, 8))
        ctk.CTkLabel(section, text=T("Background"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=12, pady=(8, 2))
        tray_var = ctk.BooleanVar(value=background.keep_in_tray())
        start_var = ctk.BooleanVar(value=background.autostart_enabled())
        status = ctk.CTkLabel(section, text="", text_color=C.text_muted, anchor="w", justify="left",
                              wraplength=600, font=ctk.CTkFont(size=12))

        def tray_changed():
            background.set_keep_in_tray(tray_var.get())
            start_var.set(background.autostart_enabled())     # switched off with the tray
            show_status()

        def start_changed():
            try:
                if start_var.get():
                    background.set_keep_in_tray(True)
                    tray_var.set(True)
                background.set_autostart(start_var.get())
            except OSError as e:
                start_var.set(background.autostart_enabled())
                status.configure(text=T("Could not change the Windows start-up entry ({error})",
                                        error=type(e).__name__), text_color=C.error)
                return
            show_status()

        def show_status():
            if start_var.get():
                text = T("Starts in the tray when you sign in to Windows. Recordings are saved in {folder}.",
                         folder=os.path.join(os.getcwd(), "Recordings"))
            elif tray_var.get():
                text = T("Closing the windows leaves the app in the tray (bottom right). "
                         "Right-click its icon to exit.")
            else:
                text = T("Scheduled recordings only happen while the app is open.")
            status.configure(text=text, text_color=C.text_muted)

        ctk.CTkSwitch(section, text=T("Keep running in the tray after closing, so scheduled recordings still happen"),
                      variable=tray_var, command=tray_changed).pack(anchor="w", padx=12, pady=3)
        ctk.CTkSwitch(section, text=T("Start with Windows (in the tray)"),
                      variable=start_var, command=start_changed).pack(anchor="w", padx=12, pady=3)
        status.pack(anchor="w", fill="x", padx=12, pady=(2, 8))
        show_status()

    # ---------- colour theme ----------
    def build_theme_settings(self, parent):
        section = ctk.CTkFrame(parent)
        section.pack(fill="x", padx=30, pady=(0, 8))
        ctk.CTkLabel(section, text=T("Theme"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(side="left", padx=12, pady=10)
        names = {T(name): name for name in theme.THEMES}       # shown name -> theme key
        choice = ctk.StringVar(value=T(C.name))
        ctk.CTkSegmentedButton(section, values=list(names), variable=choice,
                               command=lambda name: self.change_theme(names[name])).pack(
            side="left", padx=12, pady=10)

    def change_theme(self, name):
        """Save the theme and rebuild the player in it (widgets take their colours when created)."""
        if name == C.name:
            return
        theme.save_theme(name)
        self.rebuild_with_settings()

    def rebuild_with_settings(self):
        """main() opens a new player window in the same mode and category, with Settings
        open again (after a language or theme change)."""
        self.reopen_with = (self.current_content_type, self.current_category,
                            "settings_only" if self.settings_only else "settings")
        self.go_home()

    def stop_playback(self):
        self._end_reconnect()
        self._live_watch = None
        self.save_progress()
        self._close_next_prompt()
        self._cancel_zap()
        self.channel_banner.hide()
        if self.player:
            self.player.stop()
        self.video_active = False
        self.stream_resolution = None
        self.playback_overlay.hide()
        # Forget the channel too, otherwise epg_updater_loop puts "▶ name | Now: …" back
        self.current_channel = None
        self.current_url = ""
        self.clear_logo()
        self.refresh_poster_grid()
        try:
            self.now_playing.configure(text=T("Nothing playing yet"))
        except:
            pass
        self.hide_controls()
        self._fill_share_window()

    def record_in_vlc(self):
        if not self.current_url or not self.current_channel:
            self.show_auto_message("Warning", T("Play a channel first."))
            return
        recordings_dir = os.path.join(os.getcwd(), "Recordings")
        os.makedirs(recordings_dir, exist_ok=True)
        safe_name = "".join(c for c in self.current_channel['name'] if c.isalnum() or c in " -_").strip()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{safe_name}_{timestamp}.ts"
        filepath = os.path.join(recordings_dir, filename)

        vlc_path = self.get_vlc_path()
        if not vlc_path:
            self.show_auto_message("Error", T("VLC executable not found."))
            return
        try:
            cmd = [vlc_path, self.current_url, "--sout", recording_sout(filepath), "--sout-keep", "--no-video-title-show", "--quiet"]
            subprocess.Popen(cmd)
            self.show_auto_message("Recording Started", T("Recording started!\nFile: {file}", file=filepath))
        except Exception as e:
            self.show_auto_message("Error", T("Could not start recording:\n{error}", error=e))

    def get_vlc_path(self):
        return get_vlc_path()

    def toggle_favorite(self):
        if not self.current_channel: return
        name = self.current_channel["name"]
        if name in self.favorites:
            self.favorites.remove(name)
        else:
            self.favorites.add(name)
        self.save_favorites()
        self.filter_channels()

    def copy_url(self):
        if self.current_url:
            self.clipboard_clear()
            self.clipboard_append(self.current_url)
            self.show_auto_message("Copied", T("Stream URL copied!"))

    # ---------- share the video with an iPad / other device (stream_share.py) ----------
    def show_share_window(self):
        if self.share_window and self.share_window.winfo_exists():
            self.share_window.lift()
            return
        win = ctk.CTkToplevel(self)
        self.share_window = win
        win.title("📱 " + T("Share to iPad / device"))
        win.geometry("560x300")             # height set by _fill_share_window
        win.resizable(False, False)
        win.transient(self)
        win.after(100, win.lift)
        self._fill_share_window()

    def _fill_share_window(self):
        win = self.share_window
        if not (win and win.winfo_exists()):
            return
        for child in win.winfo_children():
            child.destroy()
        ctk.CTkLabel(win, text="📱 " + T("Share to iPad / device"),
                     font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(18, 6))
        buttons = ctk.CTkFrame(win, fg_color="transparent")
        if not self.share_relay:
            ctk.CTkLabel(win, text=T("Send the video playing here to an iPad, iPhone or other device "
                                     "with VLC, on your home network."),
                         wraplength=480, justify="left").pack(padx=30, pady=(10, 20))
            buttons.pack(pady=10)
            ctk.CTkButton(buttons, text="▶ " + T("Start sharing"), width=160,
                          command=self.start_sharing).pack(side="left", padx=8)
        else:
            url = stream_share.stream_url(self.share_relay.port)
            if self.video_active:
                status, colour = T("Sharing: the video playing here is also sent to your network."), C.ok
            else:
                status, colour = T("Sharing is on: it starts with the next video you play."), C.text_muted
            ctk.CTkLabel(win, text=status, text_color=colour, wraplength=480).pack(padx=30, pady=(0, 2))
            self._share_devices_label = ctk.CTkLabel(win, text="", text_color=C.text_muted,
                                                     font=ctk.CTkFont(size=12))
            self._share_devices_label.pack(pady=(0, 8))
            self._update_share_devices()
            qr = stream_share.qr_image(stream_share.vlc_link(url))
            if qr:
                self._share_qr = ctk.CTkImage(light_image=qr, dark_image=qr, size=qr.size)
                ctk.CTkLabel(win, text="", image=self._share_qr).pack(pady=(4, 2))
                ctk.CTkLabel(win, text=T("Scan with the iPad camera to open the stream in VLC"),
                             text_color=C.text_muted, font=ctk.CTkFont(size=12)).pack()
            row = ctk.CTkFrame(win, fg_color="transparent")
            row.pack(pady=(12, 6))
            entry = ctk.CTkEntry(row, width=330, font=ctk.CTkFont(size=15, weight="bold"), justify="center")
            entry.insert(0, url)
            entry.configure(state="readonly")
            entry.pack(side="left", padx=(0, 8))

            def copy():
                self.clipboard_clear()
                self.clipboard_append(url)
            ctk.CTkButton(row, text="📋 " + T("Copy"), width=90, fg_color=C.button,
                          hover_color=C.button_hover, text_color=C.text, command=copy).pack(side="left")
            open_it = (T("Scan the QR code, or in VLC tap Network → Open Network Stream and enter the address above.")
                       if qr else T("In VLC tap Network → Open Network Stream and enter the address above."))
            steps = "\n".join((
                "1. " + T("Install VLC for iOS from the App Store."),
                "2. " + T("Connect the iPad to the same Wi-Fi network as this PC."),
                "3. " + open_it,
                "4. " + T("Change channels here as you like: the address stays the same and the iPad "
                          "continues with the new channel after a short pause."),
            ))
            ctk.CTkLabel(win, text=steps, justify="left", anchor="w", wraplength=500).pack(
                fill="x", padx=30, pady=(10, 6))
            ctk.CTkLabel(win, text=T("The first time, Windows may ask whether Python may accept network "
                                     "connections: allow it for private networks."),
                         text_color=C.text_muted, font=ctk.CTkFont(size=12), justify="left", anchor="w",
                         wraplength=500).pack(fill="x", padx=30)
            buttons.pack(pady=14)
            ctk.CTkButton(buttons, text="⏹ " + T("Stop sharing"), width=160, fg_color="red",
                          hover_color="#cc0000", command=self.stop_sharing).pack(side="left", padx=8)
        ctk.CTkButton(buttons, text=T("Close"), width=110, command=win.destroy).pack(side="left", padx=8)
        # fit the height to the content (with or without QR code); CTk scales geometry itself
        win.update_idletasks()
        scaling = ctk.ScalingTracker.get_window_scaling(win)
        win.geometry(f"560x{int(win.winfo_reqheight() / scaling) + 10}")

    def _update_share_devices(self):
        """'N devices watching' in the share window, refreshed every 2 s while it is open."""
        label = getattr(self, "_share_devices_label", None)
        if not (self.share_relay and label and label.winfo_exists()):
            return
        count = self.share_relay.client_count
        label.configure(text=T("No device connected yet") if count == 0 else
                        T("1 device watching") if count == 1 else T("{count} devices watching", count=count))
        label.after(2000, self._update_share_devices)

    def start_sharing(self):
        port = stream_share.free_port()
        relay = stream_share.Relay(port) if port else None
        try:
            if relay:
                relay.start()
        except OSError:
            relay = None
        if relay is None:
            self.show_auto_message("Warning", T("No free network port ({first}–{last}) for sharing.",
                                                first=stream_share.PORTS[0], last=stream_share.PORTS[-1]))
            return
        self.share_relay = relay
        self._after_share_change()

    def stop_sharing(self):
        self._stop_relay()
        self._after_share_change()

    def _stop_relay(self):
        """Close the shared address (devices' streams end). Also when the player closes."""
        if self.share_relay:
            self.share_relay.stop()
            self.share_relay = None

    def _after_share_change(self):
        """Play the current video again so the change takes effect (VLC sets the output up when it
        opens a stream); a movie or episode continues where it was. Then update menu and window."""
        if self.video_active and self.current_channel and self.player:
            position = 0
            if self.current_content_type != "Live" and self.player.is_seekable():
                position = self.player.get_time()
            self._play_channel(self.current_channel)
            if position > 0:
                self._seek_when_playing(position)
        label = "📱  " + T("Share to iPad / device") + ("  ✓" if self.share_relay else "")
        self.more_menu.entryconfigure(self.more_menu.index("end"), label=label)
        self._fill_share_window()

    # ---------- watch progress: continue where you left off, next episode ----------
    def play_vod(self, item, start_ms=0):
        """Play a movie or episode, from start_ms if given (the movie page's Continue button)."""
        self._play_channel(item)
        if start_ms > 0:
            self._seek_when_playing(start_ms)

    def play_episode(self, episode):
        """An episode from the series page: ask first if it was left off halfway."""
        position = self.history.resume_position(episode["url"])
        if not position:
            self.play_vod(episode)
            return
        length = (self.history.get(episode["url"]) or {}).get("length") or 0
        where = (T("You stopped at {time} of {length}.", time=clock(position), length=clock(length))
                 if length else T("You stopped at {time}.", time=clock(position)))
        ChoiceDialog(self, T("Continue watching?"), self.episode_title(episode) + "\n" + where,
                     [("▶ " + T("Continue"), lambda: self.play_vod(episode, position)),
                      ("⟲ " + T("From the start"), lambda: self.play_vod(episode, 0))])

    @staticmethod
    def episode_title(episode):
        series, season, number, rest = parse_episode(episode)
        if not (season or number):
            return display_title(episode["name"])
        text = display_title(series) + "\n" + T("Season {season} · Episode {episode}", season=season, episode=number)
        return text + (f" · {rest}" if rest else "")

    def save_progress(self):
        """Remember where the playing movie/episode is (not for live channels)."""
        ch = self.current_channel
        if not (ch and self.player and self.video_active and watch_key(ch.get("url"))):
            return
        if self._ended_url == ch["url"]:
            return                           # already marked watched at its end
        try:
            position, length = self.player.get_time(), self.player.get_length()
        except Exception:
            return
        if position and position > 0 and self.history.update(ch["url"], ch["name"], position, length):
            self.history.save()

    def _track_progress(self):
        """Every second: notice the end of a movie/episode; save the position every 10 s."""
        self.safe_after(1000, self._track_progress)
        ch = self.current_channel
        if self.video_active and ch and ch.get("recording") and self.player:
            if self.player.get_state() == vlc.State.Ended:
                self.stop_playback()         # back to the recordings library
            return
        if not (self.video_active and ch and self.player and watch_key(ch.get("url"))):
            return
        state = self.player.get_state()
        if state == vlc.State.Ended:
            if self._ended_url != ch["url"]:
                self._ended_url = ch["url"]
                self.on_vod_ended(ch)
            return
        if state in (vlc.State.Playing, vlc.State.Paused):
            self._progress_ticks += 1
            if self._progress_ticks % 10 == 0:
                self.save_progress()

    def on_vod_ended(self, ch):
        self.history.mark_finished(ch["url"], ch["name"])
        self.history.save()
        following = self.next_episode(ch)
        if following is None:
            self.stop_playback()             # back to the movie or series page
            return
        self._next_prompt = ChoiceDialog(
            self, T("Next episode"), self.episode_title(following),
            [("▶ " + T("Play now"), lambda: self.play_vod(following, self.history.resume_position(following["url"]))),
             ("✕ " + T("Stop"), self.stop_playback)],
            on_cancel=self.stop_playback, countdown=10, countdown_text=T("Starts in {seconds} s"))

    def next_episode(self, ch):
        """The episode after `ch` in the open series (next season too), or None."""
        series = self.open_series
        if not series:
            return None
        urls = [ep.get("url") for ep in series["episodes"]]
        if ch.get("url") not in urls:
            return None
        index = urls.index(ch["url"]) + 1
        return series["episodes"][index] if index < len(urls) else None

    def _close_next_prompt(self):
        prompt, self._next_prompt = self._next_prompt, None
        if prompt is not None and prompt.winfo_exists():
            prompt.close()

    def _seek_when_playing(self, ms, tries=20):
        if not self.player:
            return
        if self.player.get_state() == vlc.State.Playing and self.player.is_seekable():
            self.player.set_time(ms)
        elif tries:
            self.safe_after(500, lambda: self._seek_when_playing(ms, tries - 1))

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
        modal = ctk.CTkToplevel(self)
        modal.title(T("EPG - {channel}", channel=channel["name"]))
        modal.geometry("900x700")
        modal.transient(self)
        ctk.CTkLabel(modal, text=T("Click a programme to record it"), text_color=C.text_muted).pack(pady=(10, 0))
        text = tk.Text(modal, wrap="word", font=("Segoe UI", 11), bg=C.panel, fg=C.text,
                       relief="flat", padx=15, pady=10, highlightthickness=0, cursor="arrow")
        text.pack(fill="both", expand=True, padx=15, pady=(6, 15))
        text.tag_configure("day", font=("Segoe UI", 13, "bold"), foreground=C.highlight, spacing1=12, spacing3=4)
        text.tag_configure("time", font=("Consolas", 11), foreground=C.text_muted)
        text.tag_configure("title", font=("Segoe UI", 11, "bold"))
        text.tag_configure("now", background=C.accent, foreground=C.accent_text)
        text.tag_configure("rec", foreground="#ff4444", font=("Segoe UI", 11, "bold"))
        text.tag_configure("desc", foreground=C.text_muted, lmargin1=110, lmargin2=110, spacing3=6)

        def render():
            top = text.yview()[0]
            text.configure(state="normal")
            text.delete("1.0", "end")
            now = datetime.now(timezone.utc)
            last_day = None
            for i, p in enumerate(GUIDE.upcoming(channel, now)):
                start = p.start.astimezone()
                day = format_date(start, "day")
                if day != last_day:
                    text.insert("end", day + "\n", "day")
                    last_day = day
                tag = f"prog{i}"                 # everything of one programme: clickable together
                is_now = p.start <= now < p.stop
                extra = ("now",) if is_now else ()
                text.insert("end", f"{local_hm(p.start)} – {local_hm(p.stop)}   ", ("time", tag) + extra)
                if self.programme_recording(channel, p):
                    text.insert("end", "⏺ ", ("rec", tag))
                text.insert("end", p.title + ("   ● " + T("NOW") if is_now else "") + "\n", ("title", tag) + extra)
                if p.desc:
                    text.insert("end", p.desc + "\n", ("desc", tag))
                text.tag_bind(tag, "<Button-1>", lambda e, p=p: self.programme_menu(e, channel, p, render))
                text.tag_bind(tag, "<Enter>", lambda e: text.configure(cursor="hand2"))
                text.tag_bind(tag, "<Leave>", lambda e: text.configure(cursor="arrow"))
            text.configure(state="disabled")
            text.yview_moveto(top)
        render()

    def show_graphical_epg(self):
        channel = self.current_channel
        problem = self.epg_unavailable_message(channel)
        if problem:
            self.show_auto_message("EPG", problem)
            return

        modal = ctk.CTkToplevel(self)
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
        """The schedule that records this programme (it covers its listed times), or None."""
        return covering_schedule(self.schedules, channel["name"],
                                 programme.start.astimezone().replace(tzinfo=None),
                                 programme.stop.astimezone().replace(tzinfo=None))

    def programme_menu(self, event, channel, programme, redraw):
        """Pop-up menu at the click: record the programme, or cancel its recording."""
        menu = tk.Menu(self, tearoff=0, bg=C.panel, fg=C.text, activebackground=C.accent,
                       activeforeground=C.accent_text, font=("Segoe UI", 11))
        times = f"{local_hm(programme.start)}–{local_hm(programme.stop)}"
        existing = self.programme_recording(channel, programme)
        if existing is None:
            menu.add_command(label="⏺  " + T("Record \"{title}\" ({times})", title=programme.title, times=times),
                             command=lambda: (self.record_programme(channel, programme), redraw()))
        elif existing.get("title"):
            menu.add_command(label="✕  " + T("Cancel the recording of \"{title}\"", title=existing["title"]),
                             command=lambda: (self.cancel_schedule(existing), redraw()))
        else:                                   # covered by a schedule made in the scheduler
            menu.add_command(label="⏺  " + T("Already recorded by a scheduled recording"), state="disabled")
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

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

    def parse_and_show_channels(self, m3u_text):
        self.channels = []
        current = None
        for line in m3u_text.splitlines():
            line = line.strip()
            if line.startswith("#EXTINF:"):
                current = {}
                current["name"] = line.split(",")[-1].strip()
                logo = line.split('tvg-logo="')[-1].split('"')[0] if 'tvg-logo="' in line else None
                current["logo"] = logo
                group = line.split('group-title="')[-1].split('"')[0] if 'group-title="' in line else "Uncategorized"
                current["group"] = group
                tvg_id = line.split('tvg-id="')[-1].split('"')[0] if 'tvg-id="' in line else None
                current["tvg_id"] = tvg_id
            elif line and not line.startswith("#") and current:
                current["url"] = line
                self.channels.append(current)
                current = None
        self.safe_after(0, self.update_channel_list_and_filter)

    def update_channel_list_and_filter(self):
        content_channels = [ch for ch in self.channels if self.channel_matches_content_type(ch)]
        groups = sorted(set(ch["group"] for ch in content_channels))
        self.groups = ["All", "Favorites"] + groups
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
        or a series' page."""
        if item["kind"] == "Series":
            series = next((s for s in self._series_groups() if s["name"] == item["key"]), None)
            if series:
                self._select_list_item(series)
                self.show_series_page(series)
                return
        else:
            channel = next((ch for ch in self.filtered_channels if ch.get("url") == item["key"]), None)
            if channel:
                self._select_list_item(channel)
                if item["kind"] == "Live":
                    self._play_channel(channel)
                else:
                    self.show_movie_page(channel)
                return
        self.show_auto_message("Search", T("\"{name}\" is no longer in the playlist.", name=item["name"]),
                               duration_ms=3500)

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
        for group in self.groups:
            self.category_list.insert(tk.END, T(group) if group in ("All", "Favorites") else group)
        if self.current_category in self.groups:
            index = self.groups.index(self.current_category)
            self.category_list.selection_set(index)
            self.category_list.see(index)

    def on_category_selected(self, event=None):
        selection = self.category_list.curselection()
        if selection:
            self.select_category(self.groups[selection[0]])

    def select_category(self, category):
        self.current_category = category
        self.filter_channels()

    def filter_channels(self):
        term = self.search_entry.get().lower().strip()
        cat = self.current_category
        self.filtered_channels = []
        self.channel_list.delete(0, tk.END)

        for ch in self.channels:
            if not self.channel_matches_content_type(ch):
                continue
            if cat == "Favorites" and ch["name"] not in self.favorites:
                continue
            if cat != "All" and cat != "Favorites" and ch["group"] != cat:
                continue
            if term and term not in ch["name"].lower():
                continue

            self.filtered_channels.append(ch)
        if self.current_content_type == "Series":
            # One row per series (265k episodes -> ~9k series); the series page lists the episodes
            self.list_items = self._series_groups()
            labels = [("⭐ " if any(ep["name"] in self.favorites for ep in series["episodes"]) else "")
                      + series["name"] for series in self.list_items]
        else:
            self.list_items = self.filtered_channels
            labels = [("⭐ " if ch["name"] in self.favorites else "") + ch["name"]
                      for ch in self.filtered_channels]
        # One insert call: inserting 265k rows one by one took ~35 s, in bulk ~4 s
        if labels:
            self.channel_list.insert(tk.END, *labels)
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
            self.poster_grid.show(self._series_groups() if items is None else group_series(source),
                                  noun="series")
        else:
            self.poster_grid.show(source, noun="movies")

    def show_video_area(self):
        self._set_video_area(self.video_label)

    def _set_video_area(self, widget):
        """Pack exactly one of video_label / poster_grid / series_view / movie_view in the video area."""
        if self._video_area_widget is widget:
            return
        for other in (self.video_label, self.poster_grid, self.series_view, self.movie_view, self.recordings_view):
            if other is not widget:
                other.pack_forget()
        widget.pack(fill="both", expand=True)
        self._video_area_widget = widget
        if widget is self.video_label:
            self.update_idletasks()     # map the label before VLC gets its window handle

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
        return not channel.get("recording") and classify(channel.get("url", "")) == "Live"

    def ask(self, title, text, yes_text, on_yes):
        ChoiceDialog(self, title, text, [(yes_text, on_yes), (T("Cancel"), lambda: None)])

    def schedule_filter(self, event=None):
        """Re-filter shortly after typing stops instead of on every key (big lists take seconds)."""
        if getattr(self, "_filter_job", None):
            self.after_cancel(self._filter_job)
        self._filter_job = self.after(300, self._run_scheduled_filter)

    def _run_scheduled_filter(self):
        self._filter_job = None
        self.filter_channels()

    # ====================== SUBTITLES & AUDIO ======================
    def show_subtitles_menu(self):
        if not self.player.get_media():
            self.show_auto_message("Warning", T("Play a channel first."))
            return

        dialog = ctk.CTkToplevel(self)
        dialog.title(T("Subtitle Track Selection"))
        dialog.geometry("460x420")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        ctk.CTkLabel(dialog, text=T("Available Subtitle Tracks"), font=ctk.CTkFont(size=18, weight="bold")).pack(pady=15)

        try:
            tracks = self.player.video_get_spu_description()
            if not tracks:
                self.show_auto_message("Info", T("No subtitle tracks available"))
                dialog.destroy()
                return

            listbox = tk.Listbox(dialog, font=("Consolas", 11), height=14)
            track_map = []
            for track_id, track_name in tracks:
                name = track_name.decode('utf-8', errors='ignore') if isinstance(track_name, bytes) else str(track_name)
                listbox.insert(tk.END, T("Track {id}: {name}", id=track_id, name=name))
                track_map.append(track_id)
            listbox.pack(fill="both", expand=True, padx=20, pady=(0, 15))

            def safe_destroy():
                try:
                    dialog.grab_release()
                except:
                    pass
                dialog.after(10, dialog.destroy)

            def select_and_close():
                sel = listbox.curselection()
                if sel:
                    track_id = track_map[sel[0]]
                    self.player.video_set_spu(track_id)
                    self.show_auto_message("Info", T("Subtitle track {id} selected", id=track_id))
                safe_destroy()

            listbox.bind("<Double-Button-1>", lambda e: select_and_close())

            btn_frame = ctk.CTkFrame(dialog)
            btn_frame.pack(pady=15, padx=20, fill="x")
            ctk.CTkButton(btn_frame, text=T("Select Subtitle Track"), 
                          font=ctk.CTkFont(size=14, weight="bold"),
                          height=40, command=select_and_close).pack(fill="x", padx=20)

        except Exception as e:
            self.show_auto_message("Warning", T("Error getting subtitle tracks:\n{error}", error=e))
            dialog.destroy()

    def show_audio_menu(self):
        if not self.player.get_media():
            self.show_auto_message("Warning", T("Play a channel first."))
            return

        menu = ctk.CTkToplevel(self)
        menu.title(T("Audio Track Selection"))
        menu.geometry("460x420")
        menu.resizable(False, False)
        menu.transient(self)
        menu.grab_set()

        ctk.CTkLabel(menu, text=T("Available Audio Tracks"), font=ctk.CTkFont(size=18, weight="bold")).pack(pady=15)

        try:
            tracks = self.player.audio_get_track_description()
            if not tracks:
                self.show_auto_message("Info", T("No audio tracks available"))
                menu.destroy()
                return

            listbox = tk.Listbox(menu, font=("Consolas", 11), height=14)
            track_map = []
            for track_id, track_name in tracks:
                name = track_name.decode('utf-8', errors='ignore') if isinstance(track_name, bytes) else str(track_name)
                listbox.insert(tk.END, T("Track {id}: {name}", id=track_id, name=name))
                track_map.append(track_id)
            listbox.pack(fill="both", expand=True, padx=20, pady=(0, 15))

            def safe_destroy():
                try:
                    menu.grab_release()
                except:
                    pass
                menu.after(10, menu.destroy)

            def select_and_close():
                sel = listbox.curselection()
                if sel:
                    track_id = track_map[sel[0]]
                    self.player.audio_set_track(track_id)
                    self.show_auto_message("Info", T("Audio track {id} selected", id=track_id))
                safe_destroy()

            listbox.bind("<Double-Button-1>", lambda e: select_and_close())

            btn_frame = ctk.CTkFrame(menu)
            btn_frame.pack(pady=15, padx=20, fill="x")
            ctk.CTkButton(btn_frame, text=T("Select Audio Track"), 
                          font=ctk.CTkFont(size=14, weight="bold"),
                          height=40, command=select_and_close).pack(fill="x", padx=20)

        except Exception as e:
            self.show_auto_message("Warning", T("Error getting audio tracks:\n{error}", error=e))
            menu.destroy()

    # ====================== SCHEDULER ======================
    def show_scheduler(self):
        if not self.channels:
            self.show_auto_message("Warning", T("Please load your playlist first!"))
            return
        modal = ctk.CTkToplevel(self)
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
        soon = datetime.now() + timedelta(minutes=1)
        soon += timedelta(minutes=-soon.minute % 5)
        self.start_time_entry.insert(0, soon.strftime("%H:%M"))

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
        if not self.repeat_var.get() and start_dt + timedelta(minutes=duration) <= now:
            message = T("{date} {time} has already passed, so it would never be recorded.",
                        date=start_dt.strftime("%Y-%m-%d"), time=start_dt.strftime("%H:%M"))
            afternoon = start_dt + timedelta(hours=12)
            if start_dt.hour < 12 and afternoon + timedelta(minutes=duration) > now:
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

    def open_recordings_folder(self):
        open_recordings_folder()

    # ====================== FULLSCREEN ======================
    def toggle_fullscreen(self):
        if self.is_fullscreen:
            self.exit_fullscreen()
        else:
            self.enter_fullscreen()

    def enter_fullscreen(self):
        if self.is_fullscreen or not self.video_active: return
        self.is_fullscreen = True

        self.top_bar.pack_forget()
        self.left_sidebar.pack_forget()
        self.bottom_bar.pack_forget()

        self.video_label.pack_forget()
        self.video_label.pack(fill="both", expand=True, padx=0, pady=0)

        self.attributes("-fullscreen", True)
        self.bind("<Escape>", lambda e: self.exit_fullscreen())

    def exit_fullscreen(self):
        if not self.is_fullscreen: return
        self.is_fullscreen = False
        self.attributes("-fullscreen", False)

        # Put back only what enter_fullscreen hid, in its original place and with the
        # create_widgets options. (Forgetting every child of the window, as before, failed
        # with AttributeError when the Controls window - a CTkToplevel - was open.)
        self.top_bar.pack(side="top", fill="x", padx=10, pady=8, before=self.main_container)
        self.left_sidebar.pack(side="left", fill="y", padx=(0, 10), before=self.player_frame)
        # Before the video area: the bar keeps its height whatever the video area asks for
        self.bottom_bar.pack(side="bottom", fill="x", padx=12, pady=12, before=self._video_area_widget)

    def on_video_click(self, event=None):
        """A click on a playing movie or episode shows (or hides) the playback controls.
        A click on live TV shows the channel banner."""
        self.focus_set()                     # keys now go to the player, not the channel list
        if self.video_active and self.current_channel and self.is_live(self.current_channel):
            self.show_channel_banner(self.current_channel)
            return
        if not self.video_active or not self.current_channel or self.is_live(self.current_channel):
            return
        self.playback_overlay.toggle(display_title(self.current_channel["name"]))

    def on_video_double_click(self, event=None):
        """Double-click on the video: fullscreen on / off."""
        if self.video_active:
            self.playback_overlay.hide()
            self.toggle_fullscreen()

    # ---------- zapping live channels ----------
    def zap_key(self, step):
        """Page Up/Down or Ctrl+↑/↓ (step ±1), or Backspace (0 = previous channel), from the player window."""
        focus = self.focus_get()
        if isinstance(focus, (tk.Entry, tk.Text)) or (isinstance(focus, tk.Listbox) and focus is not self.channel_list):
            return                           # typing, or paging through the category list
        if step:
            self.zap(step)
        else:
            self.zap_back()

    def zap(self, step):
        """Choose the next/previous channel of the shown list (wrapping around) and show its banner;
        it starts once the keys rest for ZAP_DELAY ms, so quick presses skip channels without
        opening each stream. Returns True when it handled the key (Live mode)."""
        channels = self.filtered_channels
        if self.current_content_type != "Live" or not channels or self.playing_recording():
            return False
        base = self._zap_target or self.current_channel
        index = self._channel_index(base)
        if index is None:
            index = -1 if step > 0 else 0
        target = channels[(index + step) % len(channels)]
        self._zap_target = target
        self._select_in_list(target)
        self.show_channel_banner(target)
        if self._zap_job:
            self.after_cancel(self._zap_job)
        self._zap_job = self.safe_after(self.ZAP_DELAY, self._zap_play)
        return True

    ZAP_DELAY = 450

    def _zap_play(self):
        target, self._zap_target, self._zap_job = self._zap_target, None, None
        if target and not (self.current_channel and self.current_channel.get("url") == target.get("url")
                           and self.video_active):
            self._play_channel(target)

    def _cancel_zap(self):
        if self._zap_job:
            self.after_cancel(self._zap_job)
        self._zap_target = self._zap_job = None

    def zap_back(self):
        """Back to the channel watched before this one (pressing again swaps back)."""
        if self.current_content_type != "Live" or not self.previous_channel or self.playing_recording():
            return
        self._cancel_zap()
        target = self.previous_channel
        self._select_in_list(target)
        self._play_channel(target)

    def _channel_index(self, channel):
        if not channel:
            return None
        url = channel.get("url")
        for i, ch in enumerate(self.filtered_channels):
            if ch is channel or ch.get("url") == url:
                return i
        return None

    def _select_in_list(self, channel):
        index = self._channel_index(channel)
        if index is not None and self.list_items is self.filtered_channels:
            self.channel_list.selection_clear(0, tk.END)
            self.channel_list.selection_set(index)
            self.channel_list.see(index)

    def show_channel_banner(self, channel):
        """Banner over the video: position in the list, name, now and next from the guide."""
        index = self._channel_index(channel)
        number = f"{index + 1} / {len(self.filtered_channels)}" if index is not None else ""
        if number and self.current_category not in ("All", None):
            number += "  ·  " + T(self.current_category)
        now = upcoming = ""
        if GUIDE.state != "loading":
            current, following = GUIDE.now_next(channel)
            if current:
                now = f"{T('Now')}  {local_hm(current.start)}–{local_hm(current.stop)}   {current.title}"
            if following:
                upcoming = f"{T('Next')}  {local_hm(following.start)}   {following.title}"
        hint = T("Ctrl + ↑ / ↓ or Page Up / Down: channel   ·   Backspace: previous channel")
        self.channel_banner.show(number, channel["name"], now, upcoming, hint)

    def bind_keyboard_shortcuts(self):
        # Live TV zapping (not while typing in a field; the channel list has its own binding)
        self.bind("<Next>", lambda e: self.zap_key(1))
        self.bind("<Prior>", lambda e: self.zap_key(-1))
        self.bind("<Control-Down>", lambda e: self.zap_key(1))     # keyboards without Page Up/Down
        self.bind("<Control-Up>", lambda e: self.zap_key(-1))      # (plain ↑/↓ stay volume)
        self.bind("<BackSpace>", lambda e: self.zap_key(0))
        self.bind("<space>", lambda e: self.toggle_pause())
        self.bind("<Left>", lambda e: self.seek_relative(-10))
        self.bind("<Right>", lambda e: self.seek_relative(10))
        self.bind("<Up>", lambda e: self.change_volume(5))
        self.bind("<Down>", lambda e: self.change_volume(-5))
        self.bind("<Escape>", lambda e: self.exit_fullscreen() if getattr(self, 'is_fullscreen', False) else None)

    def change_volume(self, delta: int):
        self.current_volume = max(0, min(100, self.current_volume + delta))
        if self.player:
            self.player.audio_set_volume(self.current_volume)

    # ====================== SETTINGS ======================
    def open_settings(self):
        settings_win = ctk.CTkToplevel(self)
        settings_win.title("⚙️ " + T("Settings"))
        settings_win.geometry("700x900")
        if self.settings_only:
            # Opened from the start screen: the player window stays hidden and closing
            # Settings returns to the start screen.
            close_settings = self.go_home
            settings_win.protocol("WM_DELETE_WINDOW", close_settings)
            settings_win.after(100, lambda: (settings_win.lift(), settings_win.focus_force()))
        else:
            close_settings = settings_win.destroy
            settings_win.transient(self)
        settings_win.grab_set()

        ctk.CTkLabel(settings_win, text=T("Playlist & EPG Configuration"), font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(20, 4))
        account_row = ctk.CTkFrame(settings_win, fg_color="transparent")
        account_row.pack(pady=(0, 6))
        account_label = ctk.CTkLabel(account_row, text=T("Subscription: checking…"), text_color=C.text_muted)
        account_label.pack(side="left", padx=(0, 12))
        ctk.CTkButton(account_row, text="🔑 " + T("Provider login…"), width=150, fg_color=C.button,
                      text_color=C.text, hover_color=C.button_hover,
                      command=lambda: self.open_provider_login(
                          settings_win, on_saved=lambda: threading.Thread(target=fetch_account, daemon=True).start())
                      ).pack(side="left")

        def fetch_account():
            try:
                text, colour = subscription_text(fetch_account_info())
            except Exception as e:
                text, colour = T("Subscription: unknown ({error})", error=type(e).__name__), C.text_muted
            self.safe_after(0, lambda: account_label.winfo_exists() and
                            account_label.configure(text=text, text_color=colour))
        threading.Thread(target=fetch_account, daemon=True).start()

        ctk.CTkLabel(settings_win, text=T("Playlist URL or Local M3U File:")).pack(anchor="w", padx=30, pady=(10,0))
        self.url_entry = ctk.CTkEntry(settings_win, placeholder_text="http://... or C:\\path\\playlist.m3u", width=500)
        self.url_entry.pack(pady=5, padx=30, fill="x")

        ctk.CTkLabel(settings_win, text=T("EPG / XMLTV URL or Local File:")).pack(anchor="w", padx=30, pady=(15,0))
        self.epg_entry = ctk.CTkEntry(settings_win, placeholder_text="http://... or C:\\path\\epg.xml", width=500)
        self.epg_entry.pack(pady=5, padx=30, fill="x")

        ctk.CTkLabel(settings_win, text=T("Buffering (ms) - Lower = less delay (recommended 800)"), 
                     font=ctk.CTkFont(size=12)).pack(anchor="w", padx=30, pady=(20,5))
        buffering_frame = ctk.CTkFrame(settings_win)
        buffering_frame.pack(pady=5, padx=30, fill="x")
        self.buffering_combo = ctk.CTkComboBox(buffering_frame, 
                                               values=["800", "1000", "1200", "1500", "2000"],
                                               variable=self.buffering_var, width=140)
        self.buffering_combo.pack(side="left", padx=(0,10))
        ctk.CTkLabel(buffering_frame, text="ms").pack(side="left")

        ctk.CTkButton(settings_win, text=T("Load Playlist & EPG Now"), 
                      font=ctk.CTkFont(size=14, weight="bold"),
                      height=40,
                      command=self.load_playlist_and_epg).pack(pady=25, padx=30, fill="x")

        if self.last_playlist_path:
            self.url_entry.insert(0, self.last_playlist_path)
        self.epg_entry.insert(0, self.last_epg_path or EPG_URL)

        self.build_country_settings(settings_win)
        self.build_bottom_bar_settings(settings_win)
        self.build_language_settings(settings_win)
        self.build_theme_settings(settings_win)
        self.build_background_settings(settings_win)

        bottom = ctk.CTkFrame(settings_win, fg_color="transparent")
        bottom.pack(fill="x", padx=30, pady=10)
        # Errors (failed recordings, crashes) are kept in Logs\errors.log, login masked: safe to send
        ctk.CTkButton(bottom, text="📄 " + T("Error log"), width=140, fg_color=C.button, text_color=C.text,
                      hover_color=C.button_hover, command=error_log.open_log_folder).pack(side="left")
        ctk.CTkButton(bottom, text=T("Close"), command=close_settings).pack(side="right")

    # ---------- Settings: provider login (Windows Credential Manager) ----------
    def open_provider_login(self, settings_win, on_saved=None):
        """Server, username and password of the IPTV subscription, kept in Windows Credential
        Manager (provider_login). A changed login rebuilds the playlists: every stream URL in
        them contains the login."""
        win = ctk.CTkToplevel(settings_win)
        win.title("🔑 " + T("Provider login"))
        win.geometry("560x400")
        win.resizable(False, False)
        win.transient(settings_win)
        win.grab_set()
        old = provider_login.load() or {}
        try:
            host, user, password = playlist_updater.read_provider_login()
        except ValueError:
            host, user, password = old.get("host", ""), old.get("username", ""), old.get("password", "")

        ctk.CTkLabel(win, text=T("Provider login"), font=ctk.CTkFont(size=16, weight="bold")).pack(
            anchor="w", padx=24, pady=(18, 2))
        place = provider_login.where()
        ctk.CTkLabel(win, text=T("Stored encrypted in Windows Credential Manager, for your Windows account only.")
                     if place != "file" else T("Still in the plain-text file Provider.conf; Save moves it to "
                                                "Windows Credential Manager."),
                     text_color=C.text_muted, wraplength=510, justify="left").pack(anchor="w", padx=24)
        form = ctk.CTkFrame(win, fg_color="transparent")
        form.pack(fill="x", padx=24, pady=12)
        form.grid_columnconfigure(1, weight=1)
        entries = {}
        for row, (key, label, value) in enumerate((("host", T("Server"), host), ("username", T("Username"), user),
                                                    ("password", T("Password"), password))):
            ctk.CTkLabel(form, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=5)
            entry = ctk.CTkEntry(form, placeholder_text="http://example.com:8080" if key == "host" else "",
                                 show="•" if key == "password" else "")
            entry.grid(row=row, column=1, sticky="ew", pady=5)
            entry.insert(0, value)
            entries[key] = entry
        shown = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(form, text=T("Show password"), variable=shown,
                        command=lambda: entries["password"].configure(show="" if shown.get() else "•")).grid(
            row=3, column=1, sticky="w", pady=(2, 0))
        status = ctk.CTkLabel(win, text="", wraplength=510, justify="left")
        status.pack(anchor="w", padx=24)

        def save():
            values = {key: entry.get().strip() for key, entry in entries.items()}
            if not all(values.values()):
                status.configure(text=T("Fill in the server, username and password."), text_color=C.error)
                return
            if "://" not in values["host"]:
                values["host"] = "http://" + values["host"]
            values["host"] = values["host"].rstrip("/")
            changed = (values["host"], values["username"], values["password"]) != (host.rstrip("/"), user, password)
            login = dict(old, **values)
            if changed:
                login["m3u_link"] = ""          # built from the new login from now on
            try:
                provider_login.store(login)
            except (OSError, ValueError) as e:
                error_log.error("Could not save the provider login", e)
                status.configure(text=T("Could not save the login ({error})", error=type(e).__name__),
                                 text_color=C.error)
                return
            provider_login.remove_conf()        # the old plain-text file is no longer needed
            if on_saved:
                on_saved()
            if changed:
                self.rebuild_playlists_for_login()
            win.destroy()

        buttons = ctk.CTkFrame(win, fg_color="transparent")
        buttons.pack(side="bottom", fill="x", padx=24, pady=16)
        ctk.CTkButton(buttons, text=T("Save"), command=save).pack(side="right")
        ctk.CTkButton(buttons, text=T("Cancel"), fg_color=C.button, text_color=C.text,
                      hover_color=C.button_hover, command=win.destroy).pack(side="right", padx=8)
        win.bind("<Return>", lambda e: save())
        win.bind("<Escape>", lambda e: win.destroy())
        win.after(150, lambda: entries["host" if not host else "password"].focus_set())

    def rebuild_playlists_for_login(self):
        """New login: download the playlists again (their stream URLs carry the login)."""
        self.show_auto_message("Updating Playlists", T("Login saved. Downloading the playlists with it… "
                                                       "(about 5 minutes; you can keep watching)"))

        def rebuild():
            updater = playlist_updater.RUNNING or PlaylistUpdater()
            updater.wait_until_idle()
            if updater.update_now(reason="new provider login"):
                self.safe_after(0, lambda: self.set_content_type(self.current_content_type))
        threading.Thread(target=rebuild, daemon=True).start()

    # ---------- Settings: countries in the playlist files ----------
    COUNTRY_COLUMNS = 4

    def build_country_settings(self, parent):
        """Settings section: the active countries and a button that opens the selector
        (the provider's country list is only fetched then)."""
        section = ctk.CTkFrame(parent)
        section.pack(fill="x", padx=30, pady=(0, 8))
        ctk.CTkLabel(section, text=T("Countries in the playlists"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=12, pady=(8, 0))
        active_label = ctk.CTkLabel(section, text="", text_color=C.ok, anchor="w", justify="left",
                                    wraplength=600)
        active_label.pack(anchor="w", fill="x", padx=12)
        self.show_active_countries(active_label)
        ctk.CTkButton(section, text="🌍 " + T("Choose countries…"), width=200,
                      command=lambda: self.open_country_selector(parent, active_label)).pack(
            anchor="w", padx=12, pady=(6, 10))

    def open_country_selector(self, settings_win, settings_active_label):
        """Checkboxes for the provider's countries; Apply saves the choice and rebuilds
        Live/Movies/Series.m3u with it (one ~5 min download, in the background)."""
        win = ctk.CTkToplevel(settings_win)
        win.title("🌍 " + T("Country selection"))
        win.geometry("800x540")
        win.transient(settings_win)
        win.grab_set()
        section = ctk.CTkFrame(win)
        section.pack(fill="both", expand=True, padx=15, pady=15)
        ctk.CTkLabel(section, text=T("Countries in the playlists"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=12, pady=(8, 0))
        active_label = ctk.CTkLabel(section, text="", text_color=C.ok, anchor="w", justify="left",
                                    wraplength=650)
        active_label.pack(anchor="w", fill="x", padx=12)
        boxes = ctk.CTkScrollableFrame(section, height=300, fg_color=C.panel_alt)
        boxes.pack(fill="both", expand=True, padx=12, pady=6)
        loading = ctk.CTkLabel(boxes, text=T("Loading the provider's countries…"), text_color=C.text_muted)
        loading.grid(row=0, column=0, sticky="w", padx=6, pady=6)
        bottom = ctk.CTkFrame(section, fg_color="transparent")
        bottom.pack(fill="x", padx=12, pady=(0, 8))
        apply_btn = ctk.CTkButton(bottom, text=T("Apply & rebuild playlists"), width=200, state="disabled",
                                  command=lambda: self.apply_country_selection(
                                      variables, status, apply_btn, (active_label, settings_active_label)))
        apply_btn.pack(side="left")
        ctk.CTkButton(bottom, text=T("Close"), width=80, command=win.destroy).pack(side="right")
        status = ctk.CTkLabel(bottom, text="", text_color=C.text_muted, anchor="w", justify="left", wraplength=430)
        status.pack(side="left", padx=12, fill="x", expand=True)
        variables = {}
        self.show_active_countries(active_label)
        if getattr(self, "_country_rebuild_running", False):
            status.configure(text=T("Rebuilding the playlists… (about 5 minutes)"))

        def fetch():
            try:
                counts = playlist_updater.fetch_country_list()
                error = None
            except Exception as e:
                counts, error = {}, e
            self.safe_after(0, lambda: fill(counts, error))

        def fill(counts, error):
            if not boxes.winfo_exists():
                return
            loading.destroy()
            selected = playlist_updater.selected_countries()
            codes = set(counts) | selected
            if error:
                status.configure(text=T("Could not load the country list ({error}); only the chosen countries are shown.",
                                        error=type(error).__name__), text_color=C.warn)
            # Chosen countries first, then by number of categories
            ordered = sorted(codes, key=lambda c: (c not in selected, -counts.get(c, 0), c))
            for i, code in enumerate(ordered):
                var = tk.BooleanVar(value=code in selected)
                variables[code] = var
                text = playlist_updater.country_label(code)
                if counts.get(code):
                    text += f"  ({counts[code]})"
                ctk.CTkCheckBox(boxes, text=text, variable=var, width=150, checkbox_width=18,
                                checkbox_height=18).grid(row=i // self.COUNTRY_COLUMNS,
                                                         column=i % self.COUNTRY_COLUMNS,
                                                         sticky="w", padx=6, pady=3)
            if not getattr(self, "_country_rebuild_running", False):
                apply_btn.configure(state="normal")

        threading.Thread(target=fetch, daemon=True).start()

    def show_active_countries(self, *labels):
        active, since = playlist_updater.active_countries()
        text = T("Active now: {countries}", countries=", ".join(
            playlist_updater.country_label(c).replace("  ", " ") for c in sorted(active)))
        if since:
            text += "   " + T("(playlists built {when})", when=since.replace("T", " "))
        selected = playlist_updater.selected_countries()
        if selected != active:
            text += "\n" + T("Chosen, not built yet: {countries}", countries=", ".join(sorted(selected)))
        for label in labels:
            try:
                label.configure(text=text)
            except tk.TclError:
                pass                             # that window was closed

    def apply_country_selection(self, variables, status, apply_btn, active_labels):
        chosen = {code for code, var in variables.items() if var.get()}
        if not chosen:
            status.configure(text=T("Choose at least one country."), text_color=C.error)
            return
        playlist_updater.save_selected_countries(chosen)
        if chosen == playlist_updater.active_countries()[0]:
            status.configure(text=T("These countries are already active."), text_color=C.text_muted)
            self.show_active_countries(*active_labels)
            return
        apply_btn.configure(state="disabled")
        status.configure(text=T("Rebuilding the playlists… (about 5 minutes; you can keep watching)"),
                         text_color=C.highlight)
        self.show_active_countries(*active_labels)
        self._country_rebuild_running = True

        def rebuild():
            updater = playlist_updater.RUNNING or PlaylistUpdater()
            updater.wait_until_idle()            # an hourly update may be running: then go after it
            counts = updater.update_now(reason="country selection")
            self.safe_after(0, lambda: done(counts))

        def done(counts):
            self._country_rebuild_running = False
            try:
                if counts:
                    status.configure(text=T("Done: Live {live}, Movies {movies}, Series {series}.", live=counts["Live"],
                                            movies=counts["Movies"], series=counts["Series"]), text_color=C.ok)
                else:
                    status.configure(text=T("Rebuild failed; the previous playlists are kept. "
                                            "It is retried at the next hourly check."), text_color=C.error)
                apply_btn.configure(state="normal")
            except tk.TclError:
                pass                             # Settings was closed meanwhile
            self.show_active_countries(*active_labels)
            if counts:
                self.set_content_type(self.current_content_type)   # reload the visible list

        threading.Thread(target=rebuild, daemon=True).start()

    # ====================== INIT ======================
    def __init__(self, initial_content="Live", initial_category="All", open_dialog=None, open_item=None):
        """open_dialog: None, "settings" (opened right away), "scheduler" (opened once the
        playlist has loaded, since it lists the channels), or "settings_only" /
        "scheduler_only": only that window, the player window stays hidden and closing the
        window returns to the start screen."""
        super().__init__()
        self.settings_only = open_dialog == "settings_only"
        self.scheduler_only = open_dialog == "scheduler_only"
        if self.settings_only or self.scheduler_only:
            self.withdraw()               # before mainloop: CTk then keeps the window hidden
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
            self.vlc_instance = vlc.Instance("--quiet", "--no-video-title-show")
            self.player = self.vlc_instance.media_player_new()
            # Let clicks and keys on the video reach Tk (VLC's video window swallows them otherwise)
            self.player.video_set_mouse_input(False)
            self.player.video_set_key_input(False)
            self.player.audio_set_volume(self.current_volume)
        except Exception as e:
            self.show_auto_message("Error", T("VLC setup failed:\n{error}", error=e))
            sys.exit(1)

        self.create_widgets()
        self.bind_keyboard_shortcuts()
        # The playlist for initial_content is loaded by set_content_type() in create_widgets().
        # Auto-loading last_playlist_path here as well raced with it: the slower (larger)
        # file could finish last and replace the channels of the chosen content type.
        if open_dialog in ("settings", "settings_only"):
            self.after(300, self.open_settings)
        if open_dialog == "recordings":
            self.show_recordings()
        self.open_scheduler_when_loaded = open_dialog in ("scheduler", "scheduler_only")
        self.open_item_when_loaded = open_item   # start-screen search result (global_search.py)

        #self.video_label.bind("<Double-Button-1>", self.on_video_double_click)

        #if self.last_playlist_path:
        #    self.after(100, self._delayed_auto_load)

        # Online EPG (epg.EPG_URL unless another source was saved in Settings); no-op if already loaded/loading
        GUIDE.load_async(self.last_epg_path)
        threading.Thread(target=self.epg_updater_loop, daemon=True).start()
        # Scheduled recordings are run by recording_scheduler.RecordingScheduler, started in main().

        #self.protocol("WM_DELETE_WINDOW", self.on_closing)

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

        ch_frame = ctk.CTkFrame(channels_area, fg_color="transparent")
        ch_frame.pack(side="left", fill="both", expand=True)
        self.channel_list = self.create_list_panel(ch_frame, list_title(self.current_content_type), width=34)
        self.channel_list.bind("<Double-Button-1>", lambda e: self.play_selected())
        self.channel_list.bind("<<ListboxSelect>>", self.on_channel_selected)
        # Live: Page Up/Down and Ctrl+↑/↓ zap instead of moving through the list (other modes keep that)
        for key, step in (("<Next>", 1), ("<Prior>", -1), ("<Control-Down>", 1), ("<Control-Up>", -1)):
            self.channel_list.bind(key, lambda e, step=step: self.zap(step) and "break")

        self.player_frame = ctk.CTkFrame(self.main_container)
        self.player_frame.pack(side="left", fill="both", expand=True)

        self.video_label = ctk.CTkLabel(self.player_frame, text=T("Select a channel to start watching"), 
                                       font=ctk.CTkFont(size=16), text_color=C.text_muted)
        self.video_label.pack(fill="both", expand=True)
        # Clicks on the video pass through VLC's window (see video_set_mouse_input) to the
        # label's inner canvas, which CTkLabel.bind covers; the frame binding is for its edges.
        for bind in (self.video_label.bind, lambda *a: tk.Frame.bind(self.video_label, *a)):
            bind("<Button-1>", self.on_video_click)
            bind("<Double-Button-1>", self.on_video_double_click)
        self.playback_overlay = PlaybackOverlay(self, get_player=lambda: self.player,
                                                anchor=self.video_label, on_fullscreen=self.toggle_fullscreen)
        self.channel_banner = ChannelBanner(self, anchor=self.video_label, accent=C.accent)
        self.previous_channel = None     # live channel before the current one (Backspace)
        self._zap_target = None          # channel chosen with Page Up/Down, started after a pause
        self._zap_job = None
        # Movies mode: poster grid in the video area while nothing is playing
        self.poster_grid = PosterGrid(self.player_frame, on_play=self.on_poster_clicked)
        self.history = WatchHistory()    # where movies and episodes were left off
        self.series_view = SeriesView(self.player_frame, image_source=self.poster_grid,
                                      on_play=self.play_episode, on_back=self.close_series,
                                      history=self.history)
        self.recordings_view = RecordingsView(
            self.player_frame, on_play=self.play_recording, on_back=self.close_recordings, ask=self.ask,
            message=lambda title, text: self.show_auto_message(title, text, duration_ms=3500))
        self.open_recordings = False     # the recordings library is shown while nothing plays
        self.movie_view = MovieView(self.player_frame, image_source=self.poster_grid,
                                    on_play=self.play_vod, on_back=self.close_movie,
                                    run_on_ui=lambda f: self.safe_after(0, f), history=self.history)
        self.video_active = False
        self.stream_resolution = None    # (width, height) of the playing video, from VLC
        self.open_series = None          # Series mode: the series whose page is shown
        self.open_movie = None           # Movies mode: the movie whose page is shown
        self._series_groups_key = self._series_groups_cache = None
        self.last_played_url = None      # marks the episode played last on the series page
        self.share_relay = None          # stream_share.Relay while the video is shared with a device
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
            ("🗓  Schedule recording", self.show_scheduler),
            ("📼  Recordings", self.show_recordings),
            (None, None),
            ("📝  Subtitles", self.show_subtitles_menu),
            ("🔊  Audio track", self.show_audio_menu),
            (None, None),
            ("📋  Copy stream URL", self.copy_url),
            ("📱  Share to iPad / device", self.show_share_window),
        ):
            if label is None:
                self.more_menu.add_separator()
            else:
                self.more_menu.add_command(label=label[:3] + T(label[3:]), command=command)

        self.set_content_type(self.initial_content)


APP_SETTINGS_FILE = "app_settings.json"
# Settings choice -> style of the bottom-bar buttons
BAR_STYLES = {"Icons + text": "both", "Icons only": "icons", "Text only": "text"}


def load_app_settings():
    try:
        with open(APP_SETTINGS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_app_setting(key, value):
    data = load_app_settings()
    data[key] = value
    with open(APP_SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


class Tooltip:
    """Small label shown under a widget while the mouse is over it (used for icon-only buttons)."""

    def __init__(self, widget, text=""):
        self.widget, self.text, self.tip = widget, text, None
        widget.bind("<Enter>", self.show, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")

    def show(self, event=None):
        if not self.text or self.tip:
            return
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.attributes("-topmost", True)
        tk.Label(self.tip, text=self.text, bg=C.panel, fg=C.text, font=("Segoe UI", 10),
                 bd=1, relief="solid", padx=6, pady=2).pack()
        self.tip.update_idletasks()
        x = self.widget.winfo_rootx() + (self.widget.winfo_width() - self.tip.winfo_width()) // 2
        y = self.widget.winfo_rooty() - self.tip.winfo_height() - 4      # above: the bar is at the bottom
        self.tip.wm_geometry(f"+{x}+{y}")

    def hide(self, event=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


# Launcher choice -> (content type, category, dialog to open on start)
LAUNCH_OPTIONS = {
    "Live": ("Live", "All", None),
    "Movies": ("Movies", "All", None),
    "Series": ("Series", "All", None),
    "Favorites": ("Live", "Favorites", None),
    "Scheduling": ("Live", "All", "scheduler_only"),
    "Recordings": ("Live", "All", "recordings"),
    "Settings": ("Live", "All", "settings_only"),
}
# Launcher choices handled without leaving the start screen
LAUNCHER_ACTIONS = {}


# Closed windows (launcher Tk roots, player CTk apps) are kept referenced here. Background
# threads (account check, EPG loop, …) may hold the last reference to a closed window; if it
# were freed there, Tcl aborts the process ("Tcl_AsyncDelete: async handler deleted by the
# wrong thread"). With the tray the app keeps running after its windows close, so they are
# simply never freed (a few hundred KB each).
_closed_windows = []


def run_launcher(controller=None):
    """Show the start screen from iptv_frontend.py; return the chosen option or None if closed."""
    from iptv_frontend import IPTVPlayerUI

    choice = {}
    root = tk.Tk()

    def on_select(value):
        if isinstance(value, dict):    # {"search": entry}: a search result was chosen
            choice["value"] = value
            root.quit()
            return
        if value == "Exit":            # no choice -> main() goes to the tray or shuts down
            root.quit()
            return
        if value in LAUNCHER_ACTIONS:
            LAUNCHER_ACTIONS[value]()
            return
        choice["value"] = value
        root.quit()

    IPTVPlayerUI(root, on_select=on_select)
    root.protocol("WM_DELETE_WINDOW", root.quit)   # ✕ = Exit (destroying it here broke destroy() below)
    if controller:
        controller.watch(root, root.quit)      # tray: Open brings it to the front, Exit closes it
    root.mainloop()
    cancel_pending_afters(root)  # stop the clock before destroying
    root.destroy()
    release_tk_variables(root)
    _closed_windows.append(root)
    return choice.get("value")


def load_guide():
    """Start loading the programme guide (~30 s for a big EPG; a no-op once loaded)."""
    try:
        with open("last_playlist.json", "r", encoding="utf-8") as f:
            GUIDE.load_async(json.load(f).get("epg"))
    except (OSError, ValueError):
        GUIDE.load_async()


def main(start_hidden=False):
    """Start screen -> player; the player's Home button returns to the start screen.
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
    scheduler.start()
    controller = background.CONTROLLER = background.BackgroundController(scheduler, force_tray=start_hidden)
    controller.update_tray()
    # Refresh Live.m3u weekly and Movies/Series.m3u daily from the provider (in the background)
    updater = PlaylistUpdater()
    updater.start()
    if not start_hidden:
        load_guide()                   # while the start screen is shown; in the tray it waits
    i18n.load_language()
    reopen = None          # (content, category, dialog) when the player rebuilds itself (language change)
    hidden = start_hidden

    def go_to_tray_or_exit():
        """Windows closed: True = keep running in the tray, False = exit the app."""
        if controller.tray_wanted() and not controller.exit_requested:
            controller.update_tray()
            controller.tell_still_running()
            return True
        return False

    try:
        while True:
            if hidden:
                # In the tray: recordings are reported as Windows notifications
                scheduler.notify = controller.notify
                command = controller.commands.get()
                if command == "exit":
                    return
                if command == "recordings":
                    background.open_recordings()
                    continue
                hidden = False
                load_guide()
                continue
            scheduler.notify = controller.notify if controller.icon else None
            if reopen:
                (content, category, dialog), reopen = reopen, None
            else:
                choice = run_launcher(controller)
                if controller.exit_requested:
                    return
                if choice is None:
                    if go_to_tray_or_exit():
                        hidden = True
                        continue
                    return
                open_item = None
                if isinstance(choice, dict):    # search result: open it in its own mode
                    open_item = choice["search"]
                    content, category, dialog = open_item["kind"], "All", None
                else:
                    content, category, dialog = LAUNCH_OPTIONS[choice]
            theme.load()                        # it may have been changed in Settings
            app = IPTVPlayer(initial_content=content, initial_category=category, open_dialog=dialog,
                             open_item=open_item)
            # Show scheduler messages in the player while it is open
            notify = lambda title, msg, app=app: app.safe_after(0, lambda: app.show_auto_message(title, msg))
            scheduler.notify = updater.notify = notify
            controller.watch(app, app.go_home)
            app.mainloop()
            app._stop_relay()                   # closed with ✕: free the shared address too
            scheduler.notify = updater.notify = None
            _closed_windows.append(app)
            if controller.exit_requested:
                app.destroy()
                release_tk_variables(app)
                return
            if app.reopen_with:
                reopen = app.reopen_with
            elif not app.return_home:
                release_tk_variables(app)       # window closed with ✕
                if go_to_tray_or_exit():
                    hidden = True
                    continue
                return
            app.destroy()
            release_tk_variables(app)           # after destroy: widgets still use them while closing
    finally:
        scheduler.shutdown()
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