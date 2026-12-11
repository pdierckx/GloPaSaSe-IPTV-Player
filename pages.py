"""Everything inside one window: pages and cards instead of pop-up windows.

- A **page** covers the window's content area (below the top bar) with a header (← Back and a
  title) and a centred column; Settings, the scheduler, the programme guide and the share
  screen are pages. Pages stack: a page opened from a page (Provider login from Settings) goes
  on top and Back returns to the one below.
- A **card** is a small panel in the middle of the window for a question ("Continue watching?"),
  a choice of track or a rename; a **toast** is a short message at the top that goes away by
  itself; a card can also be docked (the playback controls).

Both are frames of the main window placed over its content (`place(in_=…)`), so they also show
over the playing video: Tk stacks sibling windows, and the video label with VLC's own window
inside it is a sibling lower in that stack. They answer the calls the old Toplevel dialogs made
(`title`, `geometry`, `transient`, `grab_set`, `protocol("WM_DELETE_WINDOW", …)`, `withdraw`,
`destroy`, …), most of them as no-ops, so the dialog code needs few changes.

Keys: the window's Escape and Return go to the topmost page or card (Escape closes it unless it
asked for something else), since a frame, unlike a Toplevel, doesn't see its children's keys.
"""
import re

import customtkinter as ctk

from i18n import T
from theme import C


class _WindowLike:
    """The Toplevel calls the old dialogs make; `_host` and `_layer` are set by the subclass."""
    _on_close = None
    _keys = None

    def title(self, text=None):
        if text is not None and getattr(self, "_title_label", None) is not None:
            self._title_label.configure(text=text)

    def geometry(self, spec=None):
        match = re.match(r"(\d+)x\d+", spec or "")
        if match:
            self._set_width(int(match.group(1)))

    def _set_width(self, width):
        pass

    def resizable(self, *args):
        pass

    def transient(self, *args):
        pass

    def grab_set(self):
        pass

    def grab_release(self):
        pass

    def attributes(self, *args, **kwargs):
        pass

    def minsize(self, *args):
        pass

    def protocol(self, name, func=None):
        if name == "WM_DELETE_WINDOW":
            self._on_close = func

    def focus_force(self):
        self.focus_set()

    def bind(self, sequence=None, func=None, add=None):
        """Escape/Return of the whole window while this is on top; other events as usual."""
        if sequence in ("<Escape>", "<Return>") and func is not None:
            if self._keys is None:
                self._keys = {}
            self._keys[sequence] = func
            return None
        return super().bind(sequence, func, add=True)   # CTk: keep its own bindings

    def request_close(self):
        """Back, ✕ or Escape: what the dialog asked for with protocol(), else close."""
        if self._on_close:
            self._on_close()
        else:
            self.destroy()


class PageHost:
    """The window's stack of pages and cards. Created once per window: window.pages."""

    def __init__(self, window, area, on_change=None):
        self.window = window
        self.area = area                     # the content area pages cover
        self.on_change = on_change           # called when the first page opens or the last closes
        self.pages = []
        self.cards = []
        window.bind("<Escape>", lambda e: self._key("<Escape>", e), add="+")
        window.bind("<Return>", lambda e: self._key("<Return>", e), add="+")

    # ---------- pages ----------
    def open(self, title="", width=720, scroll=False):
        """A new page on top; returns its body to build the content in."""
        page = _Page(self, title, width, scroll)
        self.pages.append(page)
        self._restack()
        if len(self.pages) == 1 and self.on_change:
            self.on_change()
        return page.body

    def close_all(self):
        """Remove every page and question card (Home, another section, fullscreen): no handlers,
        a page's own close action may itself be what called this."""
        for page in reversed(list(self.pages)):
            page.body.destroy()
        for card in list(self.cards):
            if card.modal:
                card.destroy()

    @property
    def active(self):
        return bool(self.pages)

    def _forget_page(self, page):
        if page in self.pages:
            self.pages.remove(page)
            if not self.pages and self.on_change:
                self.on_change()
            self._restack()

    # ---------- cards ----------
    def _add_card(self, card):
        self.cards.append(card)
        self._restack()

    def _forget_card(self, card):
        if card in self.cards:
            self.cards.remove(card)

    def _restack(self):
        """Pages in order, then (in on_change) the mini video, then the cards on top."""
        for page in self.pages:
            page.lift()
        if self.on_change:
            self.on_change(restack_only=True)
        for card in self.cards:
            card.lift()

    # ---------- keys ----------
    def _key(self, sequence, event):
        layers = [c for c in self.cards if c.modal] + [p.body for p in reversed(self.pages)]
        for layer in layers:
            if not layer.winfo_exists():
                continue
            handler = (layer._keys or {}).get(sequence)
            if handler:
                handler(event)
                return "break"
            if sequence == "<Escape>":
                layer.request_close()
                return "break"
            return None                      # Return without a handler: the focused widget's own binding
        return None


