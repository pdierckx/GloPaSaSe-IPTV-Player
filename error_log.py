"""Error log: Logs/errors.log in the data folder, safe to send to someone.

Everything written to stderr (uncaught exceptions in Tk callbacks and threads) and every
`error(...)` call ends up here, with a timestamp. The provider login is masked in every line
(stream URLs embed username/password), so the file can be shared as is. The file is rotated
at MAX_BYTES (errors.1.log, errors.2.log are the older parts).

setup() is called once at start-up, after the working directory is the data folder.
"""
import os
import re
import sys
import threading
import time
from datetime import datetime

LOG_DIR = "Logs"
LOG_NAME = "errors.log"
MAX_BYTES = 1024 * 1024
KEEP = 2                         # rotated parts kept
APP_VERSION = "1.1.0-experiment"

_lock = threading.RLock()
_secrets = None                  # literal strings to mask (provider username/password)
_session_header_written = False
_last_write = 0.0

# Login in stream / API URLs: /live/USER/PASS/123.ts, ?username=..&password=.., user:pass@host
_URL_PATTERNS = [
    (re.compile(r"(/(?:live|movie|series|timeshift)/)[^/\s\"']+/[^/\s\"']+/", re.I), r"\1***/***/"),
    (re.compile(r"((?:username|password|user|pass)=)[^&\s\"']+", re.I), r"\1***"),
    (re.compile(r"(\b[a-z][a-z0-9+.-]*://)[^/\s:@\"']+:[^/\s@\"']+@", re.I), r"\1***:***@"),
]


def log_path():
    return os.path.join(os.getcwd(), LOG_DIR, LOG_NAME)


def log_dir():
    return os.path.join(os.getcwd(), LOG_DIR)


def _load_secrets():
    global _secrets
    secrets = []
    try:
        from playlist_updater import read_provider_login
        _host, user, password = read_provider_login()
        secrets = [s for s in (user, password) if s and len(s) >= 3]
    except Exception:
        pass
    _secrets = sorted(set(secrets), key=len, reverse=True)


def forget_secrets():
    """Reload the login to mask on the next write (after it was changed)."""
    global _secrets
    _secrets = None


def redact(text):
    """Text with the provider login masked."""
    if _secrets is None:
        _load_secrets()
    text = str(text)
    for pattern, repl in _URL_PATTERNS:
        text = pattern.sub(repl, text)
    for secret in _secrets:
        text = text.replace(secret, "***")
    return text


def _rotate(path):
    try:
        if os.path.getsize(path) < MAX_BYTES:
            return
    except OSError:
        return
    for i in range(KEEP, 0, -1):
        older = path.replace(".log", f".{i}.log")
        newer = path if i == 1 else path.replace(".log", f".{i - 1}.log")
        try:
            if os.path.exists(newer):
                os.replace(newer, older)
        except OSError:
            pass


def _session_header():
    import platform
    vlc_version = ""
    try:
        import vlc
        vlc_version = vlc.libvlc_get_version().decode(errors="replace")
    except Exception:
        pass
    mode = "exe" if getattr(sys, "frozen", False) else "script"
    return (f"\n===== {datetime.now():%Y-%m-%d %H:%M:%S}  GloPaSaSe {APP_VERSION} ({mode}), "
            f"Python {platform.python_version()}, Windows {platform.version()}"
            + (f", VLC {vlc_version}" if vlc_version else "") + " =====\n")


def write(text, stamp=True):
    """Append text to the log (masked). A session header goes before the first entry of
    each run, so an empty log means nothing went wrong. stamp: True = timestamp first,
    "burst" = only when nothing was written in the last second (stderr: one per traceback)."""
    global _session_header_written, _last_write
    if not text:
        return
    text = redact(text)
    with _lock:
        try:
            path = log_path()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            _rotate(path)
            with open(path, "a", encoding="utf-8") as f:
                if not _session_header_written:
                    _session_header_written = True
                    f.write(_session_header())
                now = time.time()
                if stamp is True or (stamp == "burst" and now - _last_write > 1):
                    f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] ")
                _last_write = now
                f.write(text)
        except OSError:
            pass


def error(message, exc=None):
    """Log an error message, with the traceback of `exc` (or of the exception being
    handled when exc=True)."""
    text = str(message).rstrip() + "\n"
    if exc:
        import traceback
        if exc is True:
            text += traceback.format_exc()
        else:
            text += "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    write(text)
    _echo(text)


def _echo(text):
    """Also show it on the console when there is one (script mode)."""
    stream = _original_stderr
    if stream is not None:
        try:
            stream.write(redact(text))
            stream.flush()
        except Exception:
            pass


class _StderrTee:
    """sys.stderr replacement: writes to the console (if any) and to the log."""

    def __init__(self, console):
        self.console = console

    def write(self, text):
        if self.console is not None:
            try:
                self.console.write(text)
            except Exception:
                pass
        write(text, stamp="burst")
        return len(text)

    def flush(self):
        if self.console is not None:
            try:
                self.console.flush()
            except Exception:
                pass

    def isatty(self):
        return bool(self.console and getattr(self.console, "isatty", lambda: False)())

    @property
    def encoding(self):
        return getattr(self.console, "encoding", "utf-8")


_original_stderr = None


def setup():
    """Route stderr (and stdout of the windowed .exe, which has no console) into the log,
    and log uncaught exceptions of the main thread, worker threads and Tk callbacks."""
    global _original_stderr
    _original_stderr = sys.stderr
    sys.stderr = _StderrTee(sys.stderr)
    if sys.stdout is None:                 # .exe: the few prints left are error reports
        sys.stdout = sys.stderr

    def thread_hook(args):
        if args.exc_type is SystemExit:
            return
        name = args.thread.name if args.thread else "?"
        error(f"Uncaught error in thread {name}", args.exc_value)
    threading.excepthook = thread_hook

    def main_hook(exc_type, exc, tb):
        if issubclass(exc_type, KeyboardInterrupt):
            return sys.__excepthook__(exc_type, exc, tb)
        error("Uncaught error", exc)
    sys.excepthook = main_hook

    try:
        import tkinter

        def report_callback_exception(self, exc_type, exc, tb):
            error("Error in a window callback", exc)
        tkinter.Tk.report_callback_exception = report_callback_exception
    except Exception:
        pass


def tail_of(path, lines=40):
    """Last lines of a text file (for a recorder's VLC log)."""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 64 * 1024))
            data = f.read().decode("utf-8", errors="replace")
    except OSError:
        return ""
    return "\n".join(line.lstrip("\ufeff") for line in data.splitlines()[-lines:])


def open_log_folder():
    """Explorer with errors.log selected (or the folder, when there is no log yet)."""
    import subprocess
    os.makedirs(log_dir(), exist_ok=True)
    if os.path.exists(log_path()):
        subprocess.Popen(["explorer", "/select,", log_path()])
    else:
        os.startfile(log_dir())
