"""Grid of posters shown in the player's video area while nothing plays: movies in Movies
mode, one poster per series (series_catalog.group_series) in Series mode.

Posters come from each item's logo (mostly image.tmdb.org). They are downloaded by a
small thread pool, using TMDB's small 'w185' variant (~20 KB instead of ~120 KB),
cover-cropped (landscape stills letterboxed) to the tile size and cached in memory and
on disk (CACHE_DIR), so a page seen before shows instantly. request_image() lets other
views (the series page) use the same loading and cache. Worker threads never touch Tk: finished images go through
a queue that the Tk thread polls.
"""
import hashlib
import io
import os
import queue
import re
import tkinter as tk
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

import customtkinter as ctk

from i18n import T
from theme import C
import requests
from PIL import Image, ImageTk

POSTER_W, POSTER_H = 150, 225
WATCHED_COLOUR = "#2e7d32"       # green ✓ badge (a meaningful colour: same in every theme)
TILE_PAD = 10
PAGE_SIZE = 48
# In LOCALAPPDATA, not the project folder: the H: drive stores each ~11 KB poster in a
# ~256 KB block, so caching all ~32k posters there would take ~8 GB instead of ~350 MB.
CACHE_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "IPTV_Player", "posters")
MEMORY_CACHE = 600            # PhotoImages kept in memory

TMDB_SIZE_RE = re.compile(r"(image\.tmdb\.org/t/p/)[^/]+/")
NAME_PREFIX_RE = re.compile(r"^\s*[A-Za-z0-9+]{2,5}\s*[-|:]\s*")


def small_poster_url(url):
    """TMDB serves any size from the same path: ask for a 185 px wide poster."""
    return TMDB_SIZE_RE.sub(r"\1w185/", url, count=1)


def display_title(name):
    """'EN - The King's Speech (2010)' -> "The King's Speech (2010)"."""
    return NAME_PREFIX_RE.sub("", name, count=1) or name


def fetch_poster(url):
    """Worker thread: the poster for url as a POSTER_W×POSTER_H PIL image (disk cache or
    download), or None. Also used by the start screen's Continue watching row."""
    path = os.path.join(CACHE_DIR, hashlib.sha1(url.encode("utf-8")).hexdigest() + ".jpg")
    image = None
    try:
        if os.path.exists(path):
            image = Image.open(path)
            image.load()
        else:
            for candidate in dict.fromkeys([small_poster_url(url), url]):
                try:
                    response = requests.get(candidate, timeout=10)
                    if response.status_code == 200 and response.content:
                        image = Image.open(io.BytesIO(response.content))
                        image.load()
                        break
                except Exception:
                    continue
            if image is not None:
                image = PosterGrid._fit(image)
                os.makedirs(CACHE_DIR, exist_ok=True)
                image.save(path, "JPEG", quality=85)
    except Exception:
        image = None
    return image