class _Page(ctk.CTkFrame):
    def __init__(self, host, title, width, scroll):
        super().__init__(host.window, corner_radius=0, fg_color=C.window)
        self.host = host
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(10, 4))
        ctk.CTkButton(header, text="← " + T("Back"), width=100, height=34, fg_color=C.button,
                      hover_color=C.button_hover, text_color=C.text,
                      command=lambda: self.body.request_close()).pack(side="left")
        title_label = ctk.CTkLabel(header, text=title, font=ctk.CTkFont(size=20, weight="bold"))
        title_label.pack(side="left", padx=16)
        self.column = ctk.CTkFrame(self, fg_color="transparent", width=width or 10)
        if width:
            self.column.pack(fill="y", expand=True, pady=(0, 10))
            self.column.pack_propagate(False)
        else:
            self.column.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        body_class = _ScrollBody if scroll else _Body
        self.body = body_class(self.column, self)
        self.body._title_label = title_label
        self.body.pack(fill="both", expand=True)
        self.place(in_=host.area, relx=0, rely=0, relwidth=1, relheight=1)

    def set_width(self, width):
        if width and self.column.winfo_manager() == "pack" and not self.column.pack_propagate():
            self.column.configure(width=width + 30)


class _BodyMixin(_WindowLike):
    def _set_width(self, width):
        self._page.set_width(width)

    def lift(self, *args):
        """A dialog lifting itself: keep the page order (mini video and cards stay on top)."""
        self._page.host._restack()

    def withdraw(self):
        self._page.place_forget()

    def deiconify(self):
        self._page.place(in_=self._page.host.area, relx=0, rely=0, relwidth=1, relheight=1)
        self._page.lift()

    def destroy(self):
        page = self._page
        if getattr(page, "_closing", False):
            return super().destroy()
        page._closing = True
        page.host._forget_page(page)
        page.destroy()                       # destroys this body too


class _Body(_BodyMixin, ctk.CTkFrame):
    def __init__(self, master, page):
        self._page = page
        ctk.CTkFrame.__init__(self, master, fg_color="transparent")


class _ScrollBody(_BodyMixin, ctk.CTkScrollableFrame):
    def __init__(self, master, page):
        self._page = page
        ctk.CTkScrollableFrame.__init__(self, master, fg_color="transparent")


class Card(_WindowLike, ctk.CTkFrame):
    """A panel in the window: modal (centred, keys go to it) or docked (dock="se": bottom right)."""

    def __init__(self, parent, title=None, dock=None):
        window = parent.winfo_toplevel()
        super().__init__(window, corner_radius=14, border_width=2, border_color=C.accent, fg_color=C.panel)
        self._window = window
        self.host = getattr(window, "pages", None)
        self.dock = dock
        self.modal = dock is None
        self._title_label = None
        if title:
            self._title_label = ctk.CTkLabel(self, text=title, font=ctk.CTkFont(size=17, weight="bold"))
            self._title_label.pack(padx=24, pady=(16, 4))
        self._show()
        if self.host:
            self.host._add_card(self)
        else:
            self.lift()

    def _show(self):
        if self.dock == "se":
            self.place(in_=self._window, relx=1, rely=1, anchor="se", x=-24, y=-120)
        elif self.dock == "n":
            self.place(in_=self._window, relx=0.5, y=70, anchor="n")
        else:
            self.place(in_=self._window, relx=0.5, rely=0.45, anchor="center")

    def withdraw(self):
        self.place_forget()

    def deiconify(self):
        self._show()
        self.lift()

    def destroy(self):
        if self.host:
            self.host._forget_card(self)
        super().destroy()


def toast(window, title, message, duration_ms=2500):
    """A short message at the top of the window that goes away by itself (a click closes it)."""
    for old in getattr(window, "_toasts", []):
        if old.winfo_exists():
            old.destroy()
    card = Card(window, dock="n")
    window._toasts = [card]
    if title:
        ctk.CTkLabel(card, text=T(title), font=ctk.CTkFont(size=14, weight="bold")).pack(padx=22, pady=(10, 0))
    ctk.CTkLabel(card, text=message, wraplength=520, justify="center").pack(padx=22, pady=(2, 12))
    for widget in [card] + card.winfo_children():
        widget.bind("<Button-1>", lambda e: card.winfo_exists() and card.destroy())
    card.after(duration_ms, lambda: card.winfo_exists() and card.destroy())
    return card
