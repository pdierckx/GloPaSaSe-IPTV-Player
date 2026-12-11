"""Share to iPad / device: the share window and the stream_share relay.

Mixin of IPTVPlayer: methods use the player's attributes through self."""
import time
import customtkinter as ctk
import vlc
import error_log
import stream_share
from theme import C
from i18n import T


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
        self._share_repaired = 0
        self._after_share_change()
        self.safe_after(2000, lambda: self._watch_share_feed(relay))

    def _watch_share_feed(self, relay):
        """While a device watches, check every 2 s that VLC still feeds the relay. VLC can play
        on while its sharing output has stopped; the device then only gets filler (a black
        picture). Restarting the stream sets that output up again; logged to find the cause."""
        if relay is not self.share_relay or not relay.running:
            return                           # sharing stopped or restarted
        self.safe_after(2000, lambda: self._watch_share_feed(relay))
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