class PosterGrid(ctk.CTkFrame):
    def __init__(self, master, on_play, badges=None, on_menu=None, **kwargs):
        """badges(item) -> {"watched": bool, "progress": 0..1 or None, "in_list": bool, "downloaded": bool}
        draws the marks on a poster; on_menu(item, event) is called on a right-click."""
        super().__init__(master, fg_color=C.surface, **kwargs)
        self.on_play = on_play
        self.badges = badges
        self.on_menu = on_menu
        self.items = []
        self.noun = "movies"
        self.page = 0
        self._callbacks = {}              # url -> [callable(PhotoImage)] for request_image()
        self._generation = 0              # bumps on every re-render; stale results are ignored
        self._labels = {}                 # url -> [tk.Label] on the current page
        self._photos = OrderedDict()      # url -> PhotoImage (LRU)
        self._results = queue.Queue()
        self._pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix="poster")
        self._columns = 0
        self._placeholder = ImageTk.PhotoImage(Image.new("RGB", (POSTER_W, POSTER_H), (60, 60, 60)))
        os.makedirs(CACHE_DIR, exist_ok=True)

        # Header: count + paging
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(10, 4))
        self.info_label = ctk.CTkLabel(header, text="", font=ctk.CTkFont(size=14, weight="bold"))
        self.info_label.pack(side="left")
        self.next_btn = ctk.CTkButton(header, text=T("Next ▶"), width=90, command=lambda: self.go_page(self.page + 1))
        self.next_btn.pack(side="right", padx=(6, 0))
        self.page_label = ctk.CTkLabel(header, text="")
        self.page_label.pack(side="right", padx=8)
        self.prev_btn = ctk.CTkButton(header, text=T("◀ Prev"), width=90, command=lambda: self.go_page(self.page - 1))
        self.prev_btn.pack(side="right")

        self.scroll = ctk.CTkScrollableFrame(self, fg_color=C.surface)
        self.scroll.pack(fill="both", expand=True, padx=6, pady=6)
        # Plain tkinter bind: CTkFrame.bind() attaches to an inner canvas, so the frame's own
        # <Configure> (its real width once laid out) would never reach _on_resize.
        tk.Frame.bind(self, "<Configure>", self._on_resize, "+")
        self._resize_job = None
        self.after(50, self._poll_results)

    # ---------- public ----------
    def show(self, items, noun="movies"):
        """Show these items ({name, logo, ...}: movie channels or grouped series) from the first page."""
        self.items = list(items)
        self.noun = noun
        self.page = 0
        self._render()

    def refresh(self):
        """Redraw the current page (e.g. after watched marks changed), keeping the scroll position."""
        if self.items:
            self._render(keep_scroll=True)

    def request_image(self, url, callback):
        """Call callback(PhotoImage) on the Tk thread once the poster for url is available."""
        if not url:
            return
        photo = self._photos.get(url)
        if photo:
            callback(photo)
            return
        first = url not in self._callbacks
        self._callbacks.setdefault(url, []).append(callback)
        if first:
            self._pool.submit(self._fetch, url, None)

    def go_page(self, page):
        pages = self._page_count()
        if 0 <= page < pages and page != self.page:
            self.page = page
            self._render()

    def destroy(self):
        self._pool.shutdown(wait=False, cancel_futures=True)
        super().destroy()

    # ---------- layout ----------
    def _page_count(self):
        return max(1, -(-len(self.items) // PAGE_SIZE))

    # Outer width of one tile: poster + label padding (2×4) + grid padding (2×TILE_PAD)
    TILE_OUTER_W = POSTER_W + 8 + 2 * TILE_PAD

    def _available_width(self):
        """Width the grid can use, or 0 while nothing is laid out yet. Measures this (outer)
        frame: the scrollable frame's inner part is only as wide as its tiles."""
        for widget in (self, self.master):
            width = widget.winfo_width()
            if width > 50:
                return width
        return 0

    def _fit_columns(self):
        width = self._available_width()
        if not width:
            return 0
        return max(1, (width - 40) // self.TILE_OUTER_W)   # 40: scrollbar + frame padding

    def _on_resize(self, event=None):
        if event is not None and event.widget is not self:
            return
        # Debounced: dragging the window edge fires many events
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(100, self._apply_resize)

    def _apply_resize(self):
        self._resize_job = None
        if self.items and self._fit_columns() not in (0, self._columns):
            self._render(keep_scroll=True)

    def _render(self, keep_scroll=False):
        self._generation += 1
        for child in self.scroll.winfo_children():
            child.destroy()
        self._labels = {}
        columns = self._fit_columns()
        if not columns and self.items:
            # Not laid out yet: never fall back to a single column, try again shortly
            self.after(100, lambda: self._render(keep_scroll))
            return
        self._columns = columns or 1

        total, pages = len(self.items), self._page_count()
        start = self.page * PAGE_SIZE
        page_items = self.items[start:start + PAGE_SIZE]
        icon = "📺" if self.noun == "series" else "🎬"
        self.info_label.configure(text=f"{icon} " + T("{count} " + self.noun, count=total) if total
                                  else T(f"No {self.noun} match"))
        self.page_label.configure(text=T("Page {page} / {pages}", page=self.page + 1, pages=pages))
        self.prev_btn.configure(state="normal" if self.page > 0 else "disabled")
        self.next_btn.configure(state="normal" if self.page < pages - 1 else "disabled")

        for i, item in enumerate(page_items):
            self._make_tile(item, i // self._columns, i % self._columns)
        if not keep_scroll:
            try:
                self.scroll._parent_canvas.yview_moveto(0)
            except Exception:
                pass

    def _make_tile(self, item, row, col):
        tile = tk.Frame(self.scroll, bg=C.panel, cursor="hand2")
        tile.grid(row=row, column=col, padx=TILE_PAD, pady=TILE_PAD, sticky="n")
        url = item.get("logo") or ""
        photo = self._photos.get(url)
        if photo:
            self._photos.move_to_end(url)
        image_label = tk.Label(tile, image=photo or self._placeholder, bg=C.panel, bd=0)
        image_label.pack(padx=4, pady=(4, 2))
        text = display_title(item.get("name", ""))
        if len(text) > 44:                  # keep the title to two lines under the poster
            text = text[:42].rstrip() + "…"
        if item.get("is_series"):           # third line: seasons and episode count
            seasons = len([s for s in item.get("seasons", []) if s])
            count = len(item.get("episodes", []))
            episodes = T("{count} ep.", count=count)
            if seasons:
                text += "\n" + (T("1 season") if seasons == 1 else T("{count} seasons", count=seasons)) + " · " + episodes
            else:
                text += "\n" + episodes
        title = tk.Label(tile, text=text, bg=C.panel, fg=C.text,
                         font=("Segoe UI", 9), wraplength=POSTER_W, justify="center",
                         height=3 if item.get("is_series") else 2)
        title.pack(padx=4, pady=(0, 4))

        def play(event=None, item=item):
            self.on_play(item)

        def hover(on):
            color = C.button if on else C.panel
            for w in (tile, image_label, title):
                w.configure(bg=color)

        marks = self._draw_badges(image_label, item)
        for w in (tile, image_label, title, *marks):
            w.bind("<Button-1>", play)
            w.bind("<Enter>", lambda e: hover(True))
            w.bind("<Leave>", lambda e: hover(False))
            if self.on_menu:
                w.bind("<Button-3>", lambda e, item=item: self.on_menu(item, e))

        if url and not photo:
            first = url not in self._labels
            self._labels.setdefault(url, []).append(image_label)
            if first:
                self._pool.submit(self._fetch, url, self._generation)

    def _draw_badges(self, image_label, item):
        """Watched / progress / My list marks laid over a poster; returns their widgets."""
        badges = self.badges(item) if self.badges else None
        if not badges:
            return []
        marks = []
        progress = badges.get("progress")
        if progress is not None and not badges.get("watched"):
            track = tk.Frame(image_label, bg="#1b1b1b", height=6)
            track.place(relx=0, rely=1, anchor="sw", relwidth=1)
            fill = tk.Frame(track, bg=WATCHED_COLOUR if progress >= 0.999 else C.accent)
            fill.place(relx=0, rely=0, relheight=1, relwidth=max(0.04, min(1.0, progress)))
            marks += [track, fill]
        if badges.get("watched"):
            check = tk.Label(image_label, text="✓", bg=WATCHED_COLOUR, fg="white",
                             font=("Segoe UI", 11, "bold"), padx=5, pady=0)
            check.place(x=6, y=6)
            marks.append(check)
        if badges.get("downloaded"):
            arrow = tk.Label(image_label, text="⬇", bg="#1b1b1b", fg="#7fd1ff",
                             font=("Segoe UI", 11, "bold"), padx=4, pady=0)
            arrow.place(relx=1, rely=1, x=-6, y=-12, anchor="se")
            marks.append(arrow)
        if badges.get("in_list"):
            star = tk.Label(image_label, text="★", bg="#1b1b1b", fg="#f5c518",
                            font=("Segoe UI", 12, "bold"), padx=4, pady=0)
            star.place(relx=1, x=-6, y=6, anchor="ne")
            marks.append(star)
        return marks

    # ---------- loading ----------
    def _fetch(self, url, generation):
        """Worker thread: PIL image for a poster URL (disk cache or download), or None."""
        if generation is not None and generation != self._generation:   # page already left: skip
            return
        image = fetch_poster(url)
        self._results.put((url, generation, image))

    @staticmethod
    def _fit(image):
        """Cover-crop portrait images to the tile size; letterbox landscape ones (episode stills)."""
        image = image.convert("RGB")
        if image.width > image.height:
            scale = POSTER_W / image.width
            image = image.resize((POSTER_W, max(1, round(image.height * scale))), Image.LANCZOS)
            canvas = Image.new("RGB", (POSTER_W, POSTER_H), (30, 30, 30))
            canvas.paste(image, (0, (POSTER_H - image.height) // 2))
            return canvas
        scale = max(POSTER_W / image.width, POSTER_H / image.height)
        image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.LANCZOS)
        left, top = (image.width - POSTER_W) // 2, (image.height - POSTER_H) // 2
        return image.crop((left, top, left + POSTER_W, top + POSTER_H))

    def _poll_results(self):
        """Tk thread: turn finished images into PhotoImages and put them on their tiles."""
        try:
            while True:
                url, generation, image = self._results.get_nowait()
                if image is None:
                    self._callbacks.pop(url, None)
                    continue
                if image.size != (POSTER_W, POSTER_H):
                    image = self._fit(image)
                photo = ImageTk.PhotoImage(image)
                self._photos[url] = photo
                while len(self._photos) > MEMORY_CACHE:
                    self._photos.popitem(last=False)
                if generation == self._generation:
                    for label in self._labels.get(url, []):
                        if label.winfo_exists():
                            label.configure(image=photo)
                for callback in self._callbacks.pop(url, []):
                    try:
                        callback(photo)
                    except tk.TclError:
                        pass
        except queue.Empty:
            pass
        except tk.TclError:
            return                                   # widget destroyed
        self.after(50, self._poll_results)
