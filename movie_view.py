"""Movie page shown in the player's video area: cover, details and a Play button.

Opened by clicking a movie in the poster grid (Movies mode). The details (plot, cast,
director, genre, rating, duration, trailer) come from the provider's get_vod_info and are
fetched in the background when the page opens; when playback stops the player comes back
to this page.
"""
import threading
import tkinter as tk
import webbrowser

import customtkinter as ctk

from i18n import T
from theme import C
from playlist_updater import fetch_movie_info, movie_stream_id
from poster_grid import POSTER_H, POSTER_W, display_title

TEXT_WIDTH = 760          # wraplength of the details next to the cover
MAX_CAST = 8              # names shown from the cast list


def _rating(info):
    try:
        value = float(info.get("rating") or 0)
    except (TypeError, ValueError):
        return ""
    return f"★ {value:.1f}" if value > 0 else ""


def _duration(info):
    """'2 h 05 min' from duration 'HH:MM:SS' (or runtime in minutes), '' when unknown."""
    minutes = 0
    parts = str(info.get("duration") or "").split(":")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        minutes = int(parts[0]) * 60 + int(parts[1]) + (int(parts[2]) >= 30)
    if not minutes:
        runtime = str(info.get("runtime") or info.get("episode_run_time") or "")
        if runtime.isdigit() and 0 < int(runtime) < 600:      # some entries hold seconds here
            minutes = int(runtime)
    if not minutes:
        return ""
    hours, minutes = divmod(minutes, 60)
    return T("{hours} h {minutes} min", hours=hours, minutes=f"{minutes:02d}") if hours \
        else T("{minutes} min", minutes=minutes)


def _resolution(info):
    video = info.get("video")
    if isinstance(video, dict) and str(video.get("width", "")).isdigit() and str(video.get("height", "")).isdigit():
        return f"{video['width']}×{video['height']}"
    return ""


def _cast(info):
    names = [n.strip() for n in str(info.get("cast") or info.get("actors") or "").split(",") if n.strip()]
    text = ", ".join(names[:MAX_CAST])
    return text + (", …" if len(names) > MAX_CAST else "")


class MovieView(ctk.CTkFrame):
    def __init__(self, master, image_source, on_play, on_back, run_on_ui, **kwargs):
        super().__init__(master, fg_color=C.surface, **kwargs)
        self.image_source = image_source      # PosterGrid: shared image loading/cache
        self.on_play = on_play
        self.on_back = on_back
        self.run_on_ui = run_on_ui            # schedules a callable on the Tk thread
        self.movie = None
        self.trailer = None
        self._placeholder = tk.PhotoImage(width=POSTER_W, height=POSTER_H)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(10, 6))
        ctk.CTkButton(header, text=T("◀ All movies"), width=110, command=self.on_back).pack(side="left")
        self.title_label = ctk.CTkLabel(header, text="", font=ctk.CTkFont(size=20, weight="bold"), anchor="w")
        self.title_label.pack(side="left", padx=14, fill="x", expand=True)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        self.cover_label = tk.Label(body, image=self._placeholder, bg=C.surface, bd=0)
        self.cover_label.pack(side="left", anchor="n", padx=(0, 20), pady=4)

        details = ctk.CTkFrame(body, fg_color="transparent")
        details.pack(side="left", fill="both", expand=True)
        self.meta_label = ctk.CTkLabel(details, text="", font=ctk.CTkFont(size=14, weight="bold"),
                                       text_color=C.highlight, anchor="w", justify="left", wraplength=TEXT_WIDTH)
        self.meta_label.pack(anchor="w", fill="x", pady=(4, 0))
        self.people_label = ctk.CTkLabel(details, text="", font=ctk.CTkFont(size=12), text_color=C.text_muted,
                                         anchor="w", justify="left", wraplength=TEXT_WIDTH)
        self.people_label.pack(anchor="w", fill="x", pady=(6, 0))
        self.plot_label = ctk.CTkLabel(details, text="", font=ctk.CTkFont(size=13), text_color=C.text_soft,
                                       anchor="nw", justify="left", wraplength=TEXT_WIDTH)
        self.plot_label.pack(anchor="w", fill="x", pady=(12, 0))

        buttons = ctk.CTkFrame(details, fg_color="transparent")
        buttons.pack(anchor="w", pady=(18, 0))
        self.play_button = ctk.CTkButton(buttons, text=T("▶ Play"), width=150, height=40,
                                         font=ctk.CTkFont(size=15, weight="bold"),
                                         command=lambda: self.movie and self.on_play(self.movie))
        self.play_button.pack(side="left")
        self.trailer_button = ctk.CTkButton(buttons, text="🎬 " + T("Trailer"), width=130, height=40,
                                            fg_color=C.button, hover_color=C.button_hover,
                                            text_color=C.text, command=self._open_trailer)
        self.status_label = ctk.CTkLabel(details, text="", text_color=C.text_muted, font=ctk.CTkFont(size=11))
        self.status_label.pack(anchor="w", pady=(8, 0))

    # ---------- public ----------
    def show(self, movie, last_played=False):
        """Show a movie channel dict ({name, logo, url, group}); details load in the background."""
        new_movie = movie is not self.movie
        self.movie = movie
        self.title_label.configure(text=display_title(movie["name"]))
        if not new_movie:
            self._show_played(last_played)
            return
        self.trailer = None
        self.trailer_button.pack_forget()
        self.meta_label.configure(text="")
        self.people_label.configure(text="")
        self.plot_label.configure(text="")
        self._show_played(last_played)
        self.cover_label.configure(image=self._placeholder)
        self.image_source.request_image(
            movie.get("logo"), lambda photo, m=movie: self.movie is m and self.cover_label.configure(image=photo))

        stream_id = movie_stream_id(movie.get("url"))
        if not stream_id:
            self.status_label.configure(text=T("No details available"))
            return
        self.status_label.configure(text=T("Loading details…"))

        def fetch():
            try:
                info, error = fetch_movie_info(stream_id), None
            except Exception as e:
                info, error = {}, e
            self.run_on_ui(lambda: self._show_info(movie, info, error))
        threading.Thread(target=fetch, daemon=True).start()

    # ---------- internals ----------
    def _show_played(self, last_played):
        self.play_button.configure(text=T("▶ Play again") if last_played else T("▶ Play"))

    def _show_info(self, movie, info, error):
        if self.movie is not movie or not self.winfo_exists():
            return
        if error is not None:
            self.status_label.configure(text=T("Details could not be loaded ({error})", error=type(error).__name__))
            return
        year = str(info.get("releasedate") or "")[:4]
        meta = [x for x in (year if year.isdigit() else "", info.get("genre"), _rating(info),
                            _duration(info), _resolution(info)) if x]
        self.meta_label.configure(text="  ·  ".join(meta))
        people = []
        if info.get("director"):
            people.append(T("Director: {name}", name=info["director"]))
        if _cast(info):
            people.append(T("Cast: {names}", names=_cast(info)))
        self.people_label.configure(text="\n".join(people))
        plot = str(info.get("plot") or info.get("description") or "").strip()
        self.plot_label.configure(text=plot)
        self.status_label.configure(text="" if (meta or people or plot) else T("No details available"))
        trailer = str(info.get("youtube_trailer") or "").strip()
        if trailer:
            self.trailer = trailer if trailer.startswith("http") else f"https://www.youtube.com/watch?v={trailer}"
            self.trailer_button.pack(side="left", padx=(10, 0))

    def _open_trailer(self):
        if self.trailer:
            webbrowser.open(self.trailer)
