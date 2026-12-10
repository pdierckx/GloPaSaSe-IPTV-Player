"""Channel banner laid over the top-left of the video while zapping live channels:
position in the list, channel name, what's on now and next, and a key hint.

Like playback_overlay.PlaybackOverlay it is a borderless Toplevel (a Tk widget inside the
video area would be covered by VLC's child window), dark in every theme because it lies
over the video, and topmost while the player is fullscreen. It hides after HIDE_AFTER ms.
"""
import tkinter as tk

BG = "#141414"
HIDE_AFTER = 4000


class ChannelBanner(tk.Toplevel):
    def __init__(self, app, anchor, accent):
        super().__init__(app, bg=BG)
        self.app = app
        self.anchor = anchor                 # the video widget it lies over
        self.withdraw()
        self.overrideredirect(True)
        self.transient(app)
        self.attributes("-alpha", 0.9)
        self._hide_job = None
        tk.Frame(self, bg=accent, width=6).pack(side="left", fill="y")
        body = tk.Frame(self, bg=BG)
        body.pack(side="left", fill="both", expand=True, padx=16, pady=10)
        self.number_label = tk.Label(body, text="", bg=BG, fg="#9a9a9a", font=("Segoe UI", 10), anchor="w")
        self.number_label.pack(fill="x")
        self.name_label = tk.Label(body, text="", bg=BG, fg="white", font=("Segoe UI", 18, "bold"), anchor="w")
        self.name_label.pack(fill="x")
        self.now_label = tk.Label(body, text="", bg=BG, fg="#e6e6e6", font=("Segoe UI", 12), anchor="w",
                                  justify="left")
        self.now_label.pack(fill="x", pady=(4, 0))
        self.next_label = tk.Label(body, text="", bg=BG, fg="#a8a8a8", font=("Segoe UI", 11), anchor="w",
                                   justify="left")
        self.next_label.pack(fill="x")
        self.hint_label = tk.Label(body, text="", bg=BG, fg="#777777", font=("Segoe UI", 9), anchor="w")
        self.hint_label.pack(fill="x", pady=(6, 0))

    def show(self, number, name, now="", upcoming="", hint="", hide_after=HIDE_AFTER):
        """hide_after: ms, or None to stay until hide() (the reconnect message)."""
        for label, text in ((self.number_label, number), (self.name_label, name), (self.now_label, now),
                            (self.next_label, upcoming), (self.hint_label, hint)):
            label.configure(text=text)
        width = max(380, min(self.anchor.winfo_width() - 40, 720))
        for label in (self.now_label, self.next_label):
            label.configure(wraplength=width - 50)
        self.update_idletasks()
        fullscreen = bool(self.app.attributes("-fullscreen"))
        self.attributes("-topmost", fullscreen)  # before placing: see date_picker on -topmost
        x = self.anchor.winfo_rootx() + 20
        y = self.anchor.winfo_rooty() + 20
        self.geometry(f"{width}x{self.winfo_reqheight()}+{x}+{y}")
        self.deiconify()
        self.lift()
        if self._hide_job:
            self.after_cancel(self._hide_job)
        self._hide_job = self.after(hide_after, self.hide) if hide_after else None

    def hide(self):
        if self._hide_job:
            self.after_cancel(self._hide_job)
            self._hide_job = None
        if self.winfo_exists():
            self.withdraw()
