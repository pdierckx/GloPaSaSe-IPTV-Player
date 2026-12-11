"""The Downloads page (a pages.py page): the queue with progress, speed and time left,
pause / resume / cancel, and the finished downloads with Play and Delete."""
import os

import customtkinter as ctk

import downloads as dl
from i18n import T
from theme import C


def time_left(seconds):
    seconds = int(seconds)
    if seconds < 60:
        return T("{count} s left", count=max(1, seconds))
    if seconds < 3600:
        return T("{minutes} min left", minutes=seconds // 60)
    return T("{hours} h {minutes} min left", hours=seconds // 3600, minutes=seconds % 3600 // 60)


def job_title(job):
    if job.get("series"):
        return f"{job['series']} · {os.path.splitext(os.path.basename(job['path']))[0]}"
    return job["title"]


class DownloadsPage:
    def __init__(self, body, manager, on_play, ask, open_folder):
        """on_play(job) plays a finished download; ask(title, text, yes_text, on_yes) confirms;
        open_folder() opens the Downloads folder in Explorer."""
        self.body = body
        self.manager = manager
        self.on_play = on_play
        self.ask = ask
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(4, 4))
        self.summary = ctk.CTkLabel(top, text="", text_color=C.text_muted, anchor="w")
        self.summary.pack(side="left")
        ctk.CTkButton(top, text="📂 " + T("Open folder"), width=130, fg_color=C.button,
                      hover_color=C.button_hover, text_color=C.text, command=open_folder).pack(side="right")
        self._build_options(body)
        self.notice = ctk.CTkLabel(body, text="", text_color=C.warn,
                                   anchor="w", justify="left", wraplength=640)
        self.notice.pack(fill="x", padx=20)
        self.rows_frame = ctk.CTkFrame(body, fg_color="transparent")
        self.rows_frame.pack(fill="both", expand=True, padx=12, pady=(6, 10))
        self._shown = None              # (key, status) per row: rebuild when this changes
        self.rows = {}
        self.refresh()

    AFTER_WATCHING = {"Keep": "keep", "Ask": "ask", "Delete": "delete"}

    def _build_options(self, body):
        """The download options (app_settings.json): next episode, only at night, after watching."""
        from player_util import load_app_settings, save_app_setting
        settings = load_app_settings()
        box = ctk.CTkFrame(body, fg_color=C.panel)
        box.pack(fill="x", padx=20, pady=(2, 6))
        next_var = ctk.BooleanVar(value=bool(settings.get("downloads_next_episode")))
        night_var = ctk.BooleanVar(value=bool(settings.get("downloads_night_only")))

        def night_changed():
            save_app_setting("downloads_night_only", night_var.get())
            self.manager.night_only = night_var.get()
            self.manager._wake.set()

        ctk.CTkSwitch(box, text=T("Download the next episode automatically when you finish one"),
                      variable=next_var,
                      command=lambda: save_app_setting("downloads_next_episode", next_var.get())
                      ).pack(anchor="w", padx=12, pady=(8, 3))
        ctk.CTkSwitch(box, text=T("Only download at night ({start}:00–{end}:00)", start=f"{dl.NIGHT[0]:02d}",
                                  end=f"{dl.NIGHT[1]:02d}"),
                      variable=night_var, command=night_changed).pack(anchor="w", padx=12, pady=3)
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(anchor="w", padx=12, pady=(3, 8))
        ctk.CTkLabel(row, text=T("After watching a download:")).pack(side="left", padx=(0, 10))
        names = {T(name): value for name, value in self.AFTER_WATCHING.items()}
        current = settings.get("downloads_after_watching", "ask")
        choice = ctk.StringVar(value=next((n for n, v in names.items() if v == current), T("Ask")))
        ctk.CTkSegmentedButton(row, values=list(names), variable=choice,
                               command=lambda name: save_app_setting("downloads_after_watching", names[name])
                               ).pack(side="left")

    # ---------- building ----------
    def refresh(self):
        if not self.body.winfo_exists():
            return
        jobs = list(self.manager.jobs)
        # unfinished first (queue order), then the finished ones, newest first
        jobs = [j for j in jobs if j["status"] != dl.DONE] + \
            sorted((j for j in jobs if j["status"] == dl.DONE), key=lambda j: j.get("added") or 0, reverse=True)
        shown = [(job["key"], job["status"] == dl.DONE) for job in jobs]
        if shown != self._shown:
            self._shown = shown
            self._build(jobs)
        for job in jobs:
            self._update_row(job)
        on_disk = sum(job.get("size") or 0 for job in jobs if job["status"] == dl.DONE)
        free = dl.free_space(dl.DOWNLOAD_DIR if os.path.isdir(dl.DOWNLOAD_DIR) else ".")
        summary = (T("1 download · {size} on disk", size=dl.size_text(on_disk)) if len(jobs) == 1 else
                   T("{count} downloads · {size} on disk", count=len(jobs), size=dl.size_text(on_disk)))
        if free is not None:
            summary += " · " + T("{size} free", size=dl.size_text(free))
        self.summary.configure(text=summary)
        if not self.manager.held:
            notice = ""
        elif self.manager.held_reason == "night":
            notice = T("Downloads wait for the night: they run between {start}:00 and {end}:00.",
                       start=f"{dl.NIGHT[0]:02d}", end=f"{dl.NIGHT[1]:02d}")
        else:
            notice = T("Waiting while you watch or record: your subscription allows one "
                       "connection at a time. Downloading continues when you stop.")
        self.notice.configure(text=notice)
        self.body.after(1000, self.refresh)

    def _build(self, jobs):
        for child in self.rows_frame.winfo_children():
            child.destroy()
        self.rows = {}
        if not jobs:
            ctk.CTkLabel(self.rows_frame, text=T("Nothing downloaded yet. Use ⬇ Download on a movie or "
                                                 "series page to keep a copy on this PC."),
                         text_color=C.text_muted, wraplength=600).pack(pady=40)
            return
        small = dict(height=28, fg_color=C.button, hover_color=C.button_hover, text_color=C.text)
        for job in jobs:
            row = ctk.CTkFrame(self.rows_frame, fg_color=C.panel)
            row.pack(fill="x", pady=3)
            buttons = ctk.CTkFrame(row, fg_color="transparent")
            buttons.pack(side="right", padx=8)
            key = job["key"]
            widgets = {}
            if job["status"] == dl.DONE:
                ctk.CTkButton(buttons, text="▶ " + T("Play"), width=80, height=28,
                              command=lambda j=job: self.on_play(j)).pack(side="left", padx=3)
                ctk.CTkButton(buttons, text="🗑 " + T("Delete"), width=90, command=lambda j=job: self._delete(j),
                              **small).pack(side="left", padx=3)
            else:
                widgets["toggle"] = ctk.CTkButton(buttons, text="", width=100,
                                                  command=lambda k=key: self._toggle(k), **small)
                widgets["toggle"].pack(side="left", padx=3)
                ctk.CTkButton(buttons, text="✕ " + T("Cancel"), width=90, command=lambda j=job: self._cancel(j),
                              **small).pack(side="left", padx=3)
            text = ctk.CTkFrame(row, fg_color="transparent")
            text.pack(side="left", fill="x", expand=True, padx=12, pady=6)
            ctk.CTkLabel(text, text=job_title(job), anchor="w",
                         font=ctk.CTkFont(size=13, weight="bold")).pack(fill="x")
            widgets["status"] = ctk.CTkLabel(text, text="", anchor="w", text_color=C.text_muted,
                                             font=ctk.CTkFont(size=11))
            widgets["status"].pack(fill="x")
            if job["status"] != dl.DONE:
                widgets["bar"] = ctk.CTkProgressBar(text, height=6)
                widgets["bar"].pack(fill="x", pady=(2, 2))
            self.rows[key] = widgets

    def _update_row(self, job):
        widgets = self.rows.get(job["key"])
        if not widgets:
            return
        status, done, size = job["status"], job.get("done") or 0, job.get("size") or 0
        amount = f"{dl.size_text(done)} / {dl.size_text(size)}" if size else dl.size_text(done)
        if status == dl.DONE:
            text = "✓ " + T("Downloaded") + f" · {dl.size_text(size)}"
        elif status == dl.DOWNLOADING:
            speed = self.manager.speed
            text = T("Downloading") + f" · {amount}"
            if speed > 0:
                text += f" · {dl.size_text(speed)}/s"
                if size > done:
                    text += " · " + time_left((size - done) / speed)
        elif status == dl.WAITING or (status == dl.QUEUED and self.manager.held):
            text = (T("Waiting for the night") if self.manager.held_reason == "night"
                    else T("Waiting for the connection")) + (f" · {amount}" if done else "")
        elif status == dl.QUEUED:
            text = T("In the queue") + (f" · {amount}" if done else "")
            if job.get("error"):
                text += " · " + T("retrying after an error")
        elif status == dl.PAUSED:
            text = T("Paused") + (f" · {amount}" if done else "")
        else:
            text = T("Failed") + (" · " + T("not enough disk space") if job.get("error") == "disk full" else "")
        widgets["status"].configure(text=text)
        if "bar" in widgets:
            widgets["bar"].set(done / size if size else 0)
        if "toggle" in widgets:
            widgets["toggle"].configure(text="▶ " + T("Resume") if status in (dl.PAUSED, dl.FAILED)
                                        else "⏸ " + T("Pause"))

    # ---------- actions ----------
    def _toggle(self, key):
        job = self.manager.get(key)
        if job and job["status"] in (dl.PAUSED, dl.FAILED):
            self.manager.resume(key)
        else:
            self.manager.pause(key)
        self._update_row(self.manager.get(key) or {"key": key, "status": dl.PAUSED})

    def _cancel(self, job):
        if not job.get("done"):
            self.manager.remove(job["key"])
            return
        self.ask(T("Cancel download?"), job_title(job) + "\n" + T("The part downloaded so far is deleted."),
                 T("Cancel download"), lambda: self.manager.remove(job["key"]))

    def _delete(self, job):
        def delete():
            self.manager.delete(job["key"])
        self.ask(T("Delete download?"), job_title(job) + "\n" + T("The file goes to the Recycle Bin."),
                 T("Delete"), delete)
