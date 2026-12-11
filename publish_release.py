"""Publish the built setup as a GitHub release of the public releases repository, where the
installed programs look for updates (update_check.RELEASES_REPO).

    python build_exe.py
    python publish_release.py ["release notes"]

Creates the release v<APP_VERSION> (notes: the argument, else the subject of the last
"Version x: ..." commit) and uploads build/GloPaSaSe-Setup-<version>.exe to it. The GitHub
login is the one git already uses for github.com (`git credential fill`, Windows Credential
Manager); a fine-grained token in GITHUB_TOKEN works too. It needs "Contents: write" on the
releases repository. The token is never printed.
"""
import base64
import os
import subprocess
import sys

import requests

from error_log import APP_VERSION as VERSION
from update_check import RELEASES_REPO

ROOT = os.path.dirname(os.path.abspath(__file__))
SETUP = os.path.join(ROOT, "build", f"GloPaSaSe-Setup-{VERSION}.exe")
API = f"https://api.github.com/repos/{RELEASES_REPO}"


def github_token():
    if os.environ.get("GITHUB_TOKEN"):
        return os.environ["GITHUB_TOKEN"]
    result = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n",
                            capture_output=True, text=True, cwd=ROOT,
                            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    for line in result.stdout.splitlines():
        if line.startswith("password="):
            return line[len("password="):]
    sys.exit("No GitHub login found: push once with git, or set GITHUB_TOKEN.")


def default_notes():
    subject = subprocess.run(["git", "log", "-1", "--format=%s", "--grep=^Version "],
                             capture_output=True, text=True, cwd=ROOT).stdout.strip()
    return subject.partition(": ")[2] or f"GloPaSaSe {VERSION}"


README = """# GloPaSaSe IPTV-Player

Setups of the GloPaSaSe IPTV-Player for Windows. Installed copies check this
repository's latest release for updates. Download the setup from
[Releases](../../releases/latest).
"""


def fail(response, what):
    """Stop with GitHub's own explanation of a refused request."""
    try:
        data = response.json()
        detail = data.get("message", "")
        detail += "".join(f"; {e.get('message') or e.get('code')}" for e in data.get("errors") or [])
    except ValueError:
        detail = response.text[:200]
    sys.exit(f"{what} failed ({response.status_code}): {detail}")


def ensure_first_commit(session):
    """A release needs a commit to tag; a new, empty repository gets a README first."""
    if session.get(f"{API}/commits", params={"per_page": 1}, timeout=30).status_code != 409:
        return                               # 409: "Git Repository is empty"
    response = session.put(f"{API}/contents/README.md", timeout=30, json={
        "message": "Add README", "content": base64.b64encode(README.encode()).decode()})
    if not response.ok:
        fail(response, "Creating the first commit (README.md)")
    print(f"{RELEASES_REPO} was empty: added README.md as its first commit.")


def main():
    if not os.path.exists(SETUP):
        sys.exit(f"{os.path.basename(SETUP)} not found: run python build_exe.py first.")
    notes = sys.argv[1] if len(sys.argv) > 1 else default_notes()
    session = requests.Session()
    session.headers.update({"Authorization": f"Bearer {github_token()}",
                            "Accept": "application/vnd.github+json", "User-Agent": "GloPaSaSe-release"})
    tag = f"v{VERSION}"
    existing = session.get(f"{API}/releases/tags/{tag}", timeout=30)
    if existing.status_code == 200:
        sys.exit(f"Release {tag} already exists in {RELEASES_REPO}.")
    ensure_first_commit(session)
    created = session.post(f"{API}/releases", timeout=30, json={
        "tag_name": tag, "name": f"GloPaSaSe {VERSION}", "body": notes, "draft": False, "prerelease": False})
    if created.status_code == 404:
        sys.exit(f"{RELEASES_REPO} not found, or the GitHub login may not write to it.")
    if not created.ok:
        fail(created, "Creating the release")
    upload = created.json()["upload_url"].split("{")[0]
    with open(SETUP, "rb") as f:
        response = session.post(upload, params={"name": os.path.basename(SETUP)}, data=f, timeout=600,
                                headers={"Content-Type": "application/octet-stream"})
    if not response.ok:
        fail(response, "Uploading the setup")
    print(f"Published {tag} with {os.path.basename(SETUP)} ({os.path.getsize(SETUP) / 1e6:.1f} MB): "
          f"{created.json()['html_url']}")


if __name__ == "__main__":
    main()
