"""Playing streams: start/stop, live reconnect, resolution, logo, playback controls,
movies/episodes (resume, next episode), audio/subtitle tracks, fullscreen, zapping and keyboard
shortcuts.

Mixin of IPTVPlayer: methods use the player's attributes through self."""
import os
import threading
import time
import subprocess
import tkinter as tk
import customtkinter as ctk
import requests
import vlc
import io
import audio_session
import stream_share
import track_prefs
import sleep_timer
import volume_level
from parental_lock import LOCK
from radio import LIVE_KINDS, channel_is_radio
import error_log
import recording_scheduler
import pages
from datetime import datetime, timedelta, timezone
from PIL import Image
from recording_scheduler import get_vlc_path, recording_sout
from epg import GUIDE
from poster_grid import display_title
from watch_history import watch_key
from choice_dialog import ChoiceDialog
from playback_overlay import clock
from series_catalog import parse_episode
from i18n import T
from theme import C
from player_util import local_hm, load_app_settings, save_app_setting
import downloads as dl


class PlaybackMixin:
    """Part of IPTVPlayer (IPTV_Player.py), which mixes this class in."""

    def _play_channel(self, ch, reconnect=False):
        """reconnect: the watchdog restarts the same live stream (_watch_live)."""
        if not reconnect and LOCK.is_locked(ch):
            self.ask_pin(lambda: self._play_channel(ch))    # parental_lock.py
            return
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
        self._hide_radio_panel()
        self.player.stop()
        # A downloaded movie/episode plays from its file (the URL still keys the watch history)
        local = None if ch.get("recording") or self.is_live(ch) else self.downloads.local_path(ch)
        self._local_source = bool(local)
        self.downloads.streaming = not (local or ch.get("recording"))   # a download waits (1 connection)
        media = self.vlc_instance.media_new(local or ch["url"])
        buffering_ms = int(self.buffering_var.get() or 800)
        media.add_option(f":network-caching={buffering_ms}")
        prefs = track_prefs.preferences(load_app_settings())    # Settings → Audio and subtitles
        for option in track_prefs.media_options(prefs):
            media.add_option(option)
        if self.share_relay:                # also send it to the iPad / other device (via the relay)
            media.add_option(stream_share.sout_option(self.share_relay.source_port))
            self.share_relay.expect_feed()

        self.player.set_media(media)
        self.video_active = True
        self.last_played_url = ch["url"]
        self.show_video_area()
        self.player.set_hwnd(self.video_label.winfo_id())
        if not reconnect:
            self._start_levelling(ch)        # even volume: the channel's remembered level
        self.apply_volume()
        self.player.play()
        if self.share_relay:                # the shared sound opens at full volume: set it as it starts
            for delay in (300, 700, 1200, 2000, 3500):
                self.safe_after(delay, self.apply_volume)
        self.stream_resolution = None
        self.safe_after(1000, lambda url=ch["url"]: self._poll_resolution(url))
        self.safe_after(1000, lambda url=ch["url"]: self._apply_subtitle_rule(url, prefs))
        if not ch.get("recording") and channel_is_radio(ch):
            self.safe_after(1500, lambda url=ch["url"]: self._radio_check(url, ch))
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

    # ---------- radio (radio.py): a panel instead of a black picture ----------
    def _radio_check(self, url, ch, tries=0):
        """Once the station plays: sound only (most stations) -> show the radio panel; stations
        that send a picture (the Tele2 ones) keep it."""
        if not self.video_active or self.current_url != url or not self.player or tries > 20:
            return
        try:
            known = self.player.audio_get_track_count() > 0 and self.player.get_state() == vlc.State.Playing
            has_video = self.player.video_get_track_count() > 0
        except Exception:
            return
        if not known:
            self.safe_after(1000, lambda: self._radio_check(url, ch, tries + 1))
        elif not has_video:
            self._show_radio_panel(ch)

    def _show_radio_panel(self, ch):
        self._hide_radio_panel()
        panel = self._radio_panel = ctk.CTkFrame(self, fg_color=C.panel, corner_radius=0)
        panel.place(in_=self.video_label, x=0, y=0, relwidth=1, relheight=1)
        inner = ctk.CTkFrame(panel, fg_color="transparent")
        inner.place(relx=0.5, rely=0.5, anchor="center")
        logo = ctk.CTkLabel(inner, text="📻", font=ctk.CTkFont(size=96))
        logo.pack(pady=(0, 14))
        ctk.CTkLabel(inner, text=ch["name"], font=ctk.CTkFont(size=26, weight="bold"),
                     wraplength=600).pack()
        now = ctk.CTkLabel(inner, text="", font=ctk.CTkFont(size=15), text_color=C.text_muted, wraplength=600)
        now.pack(pady=(8, 0))
        if GUIDE.state == "ready":
            current, _ = GUIDE.now_next(ch)
            if current:
                now.configure(text=f"{local_hm(current.start)}–{local_hm(current.stop)}  {current.title}")
        ctk.CTkLabel(inner, text="🔊 " + T("Radio"), font=ctk.CTkFont(size=13), text_color=C.text_muted
                     ).pack(pady=(14, 0))
        for widget in (panel, inner, logo):
            widget.bind("<Button-1>", self.on_video_click)
        if ch.get("logo"):
            def fetch(url=ch["logo"]):
                try:
                    response = requests.get(url, timeout=10)
                    image = Image.open(io.BytesIO(response.content))
                    image.load()
                    image.thumbnail((260, 200))
                except Exception:
                    return
                self.safe_after(0, lambda: show(image))

            def show(image):
                if self._radio_panel is panel and logo.winfo_exists():
                    picture = ctk.CTkImage(light_image=image, dark_image=image, size=image.size)
                    logo.configure(image=picture, text="")
                    logo.image = picture
            threading.Thread(target=fetch, daemon=True).start()

    def _hide_radio_panel(self):
        panel = getattr(self, "_radio_panel", None)
        self._radio_panel = None
        if panel is not None:
            try:
                panel.destroy()
            except tk.TclError:
                pass

    def _apply_subtitle_rule(self, url, prefs, tries=0, seen=False):
        """Once the tracks are known: subtitles off when none are wanted, or when they are in
        the audio's language and Settings says "only when the audio is in another language"
        (track_prefs.subtitle_rule). Runs once per item, so a track picked by hand stays."""
        if not self.video_active or self.current_url != url or not self.player or tries > 20:
            return
        try:
            known = self.player.audio_get_track_count() > 0
        except Exception:
            known = False
        if not known or not seen:            # tracks appear; VLC picks the subtitles a moment later
            self.safe_after(1500 if known else 1000,
                            lambda: self._apply_subtitle_rule(url, prefs, tries + 1, seen=known))
            return
        try:
            audio = dict(self.player.audio_get_track_description() or []).get(self.player.audio_get_track())
            spu_id = self.player.video_get_spu()
            spu = dict(self.player.video_get_spu_description() or []).get(spu_id)
            if track_prefs.subtitle_rule(prefs, audio, spu_id, spu) == -1:
                self.player.video_set_spu(-1)
        except Exception as e:
            error_log.error("Could not apply the subtitle preference", e)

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

        self.control_window = pages.Card(self, dock="se")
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

    def stop_playback(self):
        self.level_store.save()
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
        self._hide_radio_panel()
        # Forget the channel too, otherwise epg_updater_loop puts "▶ name | Now: …" back
        self.current_channel = None
        self.current_url = ""
        self.clear_logo()
        if self.current_content_type in ("Movies", "Series"):
            self._fill_list_rows()             # watched marks may have changed while playing
        self.refresh_poster_grid()
        try:
            self.now_playing.configure(text=T("Nothing playing yet"))
        except:
            pass
        self.hide_controls()
        self._fill_share_window()

    def record_in_vlc(self):
        """⏺ Record: record the playing live channel in the background until ⏹ Stop is clicked
        (the app's RecordingScheduler, so a dropped stream is restarted like a scheduled
        recording); clicked while recording, it stops the recording. Without the background
        recorder (player run on its own) a VLC window records instead, as before."""
        recorder = recording_scheduler.RUNNING
        if recorder is not None:
            running = recorder.manual_recordings()
            if running:
                for key, _, _ in running:
                    recorder.stop_manual(key)
                self.show_auto_message("Recording", T("Stopping the recording…"), duration_ms=2500)
                self.after(200, self._update_record_button)
                return
        ch = self.current_channel
        if not self.current_url or not ch:
            self.show_auto_message("Warning", T("Play a channel first."))
            return
        if not self.is_live(ch):
            self.show_auto_message("Warning", T("Only live channels can be recorded."))
            return
        if recorder is None:
            self._record_in_vlc_window()
            return
        url = ch.get("url") or self.current_url
        current, _ = GUIDE.now_next(ch) if GUIDE.state == "ready" else (None, None)
        if recorder.start_manual(ch["name"], url, title=current.title if current else None):
            self._update_record_button()

    def _update_record_button(self):
        """⏺ Record, or ⏹ Stop recording 12:34 while a ⏺ Record recording runs (every second
        from _track_progress)."""
        recorder = recording_scheduler.RUNNING
        running = recorder.manual_recordings() if recorder is not None else []
        entry = self._bar_buttons.get(self.rec_btn)
        if entry is None:
            return
        if running:
            seconds = int((datetime.now() - min(started for _, _, started in running)).total_seconds())
            hours, rest = divmod(max(0, seconds), 3600)
            elapsed = f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60:02d}:{rest % 60:02d}"
            wanted = ["⏹", T("Stop recording") + " " + elapsed, 175]
            tip = T("Recording {channel} — click to stop", channel=running[0][1])
        else:
            wanted, tip = ["⏺", "Record", 100], None
        if entry != wanted:
            self._bar_buttons[self.rec_btn] = wanted
            self._render_bar_button(self.rec_btn)
        if tip and self.bar_style != "icons":
            self._bar_tooltips[self.rec_btn].text = tip

    def _record_in_vlc_window(self):
        recordings_dir = os.path.join(os.getcwd(), "Recordings")
        os.makedirs(recordings_dir, exist_ok=True)
        safe_name = "".join(c for c in self.current_channel['name'] if c.isalnum() or c in " -_").strip()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = os.path.join(recordings_dir, f"{safe_name}_{timestamp}.ts")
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

    # ---------- watch progress: continue where you left off, next episode ----------
    def play_vod(self, item, start_ms=0):
        """Play a movie or episode, from start_ms if given (the movie page's Continue button)."""
        if LOCK.is_locked(item):
            self.ask_pin(lambda: self.play_vod(item, start_ms))
            return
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
        entry = position and position > 0 and self.history.update(ch["url"], ch["name"], position, length,
                                                                    self._history_extra(ch))
        if entry:
            self.history.save()
            if entry.get("finished"):            # stopped during the end credits: watched
                self._download_next(ch)

    def _history_extra(self, ch):
        """Poster and series title of a movie/episode, for the start screen's Continue watching row."""
        if not (watch_key(ch.get("url")) or "").startswith("series/"):
            return {"logo": ch.get("logo"), "group": ch.get("group")}
        series = self.open_series if self.open_series and ch in self.open_series.get("episodes", []) \
            else self._series_of(ch)
        return {"series": series["name"], "logo": series.get("logo") or ch.get("logo"),
                "group": ch.get("group")}       # the parental lock hides locked categories

    def _track_progress(self):
        """Every second: notice the end of a movie/episode; save the position every 10 s."""
        self.safe_after(1000, self._track_progress)
        self._update_record_button()
        self._tick_sleep_and_level()
        ch = self.current_channel
        self.downloads.streaming = bool(self.video_active and ch and not ch.get("recording")
                                        and not self._local_source)
        if self.downloads.changes != getattr(self, "_download_changes", 0):
            self._download_changes = self.downloads.changes
            self.on_marks_changed()          # ⬇ marks in the list and on the posters
            if self.open_series is not None and self._video_area_widget is self.series_view:
                self.series_view.show(self.open_series, playing_url=self.last_played_url)
        if self.video_active and ch and (ch.get("recording") or ch.get("catchup")) and self.player:
            if self.player.get_state() == vlc.State.Ended:
                self.stop_playback()         # back to the recordings library / the list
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
        if following is not None:            # offered on the start screen if not played now
            self.history.set_up_next(following["url"], following["name"], self._history_extra(following))
            self.history.save()
            self._download_next(ch)
        # a download that was just watched: keep it, delete it, or ask (Downloads page setting)
        job = self.downloads.get(ch) if self._local_source else None
        after = load_app_settings().get("downloads_after_watching", "ask") if job else "keep"
        if following is None:
            self.stop_playback()             # back to the movie or series page
            if after == "delete":
                self._delete_watched(job)
            elif after == "ask":
                ChoiceDialog(self, T("Delete the download?"),
                             T("You watched \"{title}\". Delete the copy on this PC ({size})?",
                               title=self.episode_title(ch) if job.get("series") else job["title"],
                               size=dl.size_text(job.get("size") or 0)) + "\n" + T("The file goes to the Recycle Bin."),
                             [("🗑 " + T("Delete"), lambda: self._delete_watched(job)), (T("Keep"), lambda: None)])
            return
        play_next = lambda: self.play_vod(following, self.history.resume_position(following["url"]))
        buttons = [("▶ " + T("Play now"), play_next)]
        if after == "ask":
            buttons.append(("🗑 " + T("Delete and play next"), lambda: (play_next(), self._delete_watched(job))))
        buttons.append(("✕ " + T("Stop"), self.stop_playback))
        if after == "delete":
            self._delete_watched(job)
        self._next_prompt = ChoiceDialog(
            self, T("Next episode"), self.episode_title(following), buttons,
            on_cancel=self.stop_playback, countdown=10, countdown_text=T("Starts in {seconds} s"))

    def _delete_watched(self, job):
        """Delete a watched download once VLC has let go of the file (it is still open now)."""
        def delete(attempt=0):
            if self.video_active and self._local_source and self.current_channel \
                    and self.downloads.get(self.current_channel) is job:
                return                       # played again meanwhile
            if self.downloads.delete(job["key"]):
                self.show_auto_message("Downloads", T("Deleted the watched download:\n{title}", title=job["title"]),
                                       duration_ms=3000)
                self.on_marks_changed()
            elif attempt < 5:
                self.after(2000, lambda: delete(attempt + 1))
        self.after(1500, delete)

    def _download_next(self, ch):
        """Downloads page option: queue the episode after `ch` when `ch` was watched."""
        if not load_app_settings().get("downloads_next_episode"):
            return
        following = self.next_episode(ch)
        if following is None or self.downloads.get(following):
            return
        if self.downloads.add(following):
            self.show_auto_message("Downloads", T("Downloading the next episode:\n{title}",
                                                  title=self.episode_title(following)), duration_ms=3000)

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

    # ====================== SUBTITLES & AUDIO ======================
    def show_subtitles_menu(self):
        if not self.player.get_media():
            self.show_auto_message("Warning", T("Play a channel first."))
            return

        dialog = pages.Card(self)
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

        menu = pages.Card(self)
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

    # ====================== FULLSCREEN ======================
    def toggle_fullscreen(self):
        if self.is_fullscreen:
            self.exit_fullscreen()
        else:
            self.enter_fullscreen()

    def enter_fullscreen(self):
        if self.is_fullscreen or not self.video_active: return
        self.pages.close_all()               # the video fills the screen: no page over it
        self.is_fullscreen = True

        self.top_bar.pack_forget()
        self.left_sidebar.pack_forget()
        self.bottom_bar.pack_forget()

        self.video_label.pack_forget()
        self.video_label.pack(in_=self.player_frame, fill="both", expand=True, padx=0, pady=0)

        self.attributes("-fullscreen", True)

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
        if self._mini_video:                 # the mini video over a page: back to the full video
            self._mini_closed_at = time.monotonic()
            self.pages.close_all()
            return
        if self.video_active and self.current_channel and self.is_live(self.current_channel):
            self.show_channel_banner(self.current_channel)
            return
        if not self.video_active or not self.current_channel or self.is_live(self.current_channel):
            return
        self.playback_overlay.toggle(display_title(self.current_channel["name"]))

    def on_video_double_click(self, event=None):
        """Double-click on the video: fullscreen on / off (not the click that closed the pages)."""
        if time.monotonic() - getattr(self, "_mini_closed_at", 0) < 0.8:
            return
        if self.video_active:
            self.playback_overlay.hide()
            self.toggle_fullscreen()

    # ---------- favourite numbers (channel management) ----------
    NUMBER_DELAY = 1300                      # ms after the last digit

    def number_key(self, digit):
        """Typing 1, 2, 3…: the favourite with that number (its place in Favorites), like a TV."""
        focus = self.focus_get()
        if (isinstance(focus, (tk.Entry, tk.Text)) or self.current_content_type not in LIVE_KINDS
                or self.on_start or not self._fav_numbers):
            return
        typed = (getattr(self, "_number_typed", "") + digit).lstrip("0")[:3]
        if not typed:
            return
        self._number_typed = typed
        if getattr(self, "_number_job", None):
            self.after_cancel(self._number_job)
        by_number = {n: name for name, n in self._fav_numbers.items()}
        name = by_number.get(int(typed))
        self.channel_banner.show(f"⭐ {typed}", name or "…", hint=T("Type a favourite's number"),
                                 hide_after=self.NUMBER_DELAY + 1500)
        delay = 0 if int(typed) * 10 > len(by_number) else self.NUMBER_DELAY    # no longer number possible
        self._number_job = self.safe_after(delay, self._number_done)
        return "break"

    def _number_done(self):
        typed, self._number_typed, self._number_job = getattr(self, "_number_typed", ""), "", None
        by_number = {n: name for name, n in self._fav_numbers.items()}
        name = by_number.get(int(typed)) if typed else None
        if not name:
            self.channel_banner.show(f"⭐ {typed}", T("No favourite with this number"), hide_after=2500)
            return
        channel = next((ch for ch in self.channels if ch["name"] == name and self.channel_matches_content_type(ch)),
                       None)
        if channel:
            self._cancel_zap()
            self._select_in_list(channel)
            self._play_channel(channel)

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
        if self.current_content_type not in LIVE_KINDS or not channels or self.playing_recording():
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
        if self.current_content_type not in LIVE_KINDS or not self.previous_channel or self.playing_recording():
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
        if self._mini_video:
            return                           # a page is open: the banner would cover it
        self.channel_banner.show(number, channel["name"], now, upcoming, hint)

    def bind_keyboard_shortcuts(self):
        # Live TV zapping (not while typing in a field; the channel list has its own binding)
        self.bind("<Next>", lambda e: self.zap_key(1))
        self.bind("<Prior>", lambda e: self.zap_key(-1))
        self.bind("<Control-Down>", lambda e: self.zap_key(1))     # keyboards without Page Up/Down
        self.bind("<Control-Up>", lambda e: self.zap_key(-1))      # (plain ↑/↓ stay volume)
        self.bind("<BackSpace>", lambda e: self.zap_key(0))
        for digit in "0123456789":           # a favourite by its number (Live / Radio)
            self.bind(f"<KeyPress-{digit}>", lambda e, d=digit: self.number_key(d))
            self.bind(f"<KeyPress-KP_{digit}>", lambda e, d=digit: self.number_key(d))
        self.bind("<space>", lambda e: self.toggle_pause())
        self.bind("<F1>", lambda e: self.show_help())
        self.bind("<Control-g>", lambda e: self.open_guide_search())
        self.bind("<Left>", lambda e: self.seek_relative(-10))
        self.bind("<Right>", lambda e: self.seek_relative(10))
        self.bind("<Up>", lambda e: self.change_volume(5))
        self.bind("<Down>", lambda e: self.change_volume(-5))
        # add: pages.PageHost's Escape (close the top page or card) comes first and stops it
        self.bind("<Escape>", lambda e: self.exit_fullscreen() if getattr(self, 'is_fullscreen', False) else None,
                  add="+")

    def player_view(self):
        """The media player for the playback bar and the remote. A catch-up stream reports no
        length, so its programme's length is given instead (positions do work)."""
        known = (self.current_channel or {}).get("length_ms")
        if self.player is None or not known:
            return self.player
        return _KnownLength(self.player, known)

    def change_volume(self, delta: int):
        self.current_volume = max(0, min(100, self.current_volume + delta))
        self.apply_volume()

    def apply_volume(self):
        """Set the PC's volume to current_volume. While sharing, libVLC refuses (-1: the sound goes
        through the stream output, so the player has no audio output of its own); then this
        program's volume in the Windows mixer is set instead, with VLC's cubic curve. It only
        changes what the PC plays, not the stream to the device."""
        if not self.player:
            return
        volume = self.effective_volume()     # with even volume and the sleep timer's fade
        if self.player.audio_set_volume(volume) == -1:
            audio_session.set_volume(min(1.0, (volume / 100) ** 3))
        label = getattr(self, "volume_label", None)
        if label is not None and label.winfo_exists():
            label.configure(text=T("Volume: {volume}%", volume=self.current_volume))


