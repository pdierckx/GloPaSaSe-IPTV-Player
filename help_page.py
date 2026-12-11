"""The Help page (a pages.py page): sections on the left with a search box, the text of the
chosen section on the right (help_content.py)."""
import tkinter as tk

import customtkinter as ctk

import help_content
from i18n import T
from theme import C


class HelpPage:
    def __init__(self, body, language, topic=None):
        self.body = body
        self.sections = help_content.sections(language)
        self.current = 0
        self.query = ""

        side = ctk.CTkFrame(body, fg_color="transparent", width=270)
        side.pack(side="left", fill="y", padx=(0, 14), pady=(4, 10))
        side.pack_propagate(False)
        self.search = ctk.CTkEntry(side, placeholder_text=T("Search the help…"))
        self.search.pack(fill="x", pady=(0, 8))
        self.search.bind("<KeyRelease>", lambda e: self._search_changed())
        self.search.bind("<Return>", lambda e: self._next_match())
        box = tk.Frame(side, bg=C.panel, highlightthickness=1, highlightbackground=C.border)
        box.pack(fill="both", expand=True)
        self.index = tk.Listbox(box, bg=C.panel, fg=C.text, selectbackground=C.accent,
                                selectforeground=C.accent_text, font=("Segoe UI", 12), relief="flat", bd=0,
                                activestyle="none", highlightthickness=0, exportselection=False)
        self.index.pack(fill="both", expand=True, padx=6, pady=6)
        self.index.bind("<<ListboxSelect>>", lambda e: self._index_clicked())
        self.shown = []                          # section numbers listed in the index

        frame = tk.Frame(body, bg=C.panel, highlightthickness=1, highlightbackground=C.border)
        frame.pack(side="left", fill="both", expand=True, pady=(4, 10))
        self.text = tk.Text(frame, bg=C.panel, fg=C.text, font=("Segoe UI", 12), wrap="word", relief="flat",
                            bd=0, padx=22, pady=16, cursor="arrow", highlightthickness=0, spacing1=2, spacing3=4,
                            tabs=("340",), selectbackground=C.accent, selectforeground=C.accent_text)
        scrollbar = ctk.CTkScrollbar(frame, command=self.text.yview, fg_color=C.panel)
        self.text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y", pady=4)
        self.text.pack(side="left", fill="both", expand=True)
        self.text.tag_configure("title", font=("Segoe UI", 20, "bold"), foreground=C.highlight, spacing3=10)
        self.text.tag_configure("heading", font=("Segoe UI", 14, "bold"), foreground=C.highlight,
                                spacing1=14, spacing3=4)
        self.text.tag_configure("bullet", lmargin1=8, lmargin2=26)
        self.text.tag_configure("row", lmargin1=8, lmargin2=348)
        self.text.tag_configure("key", font=("Segoe UI", 12, "bold"))
        self.text.tag_configure("para", spacing3=8)
        self.text.tag_configure("match", background=C.warn, foreground="#000000")
        # read-only, but text can still be selected and copied
        self.text.bind("<Key>", lambda e: None if (e.state & 4 and e.keysym.lower() in ("c", "a")) else "break")

        self._fill_index()
        start = next((i for i, (t, _, _) in enumerate(self.sections) if t == topic), 0)
        self.show(start)
        body.after(100, self.search.focus_set)

    # ---------- index ----------
    def _fill_index(self):
        words = self.query.lower().split()
        self.shown = [i for i, (_, title, text) in enumerate(self.sections)
                      if all(w in (title + " " + text).lower() for w in words)]
        self.index.delete(0, tk.END)
        for i in self.shown:
            self.index.insert(tk.END, "  " + self.sections[i][1])
        self._select_in_index()

    def _select_in_index(self):
        self.index.selection_clear(0, tk.END)
        if self.current in self.shown:
            row = self.shown.index(self.current)
            self.index.selection_set(row)
            self.index.see(row)

    def _index_clicked(self):
        selection = self.index.curselection()
        if selection:
            self.show(self.shown[selection[0]])

    # ---------- text ----------
    def show(self, number):
        self.current = number
        _, title, text = self.sections[number]
        t = self.text
        t.configure(state="normal")
        t.delete("1.0", tk.END)
        t.insert(tk.END, title + "\n", "title")
        for kind, content in help_content.parse(text):
            if kind == "heading":
                t.insert(tk.END, content + "\n", "heading")
            elif kind == "bullet":
                t.insert(tk.END, "•  " + content + "\n", "bullet")
            elif kind == "row":
                key, what = content
                t.insert(tk.END, key, ("row", "key"))
                t.insert(tk.END, "\t" + what + "\n", "row")
            else:
                t.insert(tk.END, content + "\n", "para")
        t.yview_moveto(0)
        self._highlight()
        self._select_in_index()

    def _highlight(self):
        self.text.tag_remove("match", "1.0", tk.END)
        first = None
        for word in self.query.split():
            start = "1.0"
            while True:
                start = self.text.search(word, start, stopindex=tk.END, nocase=True)
                if not start:
                    break
                end = f"{start}+{len(word)}c"
                self.text.tag_add("match", start, end)
                if first is None or self.text.compare(start, "<", first):
                    first = start
                start = end
        if first:
            self.text.see(first)
        self._match_at = first

    # ---------- search ----------
    def _search_changed(self):
        query = self.search.get().strip()
        if query == self.query:
            return
        self.query = query
        self._fill_index()
        if self.shown and self.current not in self.shown:
            self.show(self.shown[0])
        else:
            self._highlight()

    def _next_match(self):
        """Enter in the search box: the next section with a match."""
        if not self.shown:
            return
        later = [i for i in self.shown if i > self.current]
        self.show(later[0] if later else self.shown[0])
