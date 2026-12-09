"""Playback controls shown over the video (movies and series episodes).

Clicking the video shows a bar along its bottom edge: title, rewind / play-pause / forward,
fullscreen, and a progress bar with elapsed and total time that can be dragged to seek.
It hides itself after a few seconds without interaction, or on the next click on the video.

It is a borderless Toplevel rather than a widget inside the player window: libVLC draws
into its own child window, which covers any Tk widget placed in the video area.
"""
import tkinter as tk

import customtkinter as ctk

from i18n import T
from theme import C

BG = "#141414"
HEIGHT = 118
HIDE_AFTER_MS = 4000
TICK_MS = 500
SKIP_SECONDS = 10


def clock(ms):
    """'1:02:03' or '2:03' from milliseconds."""
    seconds = max(0, int(ms or 0) // 1000)
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"


class PlaybackOverlay(tk.Toplevel):
    def __init__(self, app, get_player, anchor, on_fullscreen):
        """get_player: returns the libVLC media player (or None); anchor: the video widget
        the bar is laid over; on_fullscreen: toggles fullscreen."""
        super().__init__(app, bg=BG)
        self.app = app
        self.get_player = get_player
        self.anchor = anchor
        self.on_fullscreen = on_fullscreen
        self.withdraw()
        self.overrideredirect(True)
        self.transient(app)
        self.attributes("-alpha", 0.9)
        self.visible = False
        self.dragging = False
        self._hide_job = self._tick_job = None

        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=16, pady=(10, 0))
        self.title_label = ctk.CTkLabel(top, text="", font=ctk.CTkFont(size=15, weight="bold"),
                                        text_color="white", fg_color=BG, anchor="w")
        self.title_label.pack(side="left", fill="x", expand=True)

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", padx=16, pady=(4, 0))
        self.elapsed_label = ctk.CTkLabel(bar, text="0:00", width=70, fg_color=BG, text_color="#dddddd")
        self.elapsed_label.pack(side="left")
        self.slider = ctk.CTkSlider(bar, from_=0, to=1000, number_of_steps=1000, height=18,
                                    fg_color="#3a3a3a", progress_color=C.accent, button_color=C.highlight,
                                    button_hover_color=C.highlight_hover, bg_color=BG, command=self._on_drag)
        self.slider.set(0)
        self.slider.pack(side="left", fill="x", expand=True, padx=8)
        self.slider.bind("<ButtonRelease-1>", self._on_release)
        self.length_label = ctk.CTkLabel(bar, text="0:00", width=70, fg_color=BG, text_color="#dddddd")
        self.length_label.pack(side="left")

        buttons = tk.Frame(self, bg=BG)
        buttons.pack(pady=(4, 10))
        style = dict(width=110, height=36, fg_color="#2e2e2e", hover_color="#444444", bg_color=BG,
                     font=ctk.CTkFont(size=14))
        ctk.CTkButton(buttons, text=f"⏪ {SKIP_SECONDS} s", command=lambda: self.skip(-SKIP_SECONDS),
                      **style).pack(side="left", padx=6)
        self.play_button = ctk.CTkButton(buttons, text="⏸ " + T("Pause"), command=self.toggle_play,
                                         **{**style, "width": 140, "fg_color": C.accent, "hover_color": C.accent_hover})
        self.play_button.pack(side="left", padx=6)
        ctk.CTkButton(buttons, text=f"{SKIP_SECONDS} s ⏩", command=lambda: self.skip(SKIP_SECONDS),
                      **style).pack(side="left", padx=6)
        ctk.CTkButton(buttons, text="⛶", command=self._fullscreen,
                      **{**style, "width": 44}).pack(side="left", padx=(18, 6))

        # Any use of the bar keeps it up; the mouse resting on it too (see _auto_hide)
        self.bind("<Motion>", lambda e: self._schedule_hide(), add="+")

    # ---------- public ----------
    def toggle(self, title):
        if self.visible:
            self.hide()
        else:
            self.show(title)

    def show(self, title):
        self.title_label.configure(text=title)
        self.visible = True
        self.place_over_video()
        self.deiconify()
        self.lift()
        self._refresh()
        self._schedule_hide()

    def hide(self):
        self.visible = False
        self.dragging = False
        for job in (self._hide_job, self._tick_job):
            if job:
                self.after_cancel(job)
        self._hide_job = self._tick_job = None
        self.withdraw()

    def place_over_video(self):
        """Lay the bar over the bottom of the video, as wide as the video."""
        self.anchor.update_idletasks()
        width = max(self.anchor.winfo_width(), 520)
        x = self.anchor.winfo_rootx()
        y = self.anchor.winfo_rooty() + self.anchor.winfo_height() - HEIGHT
        self.geometry(f"{width}x{HEIGHT}+{x}+{y}")
        # Above the fullscreen window too
        self.attributes("-topmost", bool(self.app.attributes("-fullscreen")))

    # ---------- controls ----------
    def toggle_play(self):
        player = self.get_player()
        if player and player.get_media():
            player.pause() if player.is_playing() else player.play()
            self.after(150, self._refresh)
        self._schedule_hide()

    def skip(self, seconds):
        player = self.get_player()
        if player and player.get_media() and player.is_seekable():
            length = player.get_length()
            target = max(0, player.get_time() + seconds * 1000)
            player.set_time(min(target, length - 1000) if length > 0 else target)
            self.after(150, self._refresh)
        self._schedule_hide()

    def _fullscreen(self):
        self.hide()
        self.on_fullscreen()

    # ---------- progress ----------
    def _on_drag(self, value):
        """While dragging, show the time under the knob; seek on release."""
        self.dragging = True
        player = self.get_player()
        length = player.get_length() if player else 0
        if length > 0:
            self.elapsed_label.configure(text=clock(length * value / 1000))
        self._schedule_hide()

    def _on_release(self, event=None):
        if not self.dragging:
            return
        self.dragging = False
        player = self.get_player()
        if player and player.get_media() and player.is_seekable():
            player.set_position(self.slider.get() / 1000)
            self.after(200, self._refresh)
        self._schedule_hide()

    def _refresh(self):
        """Update time, progress and the play/pause button; repeats while the bar is shown."""
        self._tick_job = None
        if not self.visible:
            return
        player = self.get_player()
        if player is None or not self.winfo_exists():
            self.hide()
            return
        length, now = player.get_length(), player.get_time()
        if not self.dragging:
            self.elapsed_label.configure(text=clock(now))
            if length > 0:
                self.slider.set(min(1000, max(0, now * 1000 / length)))
        self.length_label.configure(text=clock(length) if length > 0 else "--:--")
        self.slider.configure(state="normal" if length > 0 and player.is_seekable() else "disabled")
        playing = player.is_playing()
        self.play_button.configure(text=("⏸ " + T("Pause")) if playing else ("▶ " + T("Play")))
        self.place_over_video()          # follows window moves, resizes and fullscreen
        self._tick_job = self.after(TICK_MS, self._refresh)

    def _schedule_hide(self):
        if self._hide_job:
            self.after_cancel(self._hide_job)
        self._hide_job = self.after(HIDE_AFTER_MS, self._auto_hide)

    def _auto_hide(self):
        self._hide_job = None
        if not self.visible:
            return
        pointer = self.winfo_pointerxy()
        over_bar = (self.winfo_rootx() <= pointer[0] < self.winfo_rootx() + self.winfo_width()
                    and self.winfo_rooty() <= pointer[1] < self.winfo_rooty() + self.winfo_height())
        if self.dragging or over_bar:
            self._schedule_hide()
        else:
            self.hide()
