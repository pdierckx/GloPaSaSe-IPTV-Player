# GloPaSaSe IPTV-Player

A Windows desktop player for IPTV subscriptions that use an Xtream Codes login: live TV,
radio, movies and series in one window, with a programme guide, recording, downloads and a
remote control for your phone or tablet. It is written in Python (customtkinter) and plays
through VLC.

The player brings no channels of its own: it shows what your IPTV provider's subscription
offers.

## Download

Windows setups are published as releases of
[pdierckx/GloPaSaSe-releases](https://github.com/pdierckx/GloPaSaSe-releases/releases/latest).
The setup installs for your user only (no administrator rights) and asks where to keep your
data. Installed copies check for new versions themselves (Settings → Updates).

**Needed:** Windows 10 or 11 and the 64-bit [VLC media player](https://www.videolan.org/vlc/)
in its standard folder. The setup warns when VLC is missing.

On the first start a welcome page asks for your provider's login and the countries you want,
then builds your playlists (about 5 minutes).

## Features

**Watching**
- Live TV, Radio, Movies and Series, each with categories and a searchable list; movies and
  series as poster grids with details, cast, plot and a trailer link.
- One search box on the start screen for channels, stations, movies and series together.
- Zapping with Page Up/Down or Ctrl+↑/↓, Backspace for the previous channel, and typing a
  favourite's number, like a TV remote.
- Continue watching: movies and episodes resume where you stopped, the next episode is offered
  when one ends, and watched items are marked ✓.
- Favourites for live channels and stations, in your own order; My list for movies and series.
- Preferred audio and subtitle language, subtitle size, and playback controls over the video, with audio and subtitle track menus.
- Automatic reconnect when a live stream drops.
- Even volume across channels: loud channels are turned down and quiet ones up, per channel.
- A sleep timer that stops playback after a set time or at the end of the programme or movie.

**Programme guide**
- Now/Next in the bottom bar, a guide page and a timeline.
- Combines the provider's own guide with online guides (iptv-epg.org and open-epg.com) to
  cover as many channels as possible.
- Catch-up TV: watch programmes that already aired on channels with an archive.
- Search the guide by title across all channels, and get a reminder (with a button to switch
  to the channel) 5 minutes before a programme starts.

**Recording and downloads**
- Record the playing channel in the background, schedule recordings, record a programme from
  the guide, or record every episode of a series.
- Recordings continue after a dropped stream and run while the window is closed to the tray.
- Download movies and episodes to watch offline, with pause/resume, night-only downloading
  and the next episode fetched automatically.
- A library of recordings and downloads to play, rename or delete.

**Sharing and remote control**
- Share what plays to an iPad or another device on your network (VLC for iOS), switching
  channels without reconnecting.
- A remote-control web page for your phone: play/pause, seek, volume, channels, favourites,
  search and continue watching.

**Comfort and care**
- Hide channels and categories you never watch.
- Parental lock: a PIN for chosen categories.
- Backup and restore of favourites, lists, watch history, schedules and settings in one file.
- Interface in English, German, Spanish and Dutch; four colour themes; a built-in manual
  (F1 opens the section for what is on screen).
- Runs in the tray, and can start with Windows, so scheduled recordings happen without the
  window open.
- A radio station keeps playing when the window is closed to the tray, with play/stop and
  your favourite stations in the tray menu.

## Your data and privacy

- The provider login is kept in Windows Credential Manager, not in a file.
- Personal data (favourites, history, schedules, settings, recordings, downloads) stays in the
  data folder you chose. Nothing is sent anywhere except requests to your provider, the guide
  sites and GitHub's release check.
- The error log (`Logs\errors.log`) masks the login, so it can be shared when reporting a
  problem.
- The playlists your provider sends contain your login in every stream address (that is how
  Xtream Codes works); the player never shows or logs them.

## Running from source

Requires 64-bit Python 3 (developed and tested with 3.14) and 64-bit VLC.

```powershell
pip install -r requirements.txt
python IPTV_Player.py
```

Run it from the folder that holds the data files: playlists, guide copies and settings are
read from the current folder. The first start asks for your provider login and countries (or
use Settings → Provider login); the playlists for those countries are then downloaded and split into `Live.m3u`,
`Movies.m3u` and `Series.m3u`, and refreshed automatically.

`python IPTV_Player.py --background` starts straight into the tray.

## Tests

```powershell
python -m unittest
```

The tests cover the fiddly pure logic (playlist parsing, guide matching, schedules, downloads,
the remote control, backups, the parental lock and more). They run in about a second, use
temporary folders and need no network.

## Building the Windows program

```powershell
pip install pyinstaller
winget install JRSoftware.InnoSetup
python build_exe.py
```

This builds `build\dist\GloPaSaSe\GloPaSaSe.exe` and the setup
`build\GloPaSaSe-Setup-<version>.exe`. `python publish_release.py` publishes that setup as a
release of the public releases repository, which installed copies check for updates.

## Project layout

| Part | Files |
|---|---|
| Main window | `IPTV_Player.py`, built from mixins: `player_playback.py`, `player_browse.py`, `player_epg.py`, `player_scheduler.py`, `player_settings.py`, `player_share.py` |
| Start screen | `iptv_frontend.py` |
| Playlists and search | `playlist_updater.py`, `m3u.py`, `global_search.py`, `radio.py`, `series_catalog.py` |
| Programme guide and catch-up | `epg.py`, `catchup.py` |
| Recording and downloads | `recording_scheduler.py`, `series_recordings.py`, `downloads.py`, `recordings_view.py` |
| Sharing and remote | `stream_share.py`, `remote_control.py` |
| Settings and state | `track_prefs.py`, `channel_prefs.py`, `parental_lock.py`, `backup.py`, `watch_history.py`, `my_list.py`, `provider_login.py` |
| Interface | `pages.py`, `theme.py`, `i18n.py`, `help_content*.py`, `poster_grid.py`, `movie_view.py`, `series_view.py` |

`CLAUDE.md` describes the architecture in detail.

## Disclaimer

GloPaSaSe is a media player only. It does not provide, host or sell any channels, films,
series or other content, and it is not affiliated with any IPTV provider. You need your own
subscription from a provider, and you are responsible for making sure that subscription and
your use of it are legal where you live. Use it only with content you have the right to watch.

VLC is a trademark of VideoLAN; this project is not affiliated with VideoLAN.

## License

Released under the [MIT License](LICENSE): you may use, copy, change and share it freely,
as long as the copyright and license notice are kept. It comes "as is", without warranty of
any kind; the author is not liable for any damage or loss from its use.
