# Spotify Panel

Spotify in Quick Access, the way the PS5 does it. Your handheld becomes a Spotify Connect speaker
that keeps playing while you game, and the Quick Access panel shows what's playing and controls it.
Unofficial, and it needs Spotify Premium.

Drawn in the Nightgrid **Dossier** language: ink and paper, 1px hairlines with "+" crosshairs, no
glow, mono data, a serif track title, and Signal red only for the on-air dot and a liked track.
It reads the `--ng-*` skin contract, so the Dossier theme (or any other) skins it like every other plugin.

## Setup (once)

The panel walks you through three steps:

1. **Your Soloist key.** Audio comes from Spotify Soloist, Spotify's own headless player. It needs
   a free key from your Spotify developer account: scan the QR code (developer.spotify.com/dashboard/soloist),
   sign in with your Premium account, create the key, and enter it in the panel. Typing it with the
   Steam keyboard is slow, so you can also save it as
   `~/homebrew/settings/Spotify Panel/soloist.key` and press *Load from file*.
2. **Get Spotify's player.** Press *Download from Spotify*. Spotify doesn't allow Soloist to be
   bundled, so the plugin downloads the official build from soloist-builds.spotifycdn.com onto the
   handheld. Builds expire after 90 days; the plugin checks for a new one twice a day and swaps it
   in while nothing plays (and right away if a build expires).
3. **Pick it in Spotify.** On your phone, on the same Wi-Fi, open Spotify's device list and pick the
   handheld. That pairs it for good.

Then, in the Library section, **Link with phone** (a QR code for spotify.com/pair) to show your
Liked Songs, playlists, albums and artists.

## What's in the panel

- **Now playing**: cover, title, artist, album, progress, shuffle, previous, play/pause, next,
  repeat (off, all, one), add to or remove from Liked Songs, and a volume slider for Spotify alone.
- **Standing by**: when music plays on your phone or PC instead, it shows that, with **Play it here**.
- **Playlists** (Liked Songs first), **Albums** and **Artists**. Press A to play. *Shuffle when
  starting* starts on a random track.
- **Devices**: your Spotify Connect devices. Pick one to move playback there.
- **Settings**: receiver on/off, start with Game Mode, track pop-ups while Quick Access is closed,
  pause before sleep, colour cover art (Dossier mono by default), speaker name, change key,
  re-download player, sign out. Audio quality (up to lossless) is picked in Spotify's device menu.

## How it works

- **Soloist** (Spotify's player) runs as your user from `~/homebrew/data/Spotify Panel/soloist`,
  with its data in `~/homebrew/settings/Spotify Panel/soloist` and a 300 MB cache. The plugin
  controls it over its local WebSocket API on 127.0.0.1 and follows its events, so nothing polls.
- **go-librespot** 0.10.7 (bundled, GPL-3.0, see THIRD_PARTY.md) provides what Soloist has no API
  for: library lists, Liked Songs and the device list. It registers as an observer (not offered as
  a speaker), never plays audio, and only runs while the panel is open plus three minutes.
  (It was the player in 0.1.x, but Spotify refuses its audio keys on newer accounts.)

## Files

- Key: `~/homebrew/settings/Spotify Panel/soloist.key` (0600)
- Settings: `~/homebrew/settings/Spotify Panel/prefs.json`
- Logs: `~/homebrew/logs/Spotify Panel/soloist.log` and `librespot.log` (rotated at 512 KB)

## Troubleshooting

- **The handheld isn't in Spotify's device list**: the phone must be on the same network (not a
  guest network or client-isolated Wi-Fi). If the firewall blocks discovery:
  `sudo firewall-cmd --permanent --add-service=mdns && sudo firewall-cmd --reload`.
- **Key errors**: check `soloist.log`. The key must come from a Premium account.
- **No sound**: Soloist plays through PipeWire's default output, like the rest of Game Mode.

## Build

```
pnpm install --frozen-lockfile && pnpm build && ./package.sh   # out/Spotify-Panel.zip
python3 -m unittest discover -s tests -v                       # backend tests (fake Soloist + fake go-librespot)
```

Spotify and Soloist are trademarks of Spotify AB. This plugin is not made, endorsed or supported by Spotify.
