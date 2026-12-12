"""The manual shown on the Help page (help_page.py), per language.

Each language is a list of (topic, title, text) in the same order; the topic ids are shared,
so F1 can open the section that belongs to what is on screen. Text markup, one item per line:
    ## Heading
    - bullet
    Key :: what it does        (a row of a two-column table)
    other lines                (a paragraph; a blank line separates paragraphs)
English is in this module; German, Spanish and Dutch in help_content_de/es/nl.py.
"""

EN = [
    ("start", "Getting started", """
GloPaSaSe IPTV-Player plays the live channels, movies and series of your IPTV subscription. Everything happens in one window: the start screen, the player, and pages such as Settings or this help.

## The first time
- On the first start a welcome page asks for the login from your provider: the server, username and password, or the M3U link they gave you. Check and continue asks the provider whether it is right; it is then stored encrypted in Windows Credential Manager, for your Windows account only. The language buttons at the top switch the interface language.
- Next, tick the countries whose channels, movies and series you want (those of your language are ticked already) and click Build my playlists. Downloading and sorting takes about 5 minutes; the page shows the progress, and you can close it meanwhile. Later skips the welcome; it comes back at the next start. Settings → Provider login… and Choose countries… change both afterwards.
- After that the playlists update by themselves: live channels every week, movies and series every day.

## The start screen
- LIVE, MOVIES and SERIES open the player in that section.
- FAVORITES opens your favourite live channels, RECORDINGS your recorded programmes, DOWNLOADS your downloaded movies and episodes, SCHEDULING the recording schedule.
- The search box looks through live channels, movies and series at the same time. Type a few letters of a name; press ↓ to go into the results, Enter or a double-click to open one, Escape to go back.
- At the bottom: how long your subscription still runs, the version and the clock.
- Exit closes the window. If background mode is on (see Settings), the app keeps running in the tray so scheduled recordings still happen.

## Pages and the mini video
Settings, the programme guide, the scheduler, the downloads and this help open as pages over the player. ← Back or Escape closes a page. If a video is playing, it keeps playing in a small picture in the bottom-right corner; click it to close the pages and watch full size again.

🏠 Home (top left in the player) stops what is playing, remembers where a movie or episode was, and returns to the start screen.
"""),
    ("live", "Live TV", """
## Choosing a channel
On the left are the categories (All, Favorites, then the provider's groups), next to them the channels of the chosen category. Double-click a channel to play it. The search field above the lists filters the channels as you type.

## Zapping
Page Down / Page Up :: next / previous channel in the shown category
Ctrl+↓ / Ctrl+↑ :: the same, for keyboards without Page keys
Backspace :: back to the previous channel (press again to swap back)

When you zap quickly, the channel only starts once you stop pressing for a moment. A banner at the top left shows the channel number, name, and what is on now and next; it appears when a channel starts, and again when you click the video.

## Favorites
⭐ Favorite in the bottom bar adds the playing channel to Favorites, or removes it. Favorites is a category in the list and a tile on the start screen.

## Radio
📻 Radio (a tile on the start screen and a button in the top bar) lists the radio stations of your playlist, by category, like Live; Live then shows only TV channels. Zapping, favourites, recording, the guide and the remote work the same. Most stations send only sound: the video area then shows the station's logo and name. A station counts as radio when the provider marks it as radio, its category name contains RADIO, or its name contains RADIO, FM or QMUSIC.

Radio in the background: with Keep running in the tray on (Settings), a station that is playing when you close the window keeps playing. Right-click the tray icon for ⏹ Stop radio, ▶ Play radio (the last station) and Radio favourites (your favourite stations). 🏠 Home keeps a radio station playing: the start screen shows it with ⏹ Stop, and Exit or ✕ there hands it to the tray too. Opening the window continues the station there. With a subscription of one connection, a scheduled recording stops the radio, since it needs the connection; downloads wait while the radio plays.

## Channel management
Right-click a channel in Live or Radio, or a category, for these choices. Hidden items leave the lists, All and zapping; the search still finds them.
- Hide this channel, or hide its whole category.
- Add to or remove from your favorites.
- In Favorites: move a favourite up, down or to the top. The numbers before them are their place.
- Type a favourite's number (1, 2, 12…) to switch to it, like on a TV remote.
- Settings → Channel management → Show hidden items… lists everything hidden, with Show again.

## When a stream stops
If a live stream drops, the player reconnects by itself: it tries again after 2, 4, 8, 15 and 30 seconds, then every 30 seconds, with a countdown in the banner and the bottom bar. "✓ Reconnected" shows once the picture is back. Choosing another channel or Stop cancels it.

## Sleep timer
🌙 Sleep timer in ⋯ More stops playback after 15, 30, 45, 60, 90 or 120 minutes, or at the end of the programme (live, when the guide knows it) or of the movie or episode. A minute before, a message offers +15 minutes, Stop now or Turn off; the sound then fades out and the start screen returns (a movie's position is kept). The menu shows when it stops, and Turn off cancels it. The timer ends when the program closes.

## The bottom bar
- ⏹ Stop stops the video.
- 🎛 Controls opens a small panel with rewind, pause, forward and stop.
- ⭐ Favorite: favourite channel (live), or My list (movie or series).
- ⏺ Record records the channel now, in the background; the button then shows ⏹ Stop recording with the time, click it to stop.
- 📅 EPG shows the programme guide of the channel.
- ⛶ Fullscreen; Escape or a double-click on the video leaves it.
- ⋯ More: the graph guide, scheduling, recordings, downloads, subtitles, audio track, copy the stream address, and sharing to an iPad.

The text next to the buttons shows the playing channel and the picture size (for example 1920×1080 FHD). Settings → Bottom bar buttons chooses icons with text, icons only or text only.
"""),
    ("movies", "Movies and series", """
## Browsing
In Movies and Series the video area shows posters, 48 per page (◀ Prev / Next ▶). The categories on the left work as in Live; "My list" holds what you saved for later. Clicking a poster, or a name in the list, opens its page.

## A movie's page
- ▶ Play, or ▶ Continue (time) if you stopped halfway; ⟲ From the start plays it from the beginning.
- 🎬 Trailer opens the trailer on YouTube in your browser.
- ☆ Add to my list / ★ In my list.
- ✓ Mark as watched / Mark as unwatched.
- ⬇ Download keeps a copy on this PC (see Downloads).
The page also shows the year, genre, rating, duration, picture size, director, cast and story, fetched from your provider.

## A series' page
Choose a season with the buttons at the top, then click an episode to play it. If you stopped an episode halfway, you are asked to continue or start from the beginning. Right-click an episode to mark it (or the whole season) watched or unwatched, or to download it. ⬇ Download season downloads all episodes of the shown season.

## While watching
Click the video to show the playback bar: ⏪ 10 s back, ⏸ pause, 10 s ⏩ forward, fullscreen, 🔊 Audio and 💬 Subtitles (a menu of the video's tracks; greyed out when there is nothing to choose), and a progress bar you can drag. It hides after 4 seconds. ← and → also jump 10 seconds, the space bar pauses.

At the end of an episode a 10-second countdown offers the next one (also across seasons). Stop returns to the movie or series page.

## Continue watching
The start screen shows, under the tiles, the last movies and episodes you stopped halfway, newest first, with the time left and a progress bar; for a series only the latest episode. When an episode ended, the next one is offered there as "Next episode". Click a card to continue where you left off (its page opens underneath). ✕ or a right-click removes a card; the position is kept, and the item comes back when you watch it again.

## Watched marks
✓ means watched, ◐ started. They appear before names in the list, on posters (a green ✓ or a progress strip) and on episodes. A movie is remembered from 1 minute on; when less than 5% is left it counts as watched. Right-click a poster to change marks, My list or to download.
"""),
    ("guide", "Programme guide", """
## The guide of a channel
📅 EPG in the bottom bar shows what is on the playing (or selected) live channel today and the coming days, with the current programme marked.

## The graph guide
⋯ More → Graph EPG shows a timeline of many channels at once, with a line at the current time.

## Recording from the guide
Click a programme in either guide and choose ⏺ Record. The recording starts 2 minutes before and stops 5 minutes after the listed times, so a programme that starts a little early or ends late is complete. Scheduled programmes are marked ⏺ (or with a red outline in the graph). Click it again to cancel. A programme that is on now records from now on.

## Recording a series
Click a programme in the guide and choose ⏺⏺ Record all episodes: every broadcast with that title on that channel is recorded, now and in the future, as soon as the guide lists it (the guide looks about 2 to 3 days ahead and is refreshed every 6 hours). Episodes that follow each other become one recording. They are marked ⏺ in the guide, and the scheduler page lists the series as "All episodes" with its next broadcast. To stop, click an episode and choose ✕ Stop recording all episodes, or delete it in the scheduler. Like other scheduled recordings, this only works while the app runs (in the tray is enough).

## Catch-up TV (watch again)
About 450 channels (mainly UK, US, NL and BE) keep an archive of the last 1 to 3 days. In the guide of such a channel (📅 EPG) the past programmes are listed above today's, marked ▶. Click one and choose ▶ Watch: it plays like a movie, with pause, 10 s back/forward and the progress bar to jump through it. A programme that is on now can be watched from its start: click it and choose ⏮ Watch from the start. At the end of the programme, playback stops. Which channels have an archive is fetched from the provider once a day.

## Searching the guide
🔎 Search the guide (in ⋯ More, on a channel's guide page, or Ctrl+G) finds programmes by title on all your channels for the next days: type a few words, for example a sport or the name of a series. Programmes on now come first, then the rest by start time. On the start screen, the last line of the search results searches the guide for the same words.
- Double-click or right-click a programme for its menu: ▶ Watch (when it is on now), record it, record all episodes, or a reminder.
- Hidden and locked channels are left out. When several versions of a channel (HD, 4K…) carry the same programme, one is shown, a favourite first.

## Reminders
🔔 Remind me 5 minutes before it starts, in the menu of a programme still to come (in the guide or the guide search), gives a message 5 minutes before the programme starts, with ▶ Watch to switch to the channel. With the window closed to the tray it is a Windows notification instead. Programmes with a reminder show 🔔 in the guide and the search; 🔕 Cancel the reminder removes it.

## About the guide data
The guide combines several sources: your provider's own guide, an online guide, and the open-epg.com guides of your chosen countries (Belgium, the Netherlands, the UK and the US). The first two are downloaded when the app starts and refreshed every 6 hours; the open-epg guides are downloaded at most once a day and kept in the EPG folder of your data folder. Together they cover the normal TV channels of most countries; pay-per-view event channels, 24/7 movie loops and radio usually have no listings, so they show no programmes. Settings can point to another online guide file or address.
"""),
    ("recordings", "Recording and the recordings library", """
## Recording now
⏺ Record in the bottom bar records the playing live channel in the background, without a window, while you keep watching. The button turns into ⏹ Stop recording with the running time; click it to stop. You can switch to another channel or go back to the start screen meanwhile: the recording continues until you stop it (at the latest after 6 hours), also when the window is closed to the tray. Exiting the app stops it. If the stream drops, the recording restarts by itself, like a scheduled one. The programme on now (from the guide) names the file.

## Scheduling a recording
SCHEDULING on the start screen, or ⋯ More → Schedule recording:
- Channel: type a few letters and pick the channel from the list (▾ shows all).
- Date: click the field or 📅 for a calendar. Time: 24-hour clock, filled in with the next 5 minutes.
- Duration in minutes, and "Repeat daily" if you want it every day. Then click Add Schedule.
The list shows the planned recordings; "● recording" marks one that is running and "(passed)" one that is over. Double-click an entry, or select it and click Delete Selected, to delete it.

Scheduled recordings only happen while the app runs. Turn on background mode in Settings so the app stays in the tray after closing the window. If the stream drops during a recording, the recorder starts again by itself and joins the parts into one file.

## The recordings library
RECORDINGS on the start screen, or ⋯ More → Recordings, lists the recordings with programme, channel, date and size, plus the free disk space.
Enter or ▶ Play :: play the selected recording
F2 :: rename it (only the title; the channel and date stay)
Delete :: move it to the Recycle Bin
The files are in the Recordings folder of your data folder. A recording that is still being written cannot be renamed or deleted.
"""),
    ("downloads", "Downloads", """
## Downloading
Keep a copy of a movie or episode on this PC, to watch it without buffering, without internet or when the provider has a problem:
- Movie page: ⬇ Download.
- Series page: ⬇ Download season, or right-click an episode → Download episode / Download season / Download all episodes.
- Right-click a poster → Download.
Downloads run one at a time in the background, also on the start screen and in the tray. The button shows the progress; downloaded items get a ⬇ mark in the list, on the poster and on the episode.

## The Downloads page
DOWNLOADS on the start screen or ⋯ More → Downloads shows the queue with progress, speed and time left. ⏸ Pause / ▶ Resume and ✕ Cancel work per download; finished downloads have ▶ Play and 🗑 Delete (to the Recycle Bin). 📂 Open folder shows the files in Explorer.

## Download options
At the top of the Downloads page:
- Download the next episode automatically: when you finish an episode (watched to the end, or stopped during the end credits), the next one is downloaded, so it is ready to watch.
- Only download at night: downloads wait until 01:00 and stop at 07:00, then continue the next night.
- After watching a download: Keep it, Ask (after a downloaded movie or episode ends you are asked whether to delete it; with a next episode, 🗑 Delete and play next), or Delete it automatically (to the Recycle Bin).
The category Downloaded in Movies and Series lists what is on this PC, newest first, to watch without internet.

## Good to know
- An interrupted download (app closed, connection lost, paused) continues where it stopped.
- If your subscription allows only one connection at a time, a download waits while you watch something from the provider or while a scheduled recording runs, and continues afterwards. Watching a downloaded item does not use the connection.
- A download only starts when at least 1 GB stays free on the disk.
- Files go to Downloads\\Movies and Downloads\\Series\\<series> in your data folder. A downloaded item plays from that file; where you stopped and the watched marks work as usual.
- Check your provider's terms: some do not allow downloading.
"""),
    ("ipad", "Watching on an iPad or other device", """
## Sharing the video
⋯ More → Share to iPad / device sends what plays on the PC to a device in your home network. The share page shows the address and a QR code.
- On the iPad, install VLC for iOS. Scan the QR code with the camera, or in VLC choose Network → Open Network Stream and type the address.
- Sharing stays on when you change channels; the iPad follows within a few seconds.
- The provider sees one connection, and your login stays on the PC.
- The first time, Windows asks whether Python / GloPaSaSe may accept connections: allow it for private networks.
Starting or stopping sharing restarts the video briefly; a movie continues where it was.

## The remote control
While sharing, the page also shows a second address and QR code: a remote control that opens in Safari on the iPad. It has play/pause, 10 seconds back and forward, a progress bar, the PC's volume and mute, and for live TV channel up/down, the previous channel and your favourites. Save it as a bookmark; the address stays the same.
Its search box searches live channels, movies and series at once: tap a result and it starts on the PC (a movie where you left off, a series with the episode you were watching or the next one). Under it, Continue watching lists what you stopped halfway, to pick up with one tap.

## If the iPad shows "Playback Failed!"
iOS has to allow VLC to use the local network: on the iPad open Settings → Privacy & Security → Local Network and switch VLC on. Also check that the iPad and the PC are on the same network.
"""),
    ("settings", "Settings", """
## Provider and playlists
- Provider login…: the server, username and password, or the M3U link. A changed login rebuilds the playlists.
- The subscription line shows until when your subscription runs.
- Playlist and EPG: a playlist or guide address or file of your own; Load Playlist & EPG Now loads them.
- Buffering: how much the player buffers (in milliseconds). Lower gives less delay; raise it if streams stutter. 800 is recommended.
- Countries in the playlists → Choose countries…: which countries' channels, movies and series are in the lists.

## Audio and subtitles
- Preferred audio language (default English): the audio track in that language plays when the video has one; "As the stream sends it" leaves the choice to the stream.
- Subtitles (default English): subtitles in that language are shown when the video has them; Off shows none.
- Subtitle size: Extra small, Small, Normal, Large or Extra large. Changing it reopens the window (a playing video stops; its position is kept, so ▶ Continue picks it up). It applies to subtitles sent as text, as in most movies and series; subtitles sent as pictures, as on some live channels, keep their size.
- Show subtitles only when the audio is in another language: no English subtitles on an English movie, but still on a film in another language.
- Even out the volume between channels (on by default): loud channels are turned down and quiet ones a little up, so switching doesn't startle you. The player measures each channel while it plays (the first seconds of a new channel adjust quickly), changes slowly afterwards so a quiet scene isn't pumped up, and remembers each live channel's level for next time. Your volume setting stays the same; it applies at once.
Most movies and series name the language of their tracks; live channels rarely do. A track without a language name plays as the stream sends it. The choice applies from the next video you start; ⋯ More → Audio track and Subtitles still switch by hand.

## Appearance
- Bottom bar buttons: icons with text, icons only, or text only.
- Language: English, Deutsch, Español, Nederlands.
- Theme: Dark, Light, Midnight (true black) or Cinema (warm brown).
Changing the language or the theme reopens the window with Settings open.

## Background
- Keep running in the tray after closing: closing the window leaves the app in the tray (bottom right of the taskbar), so scheduled recordings and downloads continue. The tray icon's menu has Open, the radio (see Radio), Recordings folder and Exit.
- Start with Windows: starts the app in the tray when you log on (this turns on the tray too).

## Parental lock
Settings → Parental lock → Set PIN… (4 to 8 digits), then Choose categories… and tick the Live, Movies and Series categories that need the PIN. Their categories get 🔒 in the list; their channels, movies and series no longer appear in All, Favorites, My list, the search, Continue watching or on the remote, and opening or playing one asks the PIN.
One correct PIN unlocks everything (🔓) until you go 🏠 Home or close the program. After five wrong tries you wait 30 seconds. Changing the categories or the PIN, or Turn off, also needs the PIN. Recordings already made are not locked.

## Backup and restore
Settings → Backup and restore → Save backup… writes your Live favourites, My list, watch history, scheduled and series recordings, chosen countries and settings to one file (GloPaSaSe-backup-<date>.json; Documents by default). Keep it on a USB stick or in the cloud.
On a new PC or after a reinstall: install GloPaSaSe, enter the provider login, then Restore backup… and choose the file. It replaces that data, after saving what was there in the folder Backups, and reopens the program. If the countries differ, the playlists are downloaded again (about 5 minutes).
The provider login is not in the backup, and neither are stream addresses (they contain the login), downloads or recordings.

## Updates
Once a day the program checks on GitHub whether a newer version exists. If so, the start screen shows "⬆ Version x available" at the bottom; click it to see what is new and choose Install now (the setup is downloaded and started; it closes the program and keeps your data), Later, or Skip this version. Settings → Updates has the switch for the daily check and Check now.

## Error log
📄 Error log opens the folder with errors.log. It is empty when nothing went wrong. Your login is masked in it, so you can send it to someone who helps you.
"""),
    ("keys", "Keyboard and mouse", """
## Playback
Space :: pause / play
← / → :: 10 seconds back / forward (movies and episodes)
↑ / ↓ :: volume up / down
Escape :: close the top page or question; leave fullscreen
F1 :: this help, at the section for what is on screen
Ctrl+G :: search the programme guide

## Live TV
Page Down / Page Up :: next / previous channel
Ctrl+↓ / Ctrl+↑ :: next / previous channel
Backspace :: previous channel

## Mouse
Click on live video :: show the channel banner
Click on a movie or episode :: show the playback bar
Double-click on the video :: fullscreen on / off
Click on the mini video :: close the pages, back to full size
Right-click a poster or episode :: marks, My list, download

## Lists and pages
Double-click a live channel :: play it
Click a movie or series :: open its page
Enter :: answer the highlighted choice of a question; play the selected recording
F2 / Delete :: rename / delete a recording (recordings library)
"""),
    ("trouble", "Troubleshooting", """
## A channel does not start or keeps stopping
The player reconnects by itself. If it keeps failing, the channel may be offline at the provider: try another one. Raising Buffering in Settings helps against stutter.

## No channels, movies or series
Check Provider login in Settings and that at least one country is chosen. Building the playlists after a change takes about 5 minutes.

## No programme guide for a channel
The guide covers the normal TV channels; pay-per-view events, 24/7 channels and radio usually have no listings. That is not a fault.

## "Playback Failed!" on the iPad
Switch on Local Network for VLC on the iPad (Settings → Privacy & Security → Local Network), and allow the program in the Windows firewall question.

## A scheduled recording did not happen
The app has to run at that time: turn on "Keep running in the tray" in Settings. Check the planned time in the scheduler (24-hour clock).

## VLC
The player needs VLC media player (64-bit) installed from videolan.org.

## Something else
Settings → 📄 Error log shows what went wrong; the login in it is masked.
"""),
]

TOPICS = [topic for topic, _, _ in EN]


def sections(language):
    """[(topic, title, text)] in `language` ("en", "de", "es", "nl"); English when missing."""
    if language == "de":
        from help_content_de import DE as text
    elif language == "es":
        from help_content_es import ES as text
    elif language == "nl":
        from help_content_nl import NL as text
    else:
        return EN
    return text


def parse(text):
    """Markup -> [(kind, content)]: ("heading", str), ("bullet", str), ("row", (key, what)),
    ("para", str)."""
    items, paragraph = [], []

    def flush():
        if paragraph:
            items.append(("para", " ".join(paragraph)))
            paragraph.clear()
    for raw in text.strip().splitlines():
        line = raw.strip()
        if not line:
            flush()
        elif line.startswith("## "):
            flush()
            items.append(("heading", line[3:]))
        elif line.startswith("- "):
            flush()
            items.append(("bullet", line[2:]))
        elif " :: " in line:
            flush()
            key, what = line.split(" :: ", 1)
            items.append(("row", (key, what)))
        else:
            paragraph.append(line)
    flush()
    return items
