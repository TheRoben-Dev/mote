# Dynamic Isle

A friendly, customizable Dynamic Island for the Mac notch. Hover the notch and it opens into a small
dashboard; while something is happening (music playing, a timer running, the charger connecting) it shows
a live activity beside the notch. On Macs without a notch it appears as a pill at the top of the screen.

Requires **macOS 14 Sonoma or later**. Built with Swift, SwiftUI and AppKit as a Swift package, with no Xcode project.

## Features

- **Now Playing**: artwork, title, artist, progress with seeking, and playback controls for whatever is
  playing, from any app. In the collapsed island the artwork and an equalizer tinted with the artwork's colours sit beside
  the notch.
- **Shelf**: drag files onto the notch to park them, then drag them out to Finder or any app later. The shelf
  survives relaunches.
- **Battery**: the charge level in the header, plus alerts for charger connected or disconnected, low battery (20% and 10%)
  and fully charged.
- **Calendar**: today's next events with Join buttons for Zoom, Google Meet and Teams links, and a
  heads-up a few minutes before each one starts.
- **Timer**: quick presets and a custom duration. The countdown lives beside the notch and plays a sound when done, and
  a running timer survives relaunches.
- **Settings**: turn widgets on or off and reorder their pages, pick the display, size, corner radius,
  accent colour, outline and animation style, and tune hover delays, open on click, haptics and full-screen hiding.

## Build and run

```sh
scripts/build-mediaremote-adapter.sh   # once: builds the Now Playing helper (needs Xcode command line tools)
scripts/bundle.sh                       # debug build -> build/DynamicIsle.app
open build/DynamicIsle.app
```

Use `scripts/bundle.sh release` for an optimized build. Open Settings from the menu bar icon, with ⌘, or with the gear
in the expanded island, and quit from the menu bar icon.

Since macOS 15.4 only entitled processes may read system-wide Now Playing information, so Now Playing goes through the
vendored [mediaremote-adapter](Vendor/mediaremote-adapter), which runs inside `/usr/bin/perl`. `bundle.sh` copies the
adapter into the app when it has been built. Without it, Now Playing falls back to AppleScript, which covers Music and
Spotify only.

### Releases

```sh
scripts/release.sh 0.1.0    # release build, versioned and ad-hoc signed -> build/release/DynamicIsle-0.1.0.dmg
```

Releases are published as GitHub Releases on this repository. Builds are ad-hoc signed (no Developer ID yet), so
the first launch of a downloaded copy needs right-click › Open (or Privacy & Security › Open Anyway).
`scripts/make-icon.swift` regenerates `Resources/AppIcon.icns`.

### Permissions

- **Calendars**: asked the first time you open the Calendar page.
- **Automation** (Music or Spotify): only if the AppleScript fallback is in use.
- **Launch at login** needs the app in /Applications. A copy running from `build/` can't be registered.

### Debugging flags

Pass these after `open build/DynamicIsle.app --args`:

| Flag | Effect |
| --- | --- |
| `-debugStartExpanded YES` | Opens the island on launch; it collapses on the next mouse move |
| `-debugBatteryAlert pluggedIn\|unplugged\|low20\|low10\|full\|all` | Shows battery alerts |
| `-debugCalendarEvent YES` | Fakes today's events, one starting in a few minutes |
| `-debugTimer 10` | Starts a 10 second timer |
| `-debugOpenSettings general\|widgets\|appearance\|behavior\|about` | Opens Settings on that pane |
| `-debugSettingsAppearance light\|dark` | Forces the Settings window's appearance |
| `-debugLoginItem on\|off` | Registers or unregisters launch at login |

## Roadmap

- [x] Step 1: notch shell (panel over the notch, hover to expand, pill on non-notched displays)
- [x] Step 2: core widgets (Now Playing, Shelf, Battery, Calendar, Timer)
- [x] Step 3: customization (Settings window)
- [x] Step 4: polish and ship (app icon, menu bar polish, low idle CPU, versioned DMG releases)

## Credits

Now Playing uses [mediaremote-adapter](https://github.com/ungive/mediaremote-adapter) by Jonas van den Berg,
vendored under `Vendor/mediaremote-adapter` under the BSD 3-Clause License (see its `LICENSE`).
