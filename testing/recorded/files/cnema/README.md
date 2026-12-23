# Savefile

*Some saves you never overwrite.*

The late nights, the lost runs, the one clutch nobody believes. Savefile quietly records while you play,
keeps the moments you shared with your friends in a library on your own machine, and makes them easy to trim,
caption and send to the group chat. No account, no cloud. Built on the VLC engine.

Savefile was called **Cnema** up to v0.22. The repository, the release mirror and the app file
(`Cnema.app`, `Cnema.exe`) keep the old name for now so existing installs keep updating themselves.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/savefile-hero-dark.png">
  <img alt="Savefile: Mochi the blob next to the Savefile library, with smart search, best moments, friends and Wrapped" src="docs/savefile-hero-light.png">
</picture>

## Download

Get the latest build from **[Savefile releases](https://github.com/TheRoben-Dev/Cnema-releases/releases/latest)**
(macOS Apple Silicon and Intel, Windows, Linux). Everything is bundled: the .NET runtime, libVLC and ffmpeg.
Savefile updates itself after that.

**First launch:** the builds aren't signed.

- **macOS:** right-click Cnema.app and choose **Open** (or run `xattr -dr com.apple.quarantine /Applications/Cnema.app`).
- **Windows:** run `Savefile-…-windows-x64-setup.exe` and choose to install for just you (no administrator needed) or for everyone on the PC (Program Files). It adds Start menu and desktop shortcuts and an entry in Apps to uninstall it. The setup isn't signed, so if SmartScreen shows "Windows protected your PC", click **More info**, then **Run anyway**. The `windows-x64.zip` is the portable version: unzip it anywhere (a USB stick works) and run `Cnema.exe`.
- **Linux:** install libVLC from your distro first, e.g. `sudo apt install libvlc5 vlc-plugin-base`. See
  [Linux](#linux) below for clipping on Wayland and in Steam Game Mode.

## Features

- **Memories:** a "Worth a rewatch" row of old favourites and clips with friends, an "On this day" card,
  "Who was there" tags that search finds with `@name` (with a Friends list in the sidebar and "Playing with"
  to tag everyone on every save), Year in clips (a look back on a year, with a montage of it and a picture to share), Savefile Wrapped (a 5–10 minute video of your year cut to the beat of your own songs, with animated chapters about your games, your people and your best laughs, plus a shorter cut with any friend; Mochi hands it over as a present in November and December), Play all (a
  slideshow of any view in the Quick player), and small
  milestones as your saves add up. Mochi, Savefile's blob mascot, presents Worth a rewatch with a line about your clips, reacts to your saves, dresses up for December and helps out with backups and problems (every behaviour can be switched off).
- **Library:** one library folder (or several, if you like), merging scattered folders into one, thumbnails with hover scrub, search (names, `#tags`, `@friends`, years, months),
  filters, tags, favourites, collections, bulk select, duplicate finder and stats.
- **Backup to your own server:** favourites or every video, with their tags, friends and notes, to a folder
  on any computer you can SSH into (SFTP, key or password) or to an S3-compatible server (Garage, SeaweedFS,
  MinIO), and restore on a new computer. Off by default; nothing leaves your network.
- **Smart, on your computer:** best moments found by sound and picture (a sparkle on the ones that stand out,
  and they lead Worth a rewatch, montages and Year in clips), smart titles from game, friends and date, and
  Smart rename for the whole library, thumbnails from a lively frame and trim suggestions for dead air at the
  start or end. No account, no cloud, nothing downloaded. Every smart setting says what it
  costs (CPU, memory, download, time for your library) before you switch it on.
- **Voice search and captions:** what's said in your videos is written down on your computer, so you can
  search for it, watch with captions, and turn it into captions for an export (optional 57 MB speech model).
- **Visual search and similar videos:** search for what's on screen ("snow", "a car"), see Videos like this one,
  and let Clean up spot copies saved twice (optional 169 MB visual model; runs on your computer).
- **Laughter and hype:** the videos where everyone lost it come first in Worth a rewatch, and search finds
  "laughing" or "hype" (optional 15 MB sound model).
- **Text on screen:** reads kill feeds, scoreboards and banners, so search finds a name from the kill feed, titles say
  "Victory Royale" or "Ace", and a clip with no game gets one when the HUD gives it away (optional 10 MB text reader).
- **Friend picks:** pick a friend above Worth a rewatch for the best of your clips together, presented by Mochi.
- **Who's talking:** tells your friends' voices apart and fills in Who was there. Mochi learns the voices in
  "Who's that?", a short listening game (optional 26 MB voice model; needs Voice search).
- **Quick player:** videos open in a large player shaped to the video, with a gold favourite star that glimmers (F); **Edit** takes you to the full editor.
- **Editor:** a tool rail with Trim, Captions, Speed, Sound, Brand and Export. Lossless or frame-accurate trims,
  multi-part export, captions, slow-mo with ramps, loudness and voice tools (including noise removal), watermark and intro/outro,
  and a background export queue. Optionally remembers your edits per video until you start over.
- **Share:** one-click presets for Discord (10 / 50 MB), vertical 9:16 (smart crop follows the action) and GIF.
- **Clipping:** a rolling replay buffer with GPU encoding (H.264, HEVC, AV1). Several hotkeys with their own
  clip lengths, webcam overlay, session recording with bookmarks, separate game and mic tracks,
  per-game profiles and storage limits. Works on X11, Wayland (KDE Plasma 6) and in Steam Game Mode (gamescope)
  on Linux.
- **Make it yours:** everything optional can be switched off under **Settings, Features**. Dark and light mode,
  rebindable shortcuts (press **?**), accessibility options, portable mode and settings backup.
- **Languages:** English and Swedish, following the system language by default. Translations are flat JSON
  files in `src/Cnema/Assets/Lang/` (`"English": "translation"`); `scripts/check-translations.py` lists gaps.

See [CHANGELOG.md](CHANGELOG.md) for what's new in each version.

## Linux

| | Needed for |
| --- | --- |
| `libvlc` + base plugins (`libvlc5 vlc-plugin-base` on Debian/Ubuntu, `vlc` on Arch) | playing videos |
| `ffmpeg` (the tarball brings one; clipping on X11 needs one with `x11grab` and `pulse`, like your distribution's) | thumbnails, exports, clipping on X11 |
| `gpu-screen-recorder` | clipping on **Wayland** and in **Steam Game Mode** (gamescope) |
| `pactl` (`pipewire-pulse` or PulseAudio) | listing sound devices in Settings |

**How clips are recorded.** On X11, ffmpeg records the screen (`x11grab`). On Wayland and under gamescope that would
record a black picture, so Savefile drives [gpu-screen-recorder](https://git.dec05eba.com/gpu-screen-recorder/about/)
instead, which encodes on the graphics card (NVIDIA, AMD and Intel). On KDE Plasma the desktop asks once which
screen to share and Savefile remembers it; in Steam Game Mode the monitor is recorded directly with no dialog.
Settings › Clipping › Capture shows which one is in use and why, and can force either. If gpu-screen-recorder is
missing, Savefile says so (install the `gpu-screen-recorder` package) instead of recording black. Nothing is
downloaded and nothing runs as root: gpu-screen-recorder runs as Savefile's child process only while clipping is on.

With gpu-screen-recorder some things work a little differently: the replay buffer lives in memory, a saved clip is
cut from it at the nearest keyframe (up to 2 seconds longer than asked), sessions need gpu-screen-recorder 5 or newer,
and the webcam overlay needs a version with camera support (Settings says when it's off).

**Hotkeys on Wayland.** Apps can't catch keys on Wayland while a game has focus. Savefile asks the desktop for the
shortcut through the GlobalShortcuts portal (Plasma 6 asks you to confirm it once). Where there's no such portal,
bind these commands in your system's keyboard settings; they reach the running copy, even in the tray:

```
savefile --save-clip        savefile --toggle-session
savefile --bookmark         savefile --toggle-clipping
```

**Notifications.** "Clip saved", "Session saved" and "Clipping can't run" go to the desktop's notification centre
(org.freedesktop.Notifications) under Savefile's name and icon, with buttons: **Open** plays the clip in Savefile,
**Trim** opens it in the editor and **Show in folder** opens the file manager with the clip selected (Dolphin and
others through org.freedesktop.FileManager1, otherwise the folder opens). Settings › Clipping › "Notify me when a clip is
saved" switches them off. In Steam Game Mode there's usually no notification centre; the message then shows in Savefile only,
as before.

**Status for panels and scripts.** `savefile status --json` asks the running copy how it's doing, in well under a
second, without opening a window:

```json
{ "running": true, "clipping": true, "bufferSeconds": 30,
  "session": { "active": false, "startedAt": null, "bookmarks": 0 },
  "backend": "gpu-screen-recorder",
  "lastClip": { "path": "/home/you/Videos/Savefile/Clip 2026-11-30 18-02-11.mp4", "at": "2026-11-30T17:02:11Z", "seconds": 30 } }
```

With no copy running it prints `{"running":false}` (exit code 0). Times are UTC; `lastClip` is the last clip saved
since Savefile started, or null. `savefile status` without `--json` prints the same for people.

**Opening videos.** `savefile clip.mp4` plays a video in the running copy (or starts Savefile with it), and
`savefile --edit clip.mp4` opens it in the editor. The menu entry lists Savefile under "Open with" for MP4, MKV and
WebM videos; it never makes itself the default player.

**Packages.** The tarball has a `savefile` launcher, a `.desktop` file, an icon and AppStream metadata
([packaging/linux](packaging/linux/README.md)). A distribution package marks itself with
`/usr/share/savefile/packaged` (or `SAVEFILE_PACKAGED=1`): Savefile then leaves updates to the package manager.

## A look around

**Quick player:** videos open over the library, with who was there and a gold favourite star.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screens/quick-player-dark.png">
  <img alt="The Quick player playing a clip over the library" src="docs/screens/quick-player-light.png">
</picture>

**Editor:** trim, captions, speed, zoom, blur, sound, branding and export, one tool rail.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screens/editor-dark.png">
  <img alt="The editor with a selection and a caption" src="docs/screens/editor-light.png">
</picture>

**Share:** one click to fit Discord, go vertical for Shorts and TikTok, or make a GIF.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screens/share-dark.png">
  <img alt="The editor's Export and share page with Discord, vertical and GIF presets" src="docs/screens/share-light.png">
</picture>

**Friends:** every clip with someone, a montage of your best moments together and a Wrapped of just the two of you.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screens/friend-dark.png">
  <img alt="A friend's page with Play all, Make a montage and Wrapped with Elin" src="docs/screens/friend-light.png">
</picture>

**Year in clips:** a look back at the year, with a montage and a picture to share.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screens/recap-dark.png">
  <img alt="Year in clips: moments kept, month by month, who was there and what you played" src="docs/screens/recap-light.png">
</picture>

## Build from source

Needs the .NET 8+ SDK and ffmpeg on your PATH. libVLC comes from NuGet on macOS and Windows.

```sh
dotnet run --project src/Cnema
```

`scripts/bundle-macos.sh` builds a real `Cnema.app` in `dist/`. Releases are built by the **Release**
GitHub Actions workflow.

## License

MIT. Release builds bundle libVLC (LGPL) and ffmpeg (GPL); see [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
