"""The Settings window: playlist/EPG, provider login, countries, bottom bar style, language, theme
and background mode, plus the More menu.

Mixin of IPTVPlayer: methods use the player's attributes through self."""
import os
import subprocess
import sys
import threading
import webbrowser
from datetime import datetime
import tkinter as tk
import customtkinter as ctk
import playlist_updater
import theme
import background
import i18n
import error_log
import provider_login
from epg import EPG_URL
from playlist_updater import fetch_account_info, PlaylistUpdater, subscription_text
from theme import C
from i18n import T
from player_util import BAR_STYLES, save_app_setting, load_app_settings
from help_page import HelpPage
import update_check
import backup


class SettingsMixin:
    """Part of IPTVPlayer (IPTV_Player.py), which mixes this class in."""

    # ---------- help (help_page.py) ----------
    def show_help(self, topic=None):
        """The manual as a page, at `topic` or at the section for what is on screen (F1)."""
        if self.on_start:
            self._start_choice("Help")
            return
        for page in self.pages.pages:
            if getattr(page.body, "help_topic", None) == "help":
                return                       # already open
        topic = topic or self._help_topic()
        win = self.pages.open(width=1180)
        win.title("❓ " + T("Help"))
        win.help_topic = "help"
        if self.help_only:                   # opened from the start screen: Back returns there
            win.protocol("WM_DELETE_WINDOW", self.go_home)
        HelpPage(win, i18n.current_language(), topic)

    def _help_topic(self):
        if self.pages.pages:
            return getattr(self.pages.pages[-1].body, "help_topic", None) or "start"
        if self._video_area_widget is self.recordings_view:
            return "recordings"
        if self.current_content_type in ("Movies", "Series"):
            return "movies"
        return "live"

    def show_more_menu(self):
        """Open the ⋯ More menu just above its button (the bar sits at the bottom of the window)."""
        self.more_menu.update_idletasks()
        x = self.more_btn.winfo_rootx()
        y = self.more_btn.winfo_rooty() - self.more_menu.winfo_reqheight() - 4
        try:
            self.more_menu.tk_popup(x, y)
        finally:
            self.more_menu.grab_release()

    # ---------- bottom bar button style ----------
    def apply_bar_style(self, style):
        """'both' (icon + text), 'icons' (icon only, text as tooltip) or 'text'."""
        if style not in BAR_STYLES.values():
            style = "both"
        self.bar_style = style
        for button in self._bar_buttons:
            self._render_bar_button(button)

    def set_bar_text(self, button, text):
        self._bar_buttons[button][1] = text
        self._render_bar_button(button)

    def _render_bar_button(self, button):
        icon, text, width = self._bar_buttons[button]
        text = T(text)
        if self.bar_style == "icons":
            button.configure(text=icon, width=44, font=ctk.CTkFont(size=17))
            self._bar_tooltips[button].text = text
        else:
            label = text if self.bar_style == "text" else f"{icon} {text}"
            # translated labels can be longer than the English ones the widths were made for
            extra = max(0, len(text) - len(self._bar_buttons[button][1])) * 8
            button.configure(text=label, width=width - (15 if self.bar_style == "text" else 0) + extra,
                             font=ctk.CTkFont(size=13))
            self._bar_tooltips[button].text = ""

    def build_bottom_bar_settings(self, parent):
        section = ctk.CTkFrame(parent)
        section.pack(fill="x", padx=30, pady=(0, 8))
        ctk.CTkLabel(section, text=T("Bottom bar buttons"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(side="left", padx=12, pady=10)
        names = {T(name): value for name, value in BAR_STYLES.items()}    # shown name -> style
        current = next(name for name, value in names.items() if value == self.bar_style)
        choice = ctk.StringVar(value=current)

        def changed(name):
            self.apply_bar_style(names[name])
            save_app_setting("bottom_bar_style", names[name])

        ctk.CTkSegmentedButton(section, values=list(names), variable=choice,
                               command=changed).pack(side="left", padx=12, pady=10)

    # ---------- interface language ----------
    def build_language_settings(self, parent):
        section = ctk.CTkFrame(parent)
        section.pack(fill="x", padx=30, pady=(0, 8))
        ctk.CTkLabel(section, text=T("Language"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(side="left", padx=12, pady=10)
        codes = {name: code for code, name in i18n.LANGUAGES.items()}
        choice = ctk.StringVar(value=i18n.LANGUAGES[i18n.get_language()])
        ctk.CTkSegmentedButton(section, values=list(codes), variable=choice,
                               command=lambda name: self.change_language(codes[name])).pack(
            side="left", padx=12, pady=10)

    # ---------- preferred audio and subtitle language (track_prefs.py) ----------
    def build_track_settings(self, parent):
        import track_prefs
        prefs = track_prefs.preferences(load_app_settings())
        section = ctk.CTkFrame(parent)
        section.pack(fill="x", padx=30, pady=(0, 8))
        ctk.CTkLabel(section, text=T("Audio and subtitles"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=12, pady=(8, 2))
        grid = ctk.CTkFrame(section, fg_color="transparent")
        grid.pack(anchor="w", padx=12, pady=2)
        languages = [(T(name), code) for name, code in track_prefs.LANGUAGES]

        def selector(row, label, key, none_text):
            names = [none_text] + [name for name, _ in languages]
            codes = {none_text: ""} | {name: code for name, code in languages}
            current = next((name for name, code in codes.items() if code == prefs[key]), none_text)
            ctk.CTkLabel(grid, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=3)
            ctk.CTkOptionMenu(grid, values=names, variable=ctk.StringVar(value=current), width=230,
                              command=lambda name: save_app_setting(key, codes[name])
                              ).grid(row=row, column=1, sticky="w", pady=3)

        selector(0, T("Preferred audio language:"), "audio_language", T("As the stream sends it"))
        selector(1, T("Subtitles:"), "subtitle_language", T("Off"))
        only_var = ctk.BooleanVar(value=bool(prefs["subtitles_only_other"]))
        ctk.CTkSwitch(section, text=T("Show subtitles only when the audio is in another language"),
                      variable=only_var, command=lambda: save_app_setting("subtitles_only_other", only_var.get())
                      ).pack(anchor="w", padx=12, pady=3)
        ctk.CTkLabel(section, text=T("Used when a movie, episode or channel has tracks in that language "
                                     "(most movies and series do); otherwise the stream's own choice plays. "
                                     "Applies from the next video you start. 🔊 Audio track and 📝 Subtitles in "
                                     "⋯ More still switch tracks by hand."),
                     text_color=C.text_muted, wraplength=420, justify="left", anchor="w",
                     font=ctk.CTkFont(size=12)).pack(anchor="w", fill="x", padx=12, pady=(2, 8))

    # ---------- backup and restore (backup.py) ----------
    def build_backup_settings(self, parent):
        section = ctk.CTkFrame(parent)
        section.pack(fill="x", padx=30, pady=(0, 8))
        ctk.CTkLabel(section, text=T("Backup and restore"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=12, pady=(8, 2))
        ctk.CTkLabel(section, text=T("Favourites, My list, watch history, scheduled and series recordings, "
                                     "countries and settings in one file, for a new PC or a reinstall. "
                                     "The provider login is not included: enter it again on the new PC."),
                     text_color=C.text_muted, wraplength=420, justify="left", anchor="w",
                     font=ctk.CTkFont(size=12)).pack(anchor="w", fill="x", padx=12)
        row = ctk.CTkFrame(section, fg_color="transparent")
        row.pack(anchor="w", padx=12, pady=(6, 10))
        ctk.CTkButton(row, text="💾 " + T("Save backup…"), width=170, command=self.save_backup).pack(side="left")
        ctk.CTkButton(row, text="↩ " + T("Restore backup…"), width=170, command=self.ask_restore_backup,
                      fg_color=C.button, hover_color=C.button_hover, text_color=C.text).pack(side="left", padx=8)

    def save_backup(self):
        from tkinter import filedialog
        path = filedialog.asksaveasfilename(
            parent=self, title=T("Save backup"), initialdir=os.path.join(os.path.expanduser("~"), "Documents"),
            initialfile=backup.default_name(), defaultextension=".json",
            filetypes=[(T("GloPaSaSe backup"), "*.json")])
        if not path:
            return
        if getattr(self, "video_active", False):
            self.save_progress()             # the position of what plays now too
        try:
            made = backup.create_backup(path)
        except OSError as e:
            error_log.error("Backup could not be saved", e)
            self.show_auto_message(T("Backup"), T("The backup could not be saved ({error}).",
                                                  error=type(e).__name__), duration_ms=5000)
            return
        count = sum(n for _, n in backup.summary(made))
        self.show_auto_message(T("Backup"), T("Saved {count} items in {file}.", count=count,
                                              file=os.path.basename(path)), duration_ms=4000)

    def ask_restore_backup(self):
        from tkinter import filedialog
        from choice_dialog import ChoiceDialog
        path = filedialog.askopenfilename(
            parent=self, title=T("Restore backup"), initialdir=os.path.join(os.path.expanduser("~"), "Documents"),
            filetypes=[(T("GloPaSaSe backup"), "*.json"), (T("All files"), "*.*")])
        if not path:
            return
        try:
            saved = backup.read_backup(path)
        except ValueError as e:
            self.show_auto_message(T("Backup"), T("{file} can't be restored: {reason}.",
                                                  file=os.path.basename(path), reason=T(str(e))), duration_ms=5000)
            return
        try:
            when = i18n.format_date(datetime.fromisoformat(saved["created"]), "short") + " " + saved["created"][11:16]
        except (ValueError, TypeError, KeyError):
            when = "?"
        lines = "\n".join(f"{T(label)}: {count}" for label, count in backup.summary(saved))
        source = f" ({saved['computer']})" if saved.get("computer") else ""
        message = (T("Backup of {when}{source}:", when=when, source=source) + "\n" + lines + "\n\n"
                   + T("This replaces the same data on this PC. What is here now is saved first in the "
                       "folder Backups. The program then reopens."))
        ChoiceDialog(self, T("Restore backup?"), message,
                     [(T("Restore"), lambda: self.restore_backup(saved)), (T("Cancel"), lambda: None)])

    def restore_backup(self, saved):
        if getattr(self, "video_active", False):
            self.stop_playback()             # saves its position before the history is replaced
        try:
            backup.restore(saved)
        except OSError as e:
            error_log.error("Backup could not be restored", e)
            self.show_auto_message(T("Backup"), T("The backup could not be restored ({error}).",
                                                  error=type(e).__name__), duration_ms=5000)
            return
        i18n.load_language()                 # the restored language and theme apply on reopening
        if playlist_updater.selected_countries() != playlist_updater.active_countries()[0]:
            def rebuild():                   # other countries: build the playlists for them now
                updater = playlist_updater.RUNNING or PlaylistUpdater()
                updater.wait_until_idle()
                updater.update_now(reason="restored countries")
            threading.Thread(target=rebuild, daemon=True).start()
        self.rebuild_with_settings()         # reload favourites, My list, history, settings

    # ---------- update check (update_check.py) ----------
    def start_update_check(self, force=False, on_done=None):
        """Show a newer version remembered from an earlier check, and ask GitHub again when a
        day has passed (or force). on_done(state, error) runs on the main thread."""
        state = update_check.load_state()
        self._show_update_notice(update_check.available(state))
        enabled = load_app_settings().get("update_check", True)
        if not force and (not enabled or not update_check.due(state)):
            return

        def work():
            try:
                result, error = update_check.check(), None
            except Exception as e:           # offline, GitHub unreachable, rate limited
                result, error = update_check.load_state(), e
                if force:
                    error_log.error("Update check failed", e)
            self.safe_after(0, lambda: self._update_checked(result, error, on_done))
        threading.Thread(target=work, daemon=True).start()

    def _update_checked(self, state, error, on_done):
        info = update_check.available(state)
        self._show_update_notice(info)
        if on_done:
            on_done(state, error)

    def _show_update_notice(self, info):
        self.update_info = info
        try:
            self.start_ui.show_update(info["version"] if info else None, lambda: self.show_update_dialog(info))
        except (AttributeError, tk.TclError):
            pass

    def show_update_dialog(self, info):
        from choice_dialog import ChoiceDialog
        notes = info.get("notes") or ""
        if len(notes) > 600:
            notes = notes[:600].rstrip() + "…"
        message = T("GloPaSaSe {version} is available (you have {current}).",
                    version=info["version"], current=update_check.APP_VERSION) + ("\n\n" + notes if notes else "")
        frozen = getattr(sys, "frozen", False)

        def skip():
            state = update_check.load_state()
            state["skipped"] = info["version"]
            update_check.save_state(state)
            self._show_update_notice(None)

        if frozen and info.get("setup"):
            first = (T("Install now"), lambda: self.install_update(info))
        else:                                # run from the source: the setup wouldn't update it
            first = (T("Open the release page"), lambda: webbrowser.open(info["page"]))
        ChoiceDialog(self, T("New version"), message,
                     [first, (T("Later"), lambda: None), (T("Skip this version"), skip)])

    def install_update(self, info):
        """Download the setup, then run it; it closes this program itself (GloPaSaSe.exe --exit)."""
        if getattr(self, "_update_downloading", False):
            return
        self._update_downloading = True
        self.show_auto_message(T("Update"), T("Downloading GloPaSaSe {version}…", version=info["version"]),
                               duration_ms=4000)

        def work():
            try:
                path = update_check.download_setup(info)
            except Exception as e:
                error_log.error("Update download failed", e)
                self.safe_after(0, lambda err=e: failed(err))
                return
            self.safe_after(0, lambda: run(path))

        def failed(e):
            self._update_downloading = False
            self.show_auto_message(T("Update"), T("The download failed ({error}). Try again later.",
                                                  error=type(e).__name__), duration_ms=5000)

        def run(path):
            self._update_downloading = False
            try:
                subprocess.Popen([path], close_fds=True)
            except OSError as e:
                failed(e)

        threading.Thread(target=work, daemon=True).start()

    def build_update_settings(self, parent):
        section = ctk.CTkFrame(parent)
        section.pack(fill="x", padx=30, pady=(0, 8))
        ctk.CTkLabel(section, text=T("Updates"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=12, pady=(8, 2))
        auto_var = ctk.BooleanVar(value=bool(load_app_settings().get("update_check", True)))
        ctk.CTkSwitch(section, text=T("Check for a new version once a day"), variable=auto_var,
                      command=lambda: save_app_setting("update_check", auto_var.get())
                      ).pack(anchor="w", padx=12, pady=3)
        row = ctk.CTkFrame(section, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(3, 8))
        status = ctk.CTkLabel(row, text="", text_color=C.text_muted, anchor="w", justify="left",
                              wraplength=360, font=ctk.CTkFont(size=12))
        action = ctk.CTkButton(row, text="", width=150, height=30)

        def show(state, error=None):
            if not status.winfo_exists():
                return
            info = update_check.available(dict(state, skipped=None))
            action.pack_forget()
            if error is not None:
                text, colour = T("Could not reach GitHub ({error}).", error=type(error).__name__), C.error
            elif info:
                text, colour = T("Version {version} is available.", version=info["version"]), C.accent
                action.configure(text=T("Show"), command=lambda: self.show_update_dialog(info))
                action.pack(side="left", padx=(8, 0))
            elif state.get("checked"):
                text, colour = T("You have the latest version ({version}).",
                                 version=update_check.APP_VERSION), C.text_muted
            else:
                text, colour = T("Version {version}", version=update_check.APP_VERSION), C.text_muted
            status.configure(text=text, text_color=colour)

        def check_now():
            check.configure(state="disabled")
            status.configure(text=T("Checking…"), text_color=C.text_muted)

            def done(state, error):
                if check.winfo_exists():
                    check.configure(state="normal")
                show(state, error)
            self.start_update_check(force=True, on_done=done)

        check = ctk.CTkButton(row, text=T("Check now"), width=130, height=30, command=check_now,
                              fg_color=C.button, hover_color=C.button_hover, text_color=C.text)
        check.pack(side="left")
        status.pack(side="left", padx=(12, 0))
        show(update_check.load_state())

    def change_language(self, code):
        """Save the language and rebuild the player in it."""
        if code == i18n.get_language():
            return
        i18n.save_language(code)
        self.rebuild_with_settings()

    # ---------- background mode (background.py) ----------
    def build_background_settings(self, parent):
        section = ctk.CTkFrame(parent)
        section.pack(fill="x", padx=30, pady=(0, 8))
        ctk.CTkLabel(section, text=T("Background"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=12, pady=(8, 2))
        tray_var = ctk.BooleanVar(value=background.keep_in_tray())
        start_var = ctk.BooleanVar(value=background.autostart_enabled())
        status = ctk.CTkLabel(section, text="", text_color=C.text_muted, anchor="w", justify="left",
                              wraplength=600, font=ctk.CTkFont(size=12))

        def tray_changed():
            background.set_keep_in_tray(tray_var.get())
            start_var.set(background.autostart_enabled())     # switched off with the tray
            show_status()

        def start_changed():
            try:
                if start_var.get():
                    background.set_keep_in_tray(True)
                    tray_var.set(True)
                background.set_autostart(start_var.get())
            except OSError as e:
                start_var.set(background.autostart_enabled())
                status.configure(text=T("Could not change the Windows start-up entry ({error})",
                                        error=type(e).__name__), text_color=C.error)
                return
            show_status()

        def show_status():
            if start_var.get():
                text = T("Starts in the tray when you sign in to Windows. Recordings are saved in {folder}.",
                         folder=os.path.join(os.getcwd(), "Recordings"))
            elif tray_var.get():
                text = T("Closing the windows leaves the app in the tray (bottom right). "
                         "Right-click its icon to exit.")
            else:
                text = T("Scheduled recordings only happen while the app is open.")
            status.configure(text=text, text_color=C.text_muted)

        ctk.CTkSwitch(section, text=T("Keep running in the tray after closing, so scheduled recordings still happen"),
                      variable=tray_var, command=tray_changed).pack(anchor="w", padx=12, pady=3)
        ctk.CTkSwitch(section, text=T("Start with Windows (in the tray)"),
                      variable=start_var, command=start_changed).pack(anchor="w", padx=12, pady=3)
        status.pack(anchor="w", fill="x", padx=12, pady=(2, 8))
        show_status()

    # ---------- colour theme ----------
    def build_theme_settings(self, parent):
        section = ctk.CTkFrame(parent)
        section.pack(fill="x", padx=30, pady=(0, 8))
        ctk.CTkLabel(section, text=T("Theme"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(side="left", padx=12, pady=10)
        names = {T(name): name for name in theme.THEMES}       # shown name -> theme key
        choice = ctk.StringVar(value=T(C.name))
        ctk.CTkSegmentedButton(section, values=list(names), variable=choice,
                               command=lambda name: self.change_theme(names[name])).pack(
            side="left", padx=12, pady=10)

    def change_theme(self, name):
        """Save the theme and rebuild the player in it (widgets take their colours when created)."""
        if name == C.name:
            return
        theme.save_theme(name)
        self.rebuild_with_settings()

    def rebuild_with_settings(self):
        """main() opens a new player window in the same mode and category, with Settings
        open again (after a language or theme change)."""
        self.reopen_with = (self.current_content_type, self.current_category,
                            "settings_only" if self.settings_only else "settings")
        self.close_window()

    # ====================== SETTINGS ======================
    def open_settings(self):
        settings_win = self.pages.open(scroll=True)
        settings_win.help_topic = "settings"
        settings_win.title("⚙️ " + T("Settings"))
        settings_win.geometry("700x900")
        if self.settings_only:
            # Opened from the start screen: the player window stays hidden and closing
            # Settings returns to the start screen.
            close_settings = self.go_home
            settings_win.protocol("WM_DELETE_WINDOW", close_settings)
            settings_win.after(100, lambda: (settings_win.lift(), settings_win.focus_force()))
        else:
            close_settings = settings_win.destroy
            settings_win.transient(self)
        settings_win.grab_set()

        ctk.CTkLabel(settings_win, text=T("Playlist & EPG Configuration"), font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(20, 4))
        account_row = ctk.CTkFrame(settings_win, fg_color="transparent")
        account_row.pack(pady=(0, 6))
        account_label = ctk.CTkLabel(account_row, text=T("Subscription: checking…"), text_color=C.text_muted)
        account_label.pack(side="left", padx=(0, 12))
        ctk.CTkButton(account_row, text="🔑 " + T("Provider login…"), width=150, fg_color=C.button,
                      text_color=C.text, hover_color=C.button_hover,
                      command=lambda: self.open_provider_login(
                          settings_win, on_saved=lambda: threading.Thread(target=fetch_account, daemon=True).start())
                      ).pack(side="left")

        def fetch_account():
            try:
                text, colour = subscription_text(fetch_account_info())
            except Exception as e:
                text, colour = T("Subscription: unknown ({error})", error=type(e).__name__), C.text_muted
            self.safe_after(0, lambda: account_label.winfo_exists() and
                            account_label.configure(text=text, text_color=colour))
        threading.Thread(target=fetch_account, daemon=True).start()

        ctk.CTkLabel(settings_win, text=T("Playlist URL or Local M3U File:")).pack(anchor="w", padx=30, pady=(10,0))
        self.url_entry = ctk.CTkEntry(settings_win, placeholder_text="http://... or C:\\path\\playlist.m3u", width=500)
        self.url_entry.pack(pady=5, padx=30, fill="x")

        ctk.CTkLabel(settings_win, text=T("EPG / XMLTV URL or Local File:")).pack(anchor="w", padx=30, pady=(15,0))
        self.epg_entry = ctk.CTkEntry(settings_win, placeholder_text="http://... or C:\\path\\epg.xml", width=500)
        self.epg_entry.pack(pady=5, padx=30, fill="x")

        ctk.CTkLabel(settings_win, text=T("Buffering (ms) - Lower = less delay (recommended 800)"), 
                     font=ctk.CTkFont(size=12)).pack(anchor="w", padx=30, pady=(20,5))
        buffering_frame = ctk.CTkFrame(settings_win)
        buffering_frame.pack(pady=5, padx=30, fill="x")
        self.buffering_combo = ctk.CTkComboBox(buffering_frame, 
                                               values=["800", "1000", "1200", "1500", "2000"],
                                               variable=self.buffering_var, width=140)
        self.buffering_combo.pack(side="left", padx=(0,10))
        ctk.CTkLabel(buffering_frame, text="ms").pack(side="left")

        ctk.CTkButton(settings_win, text=T("Load Playlist & EPG Now"), 
                      font=ctk.CTkFont(size=14, weight="bold"),
                      height=40,
                      command=self.load_playlist_and_epg).pack(pady=25, padx=30, fill="x")

        if self.last_playlist_path:
            self.url_entry.insert(0, self.last_playlist_path)
        self.epg_entry.insert(0, self.last_epg_path or EPG_URL)

        self.build_country_settings(settings_win)
        self.build_bottom_bar_settings(settings_win)
        self.build_language_settings(settings_win)
        self.build_track_settings(settings_win)
        self.build_theme_settings(settings_win)
        self.build_background_settings(settings_win)
        self.build_backup_settings(settings_win)
        self.build_update_settings(settings_win)

        bottom = ctk.CTkFrame(settings_win, fg_color="transparent")
        bottom.pack(fill="x", padx=30, pady=10)
        # Errors (failed recordings, crashes) are kept in Logs\errors.log, login masked: safe to send
        ctk.CTkButton(bottom, text="📄 " + T("Error log"), width=140, fg_color=C.button, text_color=C.text,
                      hover_color=C.button_hover, command=error_log.open_log_folder).pack(side="left")
        ctk.CTkButton(bottom, text=T("Close"), command=close_settings).pack(side="right")

    # ---------- Settings: provider login (Windows Credential Manager) ----------
    def open_provider_login(self, settings_win, on_saved=None):
        """Server, username and password of the IPTV subscription, kept in Windows Credential
        Manager (provider_login). A changed login rebuilds the playlists: every stream URL in
        them contains the login."""
        win = self.pages.open()
        win.help_topic = "settings"
        win.title("🔑 " + T("Provider login"))
        win.geometry("560x400")
        win.resizable(False, False)
        win.transient(settings_win)
        win.grab_set()
        old = provider_login.load() or {}
        try:
            host, user, password = playlist_updater.read_provider_login()
        except ValueError:
            host, user, password = old.get("host", ""), old.get("username", ""), old.get("password", "")

        ctk.CTkLabel(win, text=T("Provider login"), font=ctk.CTkFont(size=16, weight="bold")).pack(
            anchor="w", padx=24, pady=(18, 2))
        place = provider_login.where()
        ctk.CTkLabel(win, text=T("Stored encrypted in Windows Credential Manager, for your Windows account only.")
                     if place != "file" else T("Still in the plain-text file Provider.conf; Save moves it to "
                                                "Windows Credential Manager."),
                     text_color=C.text_muted, wraplength=510, justify="left").pack(anchor="w", padx=24)
        form = ctk.CTkFrame(win, fg_color="transparent")
        form.pack(fill="x", padx=24, pady=12)
        form.grid_columnconfigure(1, weight=1)
        entries = {}
        for row, (key, label, value) in enumerate((("host", T("Server"), host), ("username", T("Username"), user),
                                                    ("password", T("Password"), password))):
            ctk.CTkLabel(form, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=5)
            entry = ctk.CTkEntry(form, placeholder_text="http://example.com:8080" if key == "host" else "",
                                 show="•" if key == "password" else "")
            entry.grid(row=row, column=1, sticky="ew", pady=5)
            entry.insert(0, value)
            entries[key] = entry
        shown = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(form, text=T("Show password"), variable=shown,
                        command=lambda: entries["password"].configure(show="" if shown.get() else "•")).grid(
            row=3, column=1, sticky="w", pady=(2, 0))
        status = ctk.CTkLabel(win, text="", wraplength=510, justify="left")
        status.pack(anchor="w", padx=24)

        def save():
            values = {key: entry.get().strip() for key, entry in entries.items()}
            if not all(values.values()):
                status.configure(text=T("Fill in the server, username and password."), text_color=C.error)
                return
            if "://" not in values["host"]:
                values["host"] = "http://" + values["host"]
            values["host"] = values["host"].rstrip("/")
            changed = (values["host"], values["username"], values["password"]) != (host.rstrip("/"), user, password)
            login = dict(old, **values)
            if changed:
                login["m3u_link"] = ""          # built from the new login from now on
            try:
                provider_login.store(login)
            except (OSError, ValueError) as e:
                error_log.error("Could not save the provider login", e)
                status.configure(text=T("Could not save the login ({error})", error=type(e).__name__),
                                 text_color=C.error)
                return
            provider_login.remove_conf()        # the old plain-text file is no longer needed
            if on_saved:
                on_saved()
            if changed:
                self.rebuild_playlists_for_login()
            win.destroy()

        buttons = ctk.CTkFrame(win, fg_color="transparent")
        buttons.pack(side="bottom", fill="x", padx=24, pady=16)
        ctk.CTkButton(buttons, text=T("Save"), command=save).pack(side="right")
        ctk.CTkButton(buttons, text=T("Cancel"), fg_color=C.button, text_color=C.text,
                      hover_color=C.button_hover, command=win.destroy).pack(side="right", padx=8)
        win.bind("<Return>", lambda e: save())
        win.bind("<Escape>", lambda e: win.destroy())
        win.after(150, lambda: entries["host" if not host else "password"].focus_set())

    def rebuild_playlists_for_login(self):
        """New login: download the playlists again (their stream URLs carry the login)."""
        self.show_auto_message("Updating Playlists", T("Login saved. Downloading the playlists with it… "
                                                       "(about 5 minutes; you can keep watching)"))

        def rebuild():
            updater = playlist_updater.RUNNING or PlaylistUpdater()
            updater.wait_until_idle()
            if updater.update_now(reason="new provider login"):
                self.safe_after(0, lambda: self.set_content_type(self.current_content_type))
        threading.Thread(target=rebuild, daemon=True).start()

    # ---------- Settings: countries in the playlist files ----------
    COUNTRY_COLUMNS = 4

    def build_country_settings(self, parent):
        """Settings section: the active countries and a button that opens the selector
        (the provider's country list is only fetched then)."""
        section = ctk.CTkFrame(parent)
        section.pack(fill="x", padx=30, pady=(0, 8))
        ctk.CTkLabel(section, text=T("Countries in the playlists"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=12, pady=(8, 0))
        active_label = ctk.CTkLabel(section, text="", text_color=C.ok, anchor="w", justify="left",
                                    wraplength=600)
        active_label.pack(anchor="w", fill="x", padx=12)
        self.show_active_countries(active_label)
        ctk.CTkButton(section, text="🌍 " + T("Choose countries…"), width=200,
                      command=lambda: self.open_country_selector(parent, active_label)).pack(
            anchor="w", padx=12, pady=(6, 10))

    def open_country_selector(self, settings_win, settings_active_label):
        """Checkboxes for the provider's countries; Apply saves the choice and rebuilds
        Live/Movies/Series.m3u with it (one ~5 min download, in the background)."""
        win = self.pages.open()
        win.help_topic = "settings"
        win.title("🌍 " + T("Country selection"))
        win.geometry("800x540")
        win.transient(settings_win)
        win.grab_set()
        section = ctk.CTkFrame(win)
        section.pack(fill="both", expand=True, padx=15, pady=15)
        ctk.CTkLabel(section, text=T("Countries in the playlists"),
                     font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=12, pady=(8, 0))
        active_label = ctk.CTkLabel(section, text="", text_color=C.ok, anchor="w", justify="left",
                                    wraplength=650)
        active_label.pack(anchor="w", fill="x", padx=12)
        boxes = ctk.CTkScrollableFrame(section, height=300, fg_color=C.panel_alt)
        boxes.pack(fill="both", expand=True, padx=12, pady=6)
        loading = ctk.CTkLabel(boxes, text=T("Loading the provider's countries…"), text_color=C.text_muted)
        loading.grid(row=0, column=0, sticky="w", padx=6, pady=6)
        bottom = ctk.CTkFrame(section, fg_color="transparent")
        bottom.pack(fill="x", padx=12, pady=(0, 8))
        apply_btn = ctk.CTkButton(bottom, text=T("Apply & rebuild playlists"), width=200, state="disabled",
                                  command=lambda: self.apply_country_selection(
                                      variables, status, apply_btn, (active_label, settings_active_label)))
        apply_btn.pack(side="left")
        ctk.CTkButton(bottom, text=T("Close"), width=80, command=win.destroy).pack(side="right")
        status = ctk.CTkLabel(bottom, text="", text_color=C.text_muted, anchor="w", justify="left", wraplength=430)
        status.pack(side="left", padx=12, fill="x", expand=True)
        variables = {}
        self.show_active_countries(active_label)
        if getattr(self, "_country_rebuild_running", False):
            status.configure(text=T("Rebuilding the playlists… (about 5 minutes)"))

        def fetch():
            try:
                counts = playlist_updater.fetch_country_list()
                error = None
            except Exception as e:
                counts, error = {}, e
            self.safe_after(0, lambda: fill(counts, error))

        def fill(counts, error):
            if not boxes.winfo_exists():
                return
            loading.destroy()
            selected = playlist_updater.selected_countries()
            codes = set(counts) | selected
            if error:
                status.configure(text=T("Could not load the country list ({error}); only the chosen countries are shown.",
                                        error=type(error).__name__), text_color=C.warn)
            # Chosen countries first, then by number of categories
            ordered = sorted(codes, key=lambda c: (c not in selected, -counts.get(c, 0), c))
            for i, code in enumerate(ordered):
                var = tk.BooleanVar(value=code in selected)
                variables[code] = var
                text = playlist_updater.country_label(code)
                if counts.get(code):
                    text += f"  ({counts[code]})"
                ctk.CTkCheckBox(boxes, text=text, variable=var, width=150, checkbox_width=18,
                                checkbox_height=18).grid(row=i // self.COUNTRY_COLUMNS,
                                                         column=i % self.COUNTRY_COLUMNS,
                                                         sticky="w", padx=6, pady=3)
            if not getattr(self, "_country_rebuild_running", False):
                apply_btn.configure(state="normal")

        threading.Thread(target=fetch, daemon=True).start()

    def show_active_countries(self, *labels):
        active, since = playlist_updater.active_countries()
        text = T("Active now: {countries}", countries=", ".join(
            playlist_updater.country_label(c).replace("  ", " ") for c in sorted(active)))
        if since:
            text += "   " + T("(playlists built {when})", when=since.replace("T", " "))
        selected = playlist_updater.selected_countries()
        if selected != active:
            text += "\n" + T("Chosen, not built yet: {countries}", countries=", ".join(sorted(selected)))
        for label in labels:
            try:
                label.configure(text=text)
            except tk.TclError:
                pass                             # that window was closed

    def apply_country_selection(self, variables, status, apply_btn, active_labels):
        chosen = {code for code, var in variables.items() if var.get()}
        if not chosen:
            status.configure(text=T("Choose at least one country."), text_color=C.error)
            return
        playlist_updater.save_selected_countries(chosen)
        if chosen == playlist_updater.active_countries()[0]:
            status.configure(text=T("These countries are already active."), text_color=C.text_muted)
            self.show_active_countries(*active_labels)
            return
        apply_btn.configure(state="disabled")
        status.configure(text=T("Rebuilding the playlists… (about 5 minutes; you can keep watching)"),
                         text_color=C.highlight)
        self.show_active_countries(*active_labels)
        self._country_rebuild_running = True

        def rebuild():
            updater = playlist_updater.RUNNING or PlaylistUpdater()
            updater.wait_until_idle()            # an hourly update may be running: then go after it
            counts = updater.update_now(reason="country selection")
            self.safe_after(0, lambda: done(counts))

        def done(counts):
            self._country_rebuild_running = False
            try:
                if counts:
                    status.configure(text=T("Done: Live {live}, Movies {movies}, Series {series}.", live=counts["Live"],
                                            movies=counts["Movies"], series=counts["Series"]), text_color=C.ok)
                else:
                    status.configure(text=T("Rebuild failed; the previous playlists are kept. "
                                            "It is retried at the next hourly check."), text_color=C.error)
                apply_btn.configure(state="normal")
            except tk.TclError:
                pass                             # Settings was closed meanwhile
            self.show_active_countries(*active_labels)
            if counts:
                self.set_content_type(self.current_content_type)   # reload the visible list

        threading.Thread(target=rebuild, daemon=True).start()
