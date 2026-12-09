import tkinter as tk
from tkinter import ttk
import datetime
import json
import threading

from i18n import T, format_date, load_language

FAVORITES_FILE = "favorites.json"

# Button colours: lighter than the #0f0f0f window background so the tiles stand out
TILE_BG = "#2b2b2b"
TILE_HOVER_BG = "#3a3a3a"
TILE_BORDER = "#444444"


class IPTVPlayerUI:
    def __init__(self, root, on_select=None):
        """on_select(choice) is called with "Live", "Movies", "Series", "Favorites",
        "Recordings", "Scheduling", "Settings" or "Exit" when a button is clicked."""
        self.root = root
        self.on_select = on_select
        load_language()
        self.root.title(T("My IPTV Player"))
        self.root.geometry("1280x720")
        self.root.configure(bg="#0f0f0f")
        self.root.minsize(1024, 600)
        
        # Fonts
        self.font_large = ("Segoe UI", 24, "bold")
        self.font_medium = ("Segoe UI", 14)
        self.font_small = ("Segoe UI", 11)
        self.font_tile = ("Segoe UI", 15, "bold")
        
        self.setup_ui()
        
    def setup_ui(self):
        main_frame = tk.Frame(self.root, bg="#0f0f0f")
        main_frame.pack(fill="both", expand=True, padx=30, pady=30)
        
        # === HEADER ===
        header = tk.Frame(main_frame, bg="#0f0f0f", height=110)
        header.pack(fill="x", pady=(0, 40))
        header.pack_propagate(False)
        
        # Logo (centered)
        logo_frame = tk.Frame(header, bg="#0f0f0f")
        logo_frame.place(relx=0.5, rely=0.5, anchor="center")
        
        self.logo_label = tk.Label(
            logo_frame,
            text="IPTV",
            font=("Segoe UI", 48, "bold"),
            fg="#00d4ff",
            bg="#0f0f0f"
        )
        self.logo_label.pack()
        
        tk.Label(
            logo_frame,
            text=T("PREMIUM PLAYER"),
            font=("Segoe UI", 11),
            fg="#666666",
            bg="#0f0f0f"
        ).pack()
        
        # Settings button (top right)
        settings_btn = tk.Button(
            header,
            text="⚙️  " + T("Settings"),
            font=self.font_medium,
            fg="#cccccc",
            bg=TILE_BG,
            activebackground=TILE_HOVER_BG,
            activeforeground="white",
            relief="flat",
            padx=25,
            pady=10,
            command=self.open_settings
        )
        settings_btn.place(relx=1.0, rely=0.5, anchor="e", x=-20)

        # Exit button (top left, mirrors Settings)
        tk.Button(
            header,
            text="⏻  " + T("Exit"),
            font=self.font_medium,
            fg="#cccccc",
            bg=TILE_BG,
            activebackground="#8b1e1e",
            activeforeground="white",
            relief="flat",
            padx=25,
            pady=10,
            command=self.exit_app
        ).place(relx=0.0, rely=0.5, anchor="w", x=20)
        
        # === MAIN BUTTONS AREA ===
        # Fixed-size tiles, centered in the available space
        buttons_area = tk.Frame(main_frame, bg="#0f0f0f")
        buttons_area.pack(fill="both", expand=True)

        buttons_frame = tk.Frame(buttons_area, bg="#0f0f0f")
        buttons_frame.place(relx=0.5, rely=0.5, anchor="center")

        fav_count = len(self.load_favorites())
        rows = [
            # Row 1: content
            [
                (T("LIVE"), "📡", "#ff2d55", self.show_live),
                (T("MOVIES"), "🎥", "#00b4ff", self.show_movies),
                (T("SERIES"), "📺", "#39ff14", self.show_series),
            ],
            # Row 2: personal
            [
                (T("FAVORITES ({count})", count=fav_count), "⭐", "#ffc107", self.show_favorites),
                (T("RECORDINGS"), "📁", "#ff7a1a", self.show_recordings),
                (T("SCHEDULING"), "🗓", "#b388ff", self.show_scheduling),
            ],
        ]
        for row, tiles in enumerate(rows):
            for col, (text, icon, accent, command) in enumerate(tiles):
                self.create_category_button(buttons_frame, col, row, text, icon, accent, command)
        
        # === FOOTER ===
        footer = tk.Frame(main_frame, bg="#0f0f0f", height=60)
        footer.pack(fill="x", side="bottom", pady=(30, 0))
        footer.pack_propagate(False)
        
        # Left status
        # Left: subscription end date (fetched from the provider in the background)
        self.account_label = tk.Label(footer, text=T("Subscription: checking…"), fg="#666666", bg="#0f0f0f",
                                      font=self.font_small)
        self.account_label.pack(side="left", padx=15)
        self._account_result = None
        threading.Thread(target=self._fetch_account, daemon=True).start()
        self.root.after(200, self._show_account)
        
        # Right: Date & Time (dynamic)
        self.datetime_label = tk.Label(
            footer,
            text="",
            fg="lightyellow", #fg="#888888",
            bg="#0f0f0f",
            font=self.font_small
        )
        self.datetime_label.pack(side="right", padx=15)

        # Center: Version
        tk.Label(footer, text="v0.92", fg="#666666", bg="#0f0f0f",
                font=self.font_small).pack(side="left", expand=True)
        
        # Start the clock
        self.update_datetime()
    
    TILE_WIDTH = 200
    TILE_HEIGHT = 130

    def create_category_button(self, parent, col, row, text, icon, accent_color, command):
        frame = tk.Frame(parent, bg=TILE_BG, relief="flat", bd=0,
                         highlightthickness=1, highlightbackground=TILE_BORDER,
                         width=self.TILE_WIDTH, height=self.TILE_HEIGHT)
        frame.grid(row=row, column=col, padx=10, pady=10)
        frame.pack_propagate(False)  # keep the tile at a fixed size

        # Accent strip first so the button fills the remaining space above it
        tk.Frame(frame, bg=accent_color, height=4).pack(fill="x", side="bottom")

        btn = tk.Button(
            frame,
            text=f"{icon}\n{text}",
            font=self.font_tile,
            fg="white",
            bg=TILE_BG,
            activebackground=accent_color,
            activeforeground="white",
            relief="flat",
            bd=0,
            cursor="hand2",
            command=command
        )
        btn.pack(fill="both", expand=True, padx=2, pady=(2, 0))

        btn.bind("<Enter>", lambda e: btn.config(bg=TILE_HOVER_BG, fg=accent_color))
        btn.bind("<Leave>", lambda e: btn.config(bg=TILE_BG, fg="white"))

        return frame

    def load_favorites(self):
        try:
            with open(FAVORITES_FILE, "r", encoding="utf-8") as f:
                return json.load(f).get("favorites", [])
        except (OSError, ValueError):
            return []
    
    def _fetch_account(self):
        try:
            from playlist_updater import fetch_account_info, subscription_text
            self._account_result = subscription_text(fetch_account_info())
        except Exception as e:
            self._account_result = (T("Subscription: unknown ({error})", error=type(e).__name__), "#666666")

    def _show_account(self):
        """Poll for the background result (Tk must only be touched from this thread)."""
        if self._account_result is None:
            self.root.after(200, self._show_account)
            return
        text, colour = self._account_result
        try:
            self.account_label.configure(text=text, fg=colour)
        except tk.TclError:
            pass

    def update_datetime(self):
        now = datetime.datetime.now()
        date_str = format_date(now, "long")
        time_str = now.strftime("%H:%M:%S")
        self.datetime_label.config(text=f"{date_str}   |   {time_str}")
        # Update every second
        self.root.after(1000, self.update_datetime)
    
    def _select(self, choice):
        if self.on_select:
            self.on_select(choice)
            return True
        return False

    def exit_app(self):
        """Close the start screen without a choice: the app ends the same way as with ✕."""
        if not self._select("Exit"):
            self.root.destroy()

    def open_settings(self):
        if self._select("Settings"):
            return
        win = tk.Toplevel(self.root)
        win.title("Settings")
        win.geometry("700x500")
        win.configure(bg="#0f0f0f")
        tk.Label(win, text="Settings Panel\n(Your preferences, playback, providers, etc.)", 
                fg="white", bg="#0f0f0f", font=("Segoe UI", 18)).pack(pady=100)
    
    def show_live(self):
        self._select("Live")

    def show_movies(self):
        self._select("Movies")

    def show_series(self):
        self._select("Series")

    def show_favorites(self):
        self._select("Favorites")

    def show_recordings(self):
        self._select("Recordings")

    def show_scheduling(self):
        self._select("Scheduling")

if __name__ == "__main__":
    root = tk.Tk()
    app = IPTVPlayerUI(root)
    root.mainloop()