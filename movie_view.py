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
from playback_overlay import clock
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
    def __init__(self, master, image_source, on_play, on_back, run_on_ui, history=None, my_list=None,
                 on_change=None, downloads=None, on_downloads=None, **kwargs):
        """on_play(movie, start_ms): start_ms > 0 continues where the movie was left off.
        on_change() is called after My list or the watched mark changed here.
        downloads: downloads.DownloadManager (⬇ Download button); on_downloads() opens the Downloads page."""
        super().__init__(master, fg_color=C.surface, **kwargs)
        self.history = history                # watch_history.WatchHistory (optional)
        self.my_list = my_list                # my_list.MyList (optional)
        self.on_change = on_change
        self.downloads = downloads
        self.on_downloads = on_downloads
        self._download_job = None
        self.resume_at = 0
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
                                         command=lambda: self.movie and self.on_play(self.movie, self.resume_at))
        self.play_button.pack(side="left")
        self.restart_button = ctk.CTkButton(buttons, text="⟲ " + T("From the start"), width=150, height=40,
                                            fg_color=C.button, hover_color=C.button_hover, text_color=C.text,
                                            command=lambda: self.movie and self.on_play(self.movie, 0))
        self.progress_label = ctk.CTkLabel(details, text="", text_color=C.ok, font=ctk.CTkFont(size=12),
                                           anchor="w")
        self.progress_label.pack(anchor="w", pady=(6, 0))
        actions = ctk.CTkFrame(details, fg_color="transparent")
        actions.pack(anchor="w", pady=(6, 0))
        small = dict(height=30, fg_color=C.button, hover_color=C.button_hover, text_color=C.text)
        self.list_button = ctk.CTkButton(actions, text="", width=150, command=self._toggle_list, **small)
        if my_list is not None:
            self.list_button.pack(side="left")
        self.watched_button = ctk.CTkButton(actions, text="", width=190, command=self._toggle_watched, **small)
        if history is not None:
            self.watched_button.pack(side="left", padx=(10, 0))
        self.download_button = ctk.CTkButton(actions, text="", width=170, command=self._download, **small)
        if downloads is not None:
            self.download_button.pack(side="left", padx=(10, 0))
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
        """Play button text and progress line from the watch history."""
        url = self.movie.get("url")
        entry = self.history.get(url) if self.history else None
        self.resume_at = self.history.resume_position(url) if self.history else 0
        progress = ""
        if self.resume_at:
            self.play_button.configure(text=T("▶ Continue ({time})", time=clock(self.resume_at)), width=200)
            # right after Play (the Trailer button may already be packed, even while hidden)
            self.restart_button.pack(side="left", padx=(10, 0), before=self.trailer_button
                                     if self.trailer_button.winfo_manager() else None)
            if entry.get("length"):
                progress = T("Stopped at {time} of {length}", time=clock(self.resume_at),
                             length=clock(entry["length"]))
        else:
            watched = bool(entry and entry.get("finished"))
            self.play_button.configure(text=T("▶ Play again") if last_played or watched else T("▶ Play"),
                                       width=150)
            self.restart_button.pack_forget()
            progress = "✓ " + T("Watched") if watched else ""
        self.progress_label.configure(text=progress)
        watched = bool(entry and entry.get("finished"))
        self.watched_button.configure(text=T("Mark as unwatched") if watched else "✓ " + T("Mark as watched"))
        if self.my_list is not None:
            self.list_button.configure(text="★ " + T("In my list") if self.movie in self.my_list
                                       else "☆ " + T("Add to my list"))
        self._show_download()

    def _download(self):
        """Not downloaded yet: queue it; otherwise show it on the Downloads page."""
        if not (self.movie and self.downloads):
            return
        job = self.downloads.get(self.movie)
        if job is None or job["status"] in ("paused", "failed"):
            self.downloads.add(self.movie)
            self._show_download()
        elif self.on_downloads:
            self.on_downloads()

    def _show_download(self):
        """Button text from the download state; refreshed every second while it changes."""
        if not (self.movie and self.downloads) or not self.winfo_exists():
            return
        job = self.downloads.get(self.movie)
        status = job["status"] if job else None
        if status == "done":
            text = "✓ " + T("Downloaded")
        elif status == "downloading":
            text = "⬇ " + (f"{job['done'] * 100 // job['size']} %" if job.get("size") else T("Downloading"))
        elif status in ("queued", "waiting"):
            text = "⬇ " + T("Waiting to download")
        elif status == "paused":
            text = "⬇ " + T("Download paused")
        elif status == "failed":
            text = "⬇ " + T("Download failed: retry")
        else:
            text = "⬇ " + T("Download")
        self.download_button.configure(text=text, width=max(170, 9 * len(text)))
        if status in ("downloading", "queued", "waiting") and self.winfo_ismapped():
            self.after(1000, self._show_download)

    def _toggle_list(self):
        if self.movie and self.my_list is not None:
            self.my_list.toggle(self.movie)
            self._changed()

    def _toggle_watched(self):
        """Watched -> forget it; otherwise (also half-watched) mark it watched."""
        if not (self.movie and self.history):
            return
        url = self.movie.get("url")
        if self.history.is_finished(url):
            self.history.mark_unwatched(url)
        else:
            self.history.mark_finished(url, self.movie.get("name", ""))
        self.history.save()
        self._changed()

    def _changed(self):
        self._show_played(False)
        if self.on_change:
            self.on_change()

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
