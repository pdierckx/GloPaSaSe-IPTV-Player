"""Small question window centred over the player, e.g. "Continue from 23:10?".

Buttons are (text, callback) pairs; the window closes before a callback runs. With
`countdown` seconds the first button is chosen automatically when it runs out (the
remaining seconds replace "{seconds}" in `countdown_text`). Closing the window with ✕ or
Escape runs `on_cancel`. It stays on top, so it also shows over the fullscreen video.
"""
import customtkinter as ctk

from theme import C


class ChoiceDialog(ctk.CTkToplevel):
    def __init__(self, parent, title, message, buttons, on_cancel=None, countdown=0, countdown_text=""):
        super().__init__(parent)
        self.on_cancel = on_cancel
        self.remaining = countdown
        self.countdown_text = countdown_text
        self._job = None
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)
        self.attributes("-topmost", True)

        ctk.CTkLabel(self, text=title, font=ctk.CTkFont(size=17, weight="bold")).pack(padx=28, pady=(18, 4))
        ctk.CTkLabel(self, text=message, wraplength=420, justify="center").pack(padx=28, pady=(0, 6))
        self.countdown_label = ctk.CTkLabel(self, text="", text_color=C.text_muted)
        if countdown:
            self.countdown_label.pack()
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=(10, 18))
        for i, (text, callback) in enumerate(buttons):
            style = {} if i == 0 else dict(fg_color=C.button, hover_color=C.button_hover, text_color=C.text)
            button = ctk.CTkButton(row, text=text, width=150, height=36, command=lambda c=callback: self.choose(c),
                                   **style)
            button.pack(side="left", padx=6)
            if i == 0:
                self.first = callback
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.bind("<Escape>", lambda e: self.cancel())
        self.bind("<Return>", lambda e: self.choose(self.first))

        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.after(50, lambda: (self.lift(), self.focus_force()))
        if countdown:
            self._tick()

    def _tick(self):
        if self.remaining <= 0:
            self.choose(self.first)
            return
        self.countdown_label.configure(text=self.countdown_text.replace("{seconds}", str(self.remaining)))
        self.remaining -= 1
        self._job = self.after(1000, self._tick)

    def choose(self, callback):
        self.close()
        callback()

    def cancel(self):
        self.close()
        if self.on_cancel:
            self.on_cancel()

    def close(self):
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        if self.winfo_exists():
            self.destroy()