class _KnownLength:
    """A VLC media player whose get_length() returns a known length when VLC reports none."""

    def __init__(self, player, length_ms):
        self._player = player
        self._length = length_ms

    def get_length(self):
        return self._player.get_length() or self._length

    def __getattr__(self, name):
        return getattr(self._player, name)


class SleepAndLevelMixin:
    """Sleep timer (sleep_timer.py) and even volume across channels (volume_level.py)."""

    def _init_sleep_and_level(self):
        self.sleep_timer = sleep_timer.SleepTimer()
        self._sleep_card = None
        self.level_store = volume_level.LevelStore()
        self.leveller = volume_level.Leveller()
        self.level_gain = self._applied_gain = 0.0
        self._level_key = None
        self.even_volume = bool(load_app_settings().get("even_volume", True))
        if volume_level.METER is None:
            volume_level.METER = volume_level.Meter(lambda peak: None)
            volume_level.METER.start()
        volume_level.METER.on_peak = self.leveller.add

    def effective_volume(self):
        """current_volume with the channel's levelling gain and the sleep timer's fade."""
        gain = self.level_gain if self.even_volume else 0.0
        volume = volume_level.scaled_volume(self.current_volume, gain)
        return round(volume * self.sleep_timer.fade(datetime.now(timezone.utc)))

    def _start_levelling(self, ch):
        """A new stream: start at the gain remembered for a live channel (0 dB when unknown)."""
        self.level_store.save()
        self._level_key = ch["name"] if self.is_live(ch) else None
        self.leveller.start(self.level_store.get(self._level_key) if self._level_key else None)
        self.level_gain = self._applied_gain = self.leveller.gain

    def set_even_volume(self, on):
        self.even_volume = bool(on)
        save_app_setting("even_volume", self.even_volume)
        self._applied_gain = None            # apply at the next tick
        self.apply_volume()

    def _tick_sleep_and_level(self):
        """Every second (from _track_progress)."""
        now = datetime.now(timezone.utc)
        action = self.sleep_timer.tick(now)
        if action == "stop":
            self.sleep_now()
            return
        if action == "warn" and self.video_active:
            self._sleep_warning()
        changed = action == "fade"
        playing = bool(self.video_active and self.player and self.player.get_state() == vlc.State.Playing)
        meter = volume_level.METER
        if meter is not None:
            if playing and self.even_volume:
                meter.active.set()
            else:
                meter.active.clear()
        if playing and self.even_volume:
            self.level_gain = self.leveller.update()
            if self._level_key and self.leveller.settled:
                self.level_store.set(self._level_key, self.level_gain)
        if self._applied_gain is None or abs(self.level_gain - self._applied_gain) >= 0.5:
            changed = True
        if changed:
            self._applied_gain = self.level_gain
            self.apply_volume()

    # ---------- sleep timer ----------
    def show_sleep_timer(self):
        """⋯ More → 🌙 Sleep timer: a card with the choices."""
        card = pages.Card(self, title="🌙 " + T("Sleep timer"))
        now = datetime.now(timezone.utc)
        if self.sleep_timer.on:
            at = self.sleep_timer.at
            ctk.CTkLabel(card, text=T("Stops at {time} (in {minutes} min)", time=local_hm(at),
                                      minutes=sleep_timer.minutes_left(at, now)),
                         text_color=C.text_muted).pack(padx=24, pady=(0, 6))
        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.pack(padx=24, pady=6)

        def choose(choice):
            card.destroy()
            self.set_sleep_timer(choice)
        for i, minutes in enumerate(sleep_timer.CHOICES):
            ctk.CTkButton(grid, text=T("{minutes} min", minutes=minutes), width=110, height=34,
                          command=lambda m=minutes: choose(m)).grid(row=i // 3, column=i % 3, padx=4, pady=4)
        end_text = self._sleep_end_text()
        if end_text:
            ctk.CTkButton(card, text=end_text, width=346, height=34,
                          command=lambda: choose(sleep_timer.END)).pack(padx=24, pady=(2, 4))
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(pady=(8, 16))
        if self.sleep_timer.on:
            ctk.CTkButton(row, text=T("Turn off"), width=150, fg_color=C.button, hover_color=C.button_hover,
                          text_color=C.text, command=lambda: choose(None)).pack(side="left", padx=6)
        ctk.CTkButton(row, text=T("Close"), width=150, fg_color=C.button, hover_color=C.button_hover,
                      text_color=C.text, command=card.destroy).pack(side="left", padx=6)
        card.protocol("WM_DELETE_WINDOW", card.destroy)

    def _sleep_end_info(self):
        """(programme end, time left in ms) of what plays, for 'until the end'."""
        ch = self.current_channel
        if not (self.video_active and ch and self.player):
            return None, None
        if self.is_live(ch):
            current, _ = GUIDE.now_next(ch)
            return (current.stop if current else None), None
        length, position = self.player_view().get_length(), self.player.get_time()
        if length and length > 0 and position is not None and position >= 0:
            return None, length - position
        return None, None

    def _sleep_end_text(self):
        programme_end, remaining = self._sleep_end_info()
        if remaining:
            return T("At the end of this video ({time})",
                     time=local_hm(datetime.now(timezone.utc) + timedelta(milliseconds=remaining)))
        if programme_end:
            return T("At the end of this programme ({time})", time=local_hm(programme_end))
        return None

    def set_sleep_timer(self, choice):
        """A menu choice: minutes, sleep_timer.END, or None (off)."""
        self._close_sleep_card()
        if choice is None:
            self.sleep_timer.cancel()
            self.apply_volume()
            self.show_auto_message("Info", T("Sleep timer off"))
            return
        now = datetime.now(timezone.utc)
        programme_end, remaining = self._sleep_end_info()
        at = sleep_timer.deadline(choice, now, programme_end, remaining)
        if at is None:
            return
        self.sleep_timer.set(at)
        self.show_auto_message("Info", T("Sleep timer: playback stops at {time}", time=local_hm(at)))

    def _sleep_warning(self):
        self._close_sleep_card()

        def more():
            self.sleep_timer.extend()
            self.apply_volume()
            self.show_auto_message("Info", T("Sleep timer: playback stops at {time}",
                                             time=local_hm(self.sleep_timer.at)))
        self._sleep_card = ChoiceDialog(self, "🌙 " + T("Sleep timer"),
                                        T("Playback stops in one minute."),
                                        [(T("+15 minutes"), more), (T("Stop now"), self.sleep_now),
                                         (T("Turn off"), lambda: self.set_sleep_timer(None))],
                                        on_cancel=lambda: None)

    def _close_sleep_card(self):
        card, self._sleep_card = self._sleep_card, None
        try:
            if card is not None and card.winfo_exists():
                card.close()
        except Exception:
            pass

    def sleep_now(self):
        """The timer ran out (or Stop now): stop and go to the start screen (positions are kept)."""
        self.sleep_timer.cancel()
        self._close_sleep_card()
        if self.video_active:
            self.go_home(keep_radio=False)
        self.apply_volume()
