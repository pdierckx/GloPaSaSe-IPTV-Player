"""First start: a welcome page that asks for the provider login and the countries, then builds
the playlists, instead of an empty start screen (WelcomeMixin).

Shown by __init__ when no provider login is stored (`needs_welcome`), as the page
"welcome_only" (enter_mode); Later / Close return to the start screen, and it comes back at the
next start until a login is saved. Three steps on one page: 1 login (checked with the provider
before it is stored: playlist_updater.check_login), 2 countries (the provider's list, the
interface language's countries ticked: suggested_countries), 3 the playlist download, with
progress from the running PlaylistUpdater.
"""
import threading
import tkinter as tk

import customtkinter as ctk

import error_log
import i18n
import playlist_updater
import provider_login
from i18n import T
from playlist_updater import PlaylistUpdater
from theme import C

STEPS = 3


def needs_welcome():
    """True on a first start: no provider login stored (nor an old Provider.conf)."""
    try:
        return not provider_login.load()
    except Exception:
        return False


class WelcomeMixin:
    def open_welcome(self):
        page = self.pages.open(scroll=True)
        page.help_topic = "start"
        page.title("👋 " + T("Welcome to GloPaSaSe"))
        page.geometry("760x720")
        page.protocol("WM_DELETE_WINDOW", self.go_home)      # Back / Escape: the start screen
        self._welcome_page = page
        top = ctk.CTkFrame(page, fg_color="transparent")
        top.pack(fill="x", padx=24, pady=(16, 0))
        names = list(i18n.LANGUAGES.values())
        codes = {name: code for code, name in i18n.LANGUAGES.items()}
        language = ctk.CTkSegmentedButton(top, values=names, command=lambda name: self._welcome_language(codes[name]))
        language.set(i18n.LANGUAGES[i18n.get_language()])
        language.pack(side="right")
        ctk.CTkLabel(top, text=T("Language:"), text_color=C.text_muted).pack(side="right", padx=8)
        self._welcome_step_label = ctk.CTkLabel(top, text="", text_color=C.accent,
                                                font=ctk.CTkFont(size=13, weight="bold"))
        self._welcome_step_label.pack(side="left")
        self._welcome_body = ctk.CTkFrame(page, fg_color="transparent")
        self._welcome_body.pack(fill="both", expand=True, padx=24, pady=8)
        updater = playlist_updater.RUNNING
        if updater is not None and updater.busy and getattr(self, "_welcome_building", False):
            self._welcome_build_step()          # reopened while the playlists are still being built
        else:
            self._welcome_login_step()

    def _welcome_language(self, code):
        """Another interface language: reopen the window in it, on this page."""
        if code == i18n.get_language():
            return
        i18n.save_language(code)
        self.reopen_with = ("Live", "All", "welcome_only")
        self.close_window()

    def _welcome_clear(self, step, name):
        for child in self._welcome_body.winfo_children():
            child.destroy()
        self._welcome_step_label.configure(text=T("Step {step} of {steps}: {name}", step=step,
                                                  steps=STEPS, name=name))
        return self._welcome_body

    @staticmethod
    def _welcome_text(parent, text, muted=False, size=14):
        label = ctk.CTkLabel(parent, text=text, wraplength=690, justify="left", anchor="w",
                             text_color=C.text_muted if muted else C.text, font=ctk.CTkFont(size=size))
        label.pack(anchor="w", fill="x", pady=(0, 8))
        return label

    def _welcome_buttons(self, parent, buttons):
        """[(text, command, primary)] right-aligned at the bottom; returns the buttons."""
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=(14, 4))
        made = []
        for text, command, primary in reversed(buttons):
            style = {} if primary else dict(fg_color=C.button, hover_color=C.button_hover, text_color=C.text)
            button = ctk.CTkButton(row, text=text, command=command, height=36,
                                   width=max(140, 9 * len(text)), **style)
            button.pack(side="right", padx=(8, 0))
            made.append(button)
        return list(reversed(made))

    # ---------- step 1: the provider login ----------
    def _welcome_login_step(self):
        body = self._welcome_clear(1, T("your provider"))
        self._welcome_text(body, T("GloPaSaSe plays the live channels, movies and series of your IPTV "
                                   "subscription. To start, enter the login your provider gave you: a server "
                                   "address with a username and password, or an M3U link."), size=15)
        self._welcome_text(body, T("Stored encrypted in Windows Credential Manager, for your Windows account only."),
                           muted=True, size=12)
        form = ctk.CTkFrame(body, fg_color="transparent")
        form.pack(fill="x", pady=6)
        form.grid_columnconfigure(1, weight=1)
        old = provider_login.load() or {}
        entries = {}
        rows = (("host", T("Server"), "http://example.com:8080"), ("username", T("Username"), ""),
                ("password", T("Password"), ""))
        for row, (key, label, hint) in enumerate(rows):
            ctk.CTkLabel(form, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=5)
            entry = ctk.CTkEntry(form, placeholder_text=hint, show="•" if key == "password" else "", height=34)
            entry.grid(row=row, column=1, sticky="ew", pady=5)
            entry.insert(0, old.get(key, ""))
            entries[key] = entry
        shown = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(form, text=T("Show password"), variable=shown,
                        command=lambda: entries["password"].configure(show="" if shown.get() else "•")).grid(
            row=3, column=1, sticky="w", pady=(2, 8))
        ctk.CTkLabel(form, text=T("Or M3U link"), text_color=C.text_muted).grid(row=4, column=0, sticky="w",
                                                                                padx=(0, 12), pady=5)
        link = ctk.CTkEntry(form, placeholder_text="http://…/get.php?username=…&password=…", height=34)
        link.grid(row=4, column=1, sticky="ew", pady=5)
        status = self._welcome_text(body, "", size=13)

        def check():
            values = {key: entry.get().strip() for key, entry in entries.items()}
            m3u_link = link.get().strip()
            if m3u_link and not all(values.values()):
                found = playlist_updater.login_from_link(m3u_link)
                values = {key: values[key] or part for key, part in zip(("host", "username", "password"), found)}
            if not all(values.values()):
                status.configure(text=T("Fill in the server, username and password."), text_color=C.error)
                return
            if "://" not in values["host"]:
                values["host"] = "http://" + values["host"]
            values["host"] = values["host"].rstrip("/")
            status.configure(text=T("Checking the login with your provider…"), text_color=C.text_muted)
            next_button.configure(state="disabled")

            def ask():
                try:
                    info = playlist_updater.check_login(values["host"], values["username"], values["password"])
                    error = None
                except Exception as e:           # refused, wrong address, no network
                    info, error = None, e
                self.safe_after(0, lambda: checked(info, error))

            def checked(info, error):
                if not status.winfo_exists():
                    return
                next_button.configure(state="normal")
                if error is not None:
                    refused = isinstance(error, ValueError)
                    status.configure(text=T("The provider refused this username or password.") if refused else
                                     T("Could not reach the server ({error}). Check the address.",
                                       error=type(error).__name__), text_color=C.error)
                    return
                try:
                    provider_login.store(dict(old, **values, m3u_link=m3u_link))
                except (OSError, ValueError) as e:
                    error_log.error("Could not save the provider login", e)
                    status.configure(text=T("Could not save the login ({error})", error=type(e).__name__),
                                     text_color=C.error)
                    return
                provider_login.remove_conf()
                playlist_updater._account_cache.update(time=0, info=None)
                self._welcome_account = playlist_updater.subscription_text(info)
                self._welcome_country_step()
            threading.Thread(target=ask, daemon=True).start()

        _, next_button = self._welcome_buttons(body, [(T("Later"), self.go_home, False),
                                                      (T("Check and continue"), check, True)])
        self._welcome_page.bind("<Return>", lambda e: check())
        self.after(200, lambda: entries["host"].focus_set())

    # ---------- step 2: countries ----------
    def _welcome_country_step(self):
        self._welcome_page.bind("<Return>", lambda e: None)
        body = self._welcome_clear(2, T("countries"))
        text, colour = getattr(self, "_welcome_account", ("", C.ok))
        if text:
            ctk.CTkLabel(body, text="✓ " + text, text_color=colour, anchor="w").pack(anchor="w", pady=(0, 8))
        self._welcome_text(body, T("Which countries' channels, movies and series do you want? Fewer countries "
                                   "give shorter lists and faster updates. You can change this later in "
                                   "Settings."), size=15)
        boxes = ctk.CTkScrollableFrame(body, height=300, fg_color=C.panel_alt)
        boxes.pack(fill="x", pady=4)
        loading = ctk.CTkLabel(boxes, text=T("Loading the provider's countries…"), text_color=C.text_muted)
        loading.grid(row=0, column=0, sticky="w", padx=6, pady=6)
        status = self._welcome_text(body, "", size=13)
        variables = {}

        def fetch():
            try:
                counts, error = playlist_updater.fetch_country_list(), None
            except Exception as e:
                counts, error = {}, e
            self.safe_after(0, lambda: fill(counts, error))

        def fill(counts, error):
            if not boxes.winfo_exists():
                return
            loading.destroy()
            if error is not None:
                status.configure(text=T("Could not load the country list ({error}); only the usual countries "
                                        "are shown.", error=type(error).__name__), text_color=C.warn)
            codes = set(counts) or set(playlist_updater.COUNTRIES)
            ticked = playlist_updater.suggested_countries(i18n.get_language(), codes)
            ordered = sorted(codes, key=lambda c: (c not in ticked, -counts.get(c, 0), c))
            for i, code in enumerate(ordered):
                var = tk.BooleanVar(value=code in ticked)
                variables[code] = var
                text = playlist_updater.country_label(code)
                if counts.get(code):
                    text += f"  ({counts[code]})"
                ctk.CTkCheckBox(boxes, text=text, variable=var, width=160, checkbox_width=18,
                                checkbox_height=18).grid(row=i // 4, column=i % 4, sticky="w", padx=6, pady=3)
            build_button.configure(state="normal")

        def build():
            chosen = {code for code, var in variables.items() if var.get()}
            if not chosen:
                status.configure(text=T("Choose at least one country."), text_color=C.error)
                return
            playlist_updater.save_selected_countries(chosen)
            self._welcome_start_build()

        _, build_button = self._welcome_buttons(body, [(T("Back"), self._welcome_login_step, False),
                                                       (T("Build my playlists"), build, True)])
        build_button.configure(state="disabled")
        threading.Thread(target=fetch, daemon=True).start()

    # ---------- step 3: building the playlists ----------
    def _welcome_start_build(self):
        updater = playlist_updater.RUNNING or PlaylistUpdater()
        self._welcome_building = True
        self._welcome_result = None

        def run():
            updater.wait_until_idle()            # an hourly check may be running
            counts = updater.update_now(reason="first start")
            self._welcome_result = (counts, updater.last_error)
            self._welcome_building = False
            if counts:
                self.safe_after(0, self.start_ui.refresh_continue)
        self._welcome_updater = updater
        threading.Thread(target=run, daemon=True).start()
        self._welcome_build_step()

    def _welcome_build_step(self):
        body = self._welcome_clear(3, T("your playlists"))
        self._welcome_text(body, T("Your provider's playlist is downloaded and sorted now. That takes about "
                                   "5 minutes. You can close this page meanwhile: the download continues and the lists fill in "
                                   "when it is done."),
                           size=15)
        bar = ctk.CTkProgressBar(body, mode="indeterminate", height=10)
        bar.pack(fill="x", pady=(8, 6))
        bar.start()
        status = self._welcome_text(body, T("Connecting to your provider…"), size=13)
        buttons = self._welcome_buttons(body, [(T("Close"), self.go_home, False)])

        def poll():
            if not status.winfo_exists():
                return
            result = getattr(self, "_welcome_result", None)
            if result is None:
                updater = getattr(self, "_welcome_updater", None) or playlist_updater.RUNNING
                progress = updater.progress if updater else None
                if updater and updater.phase == "series":
                    status.configure(text=T("Playlists ready. Getting the series details…"))
                elif progress and progress[0]:
                    status.configure(text=T("{read} entries read, {kept} for your countries…",
                                            read=f"{progress[0]:,}", kept=f"{progress[1]:,}"))
                self.after(1000, poll)
                return
            bar.stop()
            counts, error = result
            if counts:
                bar.configure(mode="determinate")
                bar.set(1)
                status.configure(text="✓ " + T("Ready: {live} live channels and stations, {movies} movies, "
                                               "{series} series episodes.", live=f"{counts['Live']:,}",
                                               movies=f"{counts['Movies']:,}", series=f"{counts['Series']:,}"),
                                 text_color=C.ok)
                buttons[0].configure(text=T("Start watching"), fg_color=C.accent, text_color=C.accent_text,
                                     hover_color=C.accent_hover)
            else:
                status.configure(text=T("The download failed: {error}", error=error_log.redact(str(error))),
                                 text_color=C.error)
                for child in buttons[0].master.winfo_children():
                    child.destroy()
                self._welcome_buttons(body, [(T("Back"), self._welcome_country_step, False),
                                             (T("Try again"), self._welcome_start_build, True)])
        poll()
