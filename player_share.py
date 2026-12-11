"""Share to iPad / device: the share window and the stream_share relay.

Mixin of IPTVPlayer: methods use the player's attributes through self."""
import queue
import time
import customtkinter as ctk
import vlc
import error_log
import remote_control
import stream_share
from epg import GUIDE
from theme import C
from i18n import T
from player_util import load_app_settings, save_app_setting, local_hm
from global_search import INDEX
from poster_grid import display_title
from parental_lock import LOCK
from radio import LIVE_KINDS


FEED_LOST_AFTER = 8          # s without VLC's feed while video plays and a device watches → restart
REPAIR_EVERY = 30            # s between such restarts


class ShareMixin:
    """Part of IPTVPlayer (IPTV_Player.py), which mixes this class in."""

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
        win = self.pages.open(scroll=True)
        win.help_topic = "ipad"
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
            remote_url = self._remote_url()
            codes = [(stream_share.vlc_link(url), T("Scan with the iPad camera to open the stream in VLC"))]
            if remote_url:
                codes.append((remote_url, T("Scan to open the remote control in Safari")))
            images = [(stream_share.qr_image(link, size=170), caption) for link, caption in codes]
            qr = all(image for image, _ in images)
            if qr:
                row = ctk.CTkFrame(win, fg_color="transparent")
                row.pack(pady=(4, 2))
                self._share_qr = []
                for image, caption in images:
                    column = ctk.CTkFrame(row, fg_color="transparent")
                    column.pack(side="left", padx=14)
                    self._share_qr.append(ctk.CTkImage(light_image=image, dark_image=image, size=image.size))
                    ctk.CTkLabel(column, text="", image=self._share_qr[-1]).pack()
                    ctk.CTkLabel(column, text=caption, text_color=C.text_muted, font=ctk.CTkFont(size=12),
                                 wraplength=200).pack()
            self._address_row(win, T("Stream"), url)
            if remote_url:
                self._address_row(win, T("Remote"), remote_url)
            open_it = (T("Scan the QR code, or in VLC tap Network → Open Network Stream and enter the address above.")
                       if qr else T("In VLC tap Network → Open Network Stream and enter the address above."))
            steps = "\n".join((
                "1. " + T("Install VLC for iOS from the App Store."),
                "2. " + T("Connect the iPad to the same Wi-Fi network as this PC."),
                "3. " + open_it,
                "4. " + T("Change channels here as you like: the address stays the same and the iPad "
                          "continues with the new channel after a short pause."),
            ) + (("5. " + T("Remote control: open the second address in Safari on the iPad to pause, "
                            "seek or change channel on this PC (the iPad follows)."),) if remote_url else ()))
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

    def _address_row(self, win, caption, url):
        row = ctk.CTkFrame(win, fg_color="transparent")
        row.pack(pady=(8, 0))
        ctk.CTkLabel(row, text=caption, width=70, anchor="e", text_color=C.text_muted).pack(side="left", padx=(0, 8))
        entry = ctk.CTkEntry(row, width=330, font=ctk.CTkFont(size=14, weight="bold"), justify="center")
        entry.insert(0, url)
        entry.configure(state="readonly")
        entry.pack(side="left", padx=(0, 8))

        def copy():
            self.clipboard_clear()
            self.clipboard_append(url)
        ctk.CTkButton(row, text="📋 " + T("Copy"), width=80, fg_color=C.button,
                      hover_color=C.button_hover, text_color=C.text, command=copy).pack(side="left")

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
        self._share_repaired = 0
        self._start_remote()
        self._after_share_change()
        self.safe_after(2000, lambda: self._watch_share_feed(relay))

    def _watch_share_feed(self, relay):
        """While a device watches, check every 2 s that VLC still feeds the relay. VLC can play
        on while its sharing output has stopped; the device then only gets filler (a black
        picture). Restarting the stream sets that output up again; logged to find the cause."""
        if relay is not self.share_relay or not relay.running:
            return                           # sharing stopped or restarted
        self.safe_after(2000, lambda: self._watch_share_feed(relay))
        if self.video_active:
            self.apply_volume()              # a new stream's sound starts at full volume in the mixer
        if not (relay.client_count and self.video_active and self.current_channel and self.player):
            return
        if self._zap_target or self.player.get_state() != vlc.State.Playing:
            return                           # switching or paused: no feed expected
        idle = relay.feed_idle()
        now = time.monotonic()
        if idle < FEED_LOST_AFTER or now - self._share_repaired < REPAIR_EVERY:
            return
        self._share_repaired = now
        error_log.error(
            f"Sharing: VLC plays but its feed for the device stopped {idle:.0f} s ago "
            f"(item {self.current_content_type}: {self.current_channel.get('name')}; "
            f"feed port {relay.source_port}, {relay.feed_errors} failed connects, last {relay.last_error}); "
            "restarting the stream")
        self._after_share_change()

    def stop_sharing(self):
        self._stop_relay()
        self._after_share_change()

    def _stop_relay(self):
        """Close the shared address (devices' streams end). Also when the player closes."""
        if self.share_relay:
            self.share_relay.stop()
            self.share_relay = None
        if self.remote:
            self.remote.stop()
            self.remote = None

    def _after_share_change(self):
        """Play the current video again so the change takes effect (VLC sets the output up when it
        opens a stream); a movie or episode continues where it was. Then update menu and window."""
        if self.video_active and self.current_channel and self.player:
            position = 0
            if self.current_content_type not in LIVE_KINDS and self.player.is_seekable():
                position = self.player.get_time()
            self._play_channel(self.current_channel)
            if position > 0:
                self._seek_when_playing(position)
        label = "📱  " + T("Share to iPad / device") + ("  ✓" if self.share_relay else "")
        self.more_menu.entryconfigure(self.more_menu.index("end"), label=label)
        self._fill_share_window()

    # ---------- remote control page (remote_control.py), runs while sharing ----------
    def _start_remote(self):
        key = load_app_settings().get("remote_key")
        if not isinstance(key, str) or len(key) < 8:
            key = remote_control.new_key()   # kept, so a bookmark on the iPad keeps working
            save_app_setting("remote_key", key)
        server = remote_control.start_server(key)
        if server is None:
            error_log.error(f"Remote control: no free port in {remote_control.PORTS[0]}–{remote_control.PORTS[-1]}")
            return
        self.remote = server
        server.index = INDEX                 # search on the page (global_search.py)
        server.allowed = LOCK.allows_entry   # without locked categories (parental_lock.py)
        INDEX.load_async()
        self._remote_ip = stream_share.local_ip()
        self._remote_favs = (None, [])
        self._remote_tick(server)

    def _remote_url(self):
        if not self.remote:
            return None
        return f"http://{self._remote_ip}:{self.remote.port}/{self.remote.key}"

    def _remote_tick(self, server):
        """Every 0.4 s while the page is served: run what the page asked, then publish the state."""
        if server is not self.remote:
            return
        for _ in range(20):
            try:
                action, value = server.commands.get_nowait()
            except queue.Empty:
                break
            try:
                self._remote_command(action, value)
            except Exception as e:
                error_log.error(f"Remote control: {action} failed", e)
        try:
            server.state = self._remote_state()
        except Exception as e:
            error_log.error("Remote control: state failed", e)
        self.safe_after(400, lambda: self._remote_tick(server))

    def _remote_command(self, action, value):
        player, active = self.player_view(), self.video_active and self.player
        if action == "toggle" and active:
            self.toggle_pause()
        elif action == "seek" and active and player.is_seekable():
            self.seek_relative(value)
        elif action == "seek_to" and active and player.is_seekable() and player.get_length() > 0:
            player.set_time(int(value * player.get_length()))
        elif action == "volume":
            self.current_volume = value
            self.apply_volume()
        elif action == "zap":
            self.zap(value)
        elif action == "back":
            self.zap_back()
        elif action == "open":               # a search result on the page
            entry = self.remote.tokens.get(value) if self.remote else None
            if entry:
                self._remote_open(entry["kind"], {**entry, "play": True})
        elif action == "resume":             # a Continue watching item on the page
            item = next((i for i in self.history.continue_watching(50) if i["key"] == value), None)
            if item:
                self._remote_open(item["kind"], {**item, "resume": True})
        elif action == "channel" and self.current_content_type in LIVE_KINDS:
            channel = next((ch for ch in self.channels if ch["name"] == value), None)
            if channel:
                self._cancel_zap()
                self._select_in_list(channel)
                self._play_channel(channel)

    def _remote_open(self, kind, item):
        """Play a search result or Continue watching item chosen on the remote page: in the
        playlist already shown, or after switching to its kind (open_search_result then)."""
        self.pages.close_all()
        if self.current_content_type == kind and self.channels:
            if self.current_category != "All":
                self.select_category("All")  # the item may not be in the category shown
            self.open_search_result(item)
        else:
            self.enter_mode(kind, "All", open_item=item)

    def _remote_continue(self):
        """Continue watching for the page: [{key, name, detail}]."""
        result = []
        for item in self.history.continue_watching(12):
            if LOCK.is_locked({"group": item.get("group")}, item["kind"]):
                continue
            if len(result) == 6:
                break
            name = item.get("name", "")
            if item["kind"] == "Series":
                series = item.get("series") or name
                title = display_title(series)
                episode = name[len(series):].strip(" -") if name.startswith(series) else ""
            else:
                title, episode = display_title(name), ""
            if item.get("up_next"):
                detail = T("Next episode")
            elif item.get("left"):
                detail = T("{minutes} min left", minutes=max(1, round(item["left"] / 60000)))
            else:
                detail = ""
            result.append({"key": item["key"], "name": title,
                           "detail": "  ·  ".join(x for x in (episode, detail) if x)})
        return result

    def _remote_favourites(self):
        """Live favourites in playlist order (cached until the list or the favourites change)."""
        if self.current_content_type not in LIVE_KINDS:
            return []
        key = (id(self.channels), len(self.channels), tuple(self.favorite_order), self.current_content_type)
        if self._remote_favs[0] != key:
            position = {name: i for i, name in enumerate(self.favorite_order)}
            favs = [ch for ch in self.channels if ch["name"] in position and self.channel_matches_content_type(ch)]
            self._remote_favs = (key, sorted(favs, key=lambda ch: position[ch["name"]]))
        return [ch["name"] for ch in self._remote_favs[1] if not LOCK.is_locked(ch, "Live")]

    def _remote_state(self):
        channel = self.current_channel if self.video_active and self.player else None
        state = {"kind": "none", "volume": self.current_volume, "favourites": self._remote_favourites(),
                 "continue": self._remote_continue(),
                 "watch": stream_share.vlc_link(f"http://{self._remote_ip}:{self.share_relay.port}{stream_share.PATH}")
                 if self.share_relay else None}
        if channel is None:
            return state
        player = self.player_view()
        live = self.is_live(channel)
        state.update(kind="live" if live else "vod", title=channel["name"], subtitle="",
                     playing=bool(player.is_playing()), paused=player.get_state() == vlc.State.Paused,
                     zap=live and self.current_content_type in LIVE_KINDS)
        if live:
            if GUIDE.state == "ready":
                now, _ = GUIDE.now_next(channel)
                if now:
                    state["subtitle"] = f"{local_hm(now.start)}–{local_hm(now.stop)}  {now.title}"
        else:
            state.update(position=max(0, player.get_time()), length=max(0, player.get_length()))
        return state
