"""Update check: is a newer GloPaSaSe on GitHub?

The source repository is private, so new versions are published as releases of the public
repository RELEASES_REPO (`python publish_release.py` after `python build_exe.py`): tag
`v1.9.0`, the setup `GloPaSaSe-Setup-1.9.0.exe` as an asset, the release text as notes.

The player asks `latest_release()` at most once a day (`due`), in a thread, and keeps the
answer in update_check.json, so the start screen can show "Version x available" at once on
the next start. `download_setup` fetches the setup to a temporary folder; the player runs it
(the setup closes the running copy itself with `GloPaSaSe.exe --exit`).
"""
import json
import os
import re
import tempfile
import time

import requests

from error_log import APP_VERSION

RELEASES_REPO = "pdierckx/GloPaSaSe-releases"
API_URL = f"https://api.github.com/repos/{RELEASES_REPO}/releases/latest"
PAGE_URL = f"https://github.com/{RELEASES_REPO}/releases/latest"
STATE_FILE = "update_check.json"
CHECK_EVERY = 24 * 3600
TIMEOUT = 15
SETUP_RE = re.compile(r"^GloPaSaSe-Setup-[\w.]+\.exe$", re.I)


def parse_version(text):
    """'v1.9.0' / '1.9' -> (1, 9, 0); None when it isn't a version."""
    m = re.fullmatch(r"\s*v?(\d+)(?:\.(\d+))?(?:\.(\d+))?\s*", text or "")
    if not m:
        return None
    return tuple(int(part or 0) for part in m.groups())


def is_newer(latest, current=APP_VERSION):
    a, b = parse_version(latest), parse_version(current)
    return bool(a and b and a > b)


def release_info(data):
    """The parts of GitHub's release JSON the player uses, or None for a draft/pre-release or
    a tag that isn't a version."""
    if not isinstance(data, dict) or data.get("draft") or data.get("prerelease"):
        return None
    version = parse_version(data.get("tag_name"))
    if not version:
        return None
    setup = next((a for a in data.get("assets") or []
                  if SETUP_RE.match(a.get("name") or "") and a.get("browser_download_url")), None)
    return {"version": ".".join(map(str, version)),
            "notes": (data.get("body") or "").strip()[:4000],
            "page": data.get("html_url") or PAGE_URL,
            "setup": setup["browser_download_url"] if setup else None,
            "setup_name": setup["name"] if setup else None,
            "size": int(setup.get("size") or 0) if setup else 0,
            "published": data.get("published_at") or ""}


def latest_release(get=requests.get):
    """The newest release (release_info), or None when there is none yet. Raises on network errors."""
    response = get(API_URL, timeout=TIMEOUT,
                   headers={"Accept": "application/vnd.github+json", "User-Agent": "GloPaSaSe-update-check"})
    if response.status_code == 404:          # no release published yet
        return None
    response.raise_for_status()
    return release_info(response.json())


# ---------- remembered answer ----------
def load_state(path=STATE_FILE):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(state, path=STATE_FILE):
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1)
        os.replace(tmp, path)
    except OSError:
        pass


def due(state, now=None):
    return (now or time.time()) - float(state.get("checked", 0) or 0) >= CHECK_EVERY


def available(state, current=APP_VERSION):
    """The remembered release if it is newer than this program and not skipped, else None."""
    info = state.get("latest")
    if not isinstance(info, dict) or not is_newer(info.get("version"), current):
        return None
    if state.get("skipped") == info.get("version"):
        return None
    return info


def check(path=STATE_FILE, get=requests.get, now=None):
    """Ask GitHub and remember the answer: the state dict. Raises on network errors."""
    state = load_state(path)
    state["latest"] = latest_release(get)
    state["checked"] = now or time.time()
    save_state(state, path)
    return state


def download_setup(info, progress=None, folder=None, get=requests.get):
    """Download the release's setup; returns its path. progress(done, total) is called while
    downloading. Raises on errors or an incomplete file."""
    folder = folder or os.path.join(tempfile.gettempdir(), "GloPaSaSe-update")
    os.makedirs(folder, exist_ok=True)
    name = info.get("setup_name") or ""
    if not SETUP_RE.match(name) or not info.get("setup"):
        raise ValueError("This release has no setup file")
    path = os.path.join(folder, name)
    part = path + ".part"
    with get(info["setup"], stream=True, timeout=TIMEOUT,
             headers={"User-Agent": "GloPaSaSe-update-check"}) as response:
        response.raise_for_status()
        total = int(response.headers.get("Content-Length") or info.get("size") or 0)
        done = 0
        with open(part, "wb") as f:
            for chunk in response.iter_content(256 * 1024):
                f.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
    expected = info.get("size") or total
    if expected and os.path.getsize(part) != expected:
        os.remove(part)
        raise OSError("The download is incomplete")
    os.replace(part, path)
    return path
