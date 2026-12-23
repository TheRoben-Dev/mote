# Lightcone for Android TV / Google TV

Lightcone on a Google TV (Chromecast with Google TV, Google TV Streamer, Onn, Nvidia Shield, Sony, TCL,
Hisense, Philips…) or an Android TV box. It connects to your **Lightcone Server** and plays films with
the TV's own video player, so most files play as they are, with no conversion on the server.

You need: a Lightcone Server on your network, and the TV on the same network (Wi-Fi or cable).

---

## Install (about 5 minutes, once)

Google TV only installs apps from the Play Store unless you allow it. You do this once; after that
Lightcone updates itself.

### 1. Turn on developer options

1. On the TV, open **Settings** (the gear, top right) → **System** → **About**.
2. Scroll down to **Android TV OS build** (on some TVs just **Build**).
3. Press **OK** on it **7 times**. A message says *"You are now a developer"*.

### 2. Install the Downloader app

1. Go back to the home screen and open **Apps** → search for **Downloader** (by AFTVnews, orange icon).
2. Install it and open it. Say **Allow** when it asks for access to files.

### 3. Let Downloader install apps

1. **Settings** → **Apps** → **Security & restrictions** → **Unknown sources**.
2. Turn on **Downloader**.

(On some TVs it's **Settings → Device preferences → Security & restrictions → Unknown sources**.)

### 4. Download Lightcone

1. In Downloader, select the address box and type:

   ```
   github.com/TheRoben-Dev/Lightcone/releases/download/androidtv-install/lightcone-androidtv.apk
   ```

2. Press **Go**. When the download finishes, press **Install**, then **Open**.
3. Downloader offers to delete the file afterwards: say **Delete**, it isn't needed any more.

Lightcone now has its own tile in **Apps** (and you can move it to the favourites row: hold **OK** on it).

### 5. Connect to your server

Lightcone looks for the server by itself. When it shows up, press **OK**.
If it doesn't find it, choose **Type an address** and type the server's address, for example
`192.168.0.111` (the server's IP; Lightcone adds the port). Then sign in or enter a pairing code, as on
any other device.

---

## Using it

| Remote | What it does |
| --- | --- |
| D-pad | Move around |
| OK | Select · **hold OK** on a poster for its menu (watched, watchlist…) |
| Back | Close a menu, go back, then to the sidebar, then leave Lightcone |
| ⏯ | Play / pause (on the keyboard: done) |
| ⏪ ⏩ | Jump a minute back / forward while playing |
| Channel up / down | Switch between Home, Movies, Shows… |

While a film plays: **left / right** skip back 10 s / forward 30 s, **OK** pauses and shows the controls,
**down** shows the controls (Audio, Subtitles, Fill), **Back** hides them and then closes the film.

A game controller works too: A = OK, B = Back, X deletes and Y adds a space on Lightcone's keyboard,
LB / RB switch tabs.

Text fields open Lightcone's own keyboard. The number keys on the remote type straight into it.

## Updates

Lightcone checks for a new version each time it starts. When there is one, a card offers
**Update now**. The first time, Android asks you to allow Lightcone to install apps (turn it on, then
press Back); after that each update is one **Install** press.

**Settings → TV app** shows the version, checks for updates, and has the **Test builds** switch for
early versions.

## Away from home: Tailscale

The safest way to reach your server from somewhere else (a holiday home, a friend's TV) is
[Tailscale](https://tailscale.com): nothing is opened on your router.

1. Install Tailscale on the server (once): `curl -fsSL https://tailscale.com/install.sh | sh`, then
   `sudo tailscale up` and `sudo tailscale serve --bg 8650`. Note the address it prints, like
   `https://lumen.tail1234.ts.net`.
2. On the TV, install **Tailscale** from the Play Store and sign in with the same account (or one the
   server owner shares the server with).
3. In Lightcone: **Settings → TV app → Change server → Type an address**, and type the Tailscale address.

Films away from home use the *Quality away* setting (Settings → Playback), so slow connections still work.

## What plays without conversion

The app tells the server what the TV decodes: H.264 always; HEVC, AV1 and Dolby Vision when the TV has
hardware decoders; HDR10 on HDR TVs; MKV, MP4 and WebM files with any number of audio and subtitle
tracks; AAC, FLAC, Opus always; AC3, E-AC3, DTS and TrueHD when the TV or the soundbar / receiver
behind it takes them. Anything else is converted by the server as before.

## Troubleshooting

- **"No server found"**: check the TV and the server are on the same network (guest Wi-Fi often isn't),
  then type the address. On the server, `lightcone-server status` shows its address.
- **"Can't reach your server"** after it worked: the server is off or changed address. Start it, or
  pick it again on the connect screen.
- **Update says "Allow Lightcone to install apps"**: Settings → Apps → Security & restrictions →
  Unknown sources → turn on **Lightcone**.
- **No sound on some films**: Settings → Display & Sound → Audio → set *Digital output* / *Surround
  sound* to **Auto**, so the TV only passes through formats your speakers take.

---

## For developers

- `androidtv/` is a standalone Gradle project (Kotlin, AGP 8.7, Media3 1.5, minSdk 24). It never
  touches the desktop app's source or releases.
- The UI is Lightcone Server's own web app in TV mode (`server/app/src/lib/tv/`, shared with the Tizen
  app). `lib/tv/android.ts` builds `window.LightconeShell` from the `LightconeAndroid` bridge
  (`Bridge.kt`). The native player sits under the transparent WebView.
- Version: `androidtv/VERSION`. Pushing a version with no release publishes `androidtv-v<version>`
  (`-test.N` = pre-release) through `.github/workflows/androidtv.yml`, plus the rolling
  `androidtv-install` release. Release notes: `androidtv/notes/<version>.md`.
- Signing: repository secrets `ANDROIDTV_KEYSTORE` (base64 of the .jks) and
  `ANDROIDTV_KEYSTORE_PASSWORD`, alias `lightcone`. Keep a backup of the keystore: an installed app only
  takes updates signed with the same key.
- Try the TV UI in a browser: open the server with `?tv=androidtv` (`?tv=off` to leave TV mode).
