"""Update Live.m3u, Movies.m3u and Series.m3u now (download + country filter).

The work is done by playlist_updater.py; the provider login comes from Windows Credential Manager (provider_login.py), or an old Provider.conf.
The app itself runs the same update automatically when the files are due
(Live weekly, Movies/Series daily).

Usage:  python Filter_m3u.py [path-or-url-of-full-playlist]
"""
import sys
import time

from playlist_updater import selected_countries, update_playlists

if __name__ == "__main__":
    source = sys.argv[1] if len(sys.argv) > 1 else None
    started = time.time()
    counts = update_playlists(source=source)
    print(f"Countries {sorted(selected_countries())}: Live {counts['Live']}, Movies {counts['Movies']}, "
          f"Series {counts['Series']} ({time.time() - started:.0f}s)")
