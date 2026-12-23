# Screening

> [!IMPORTANT]
> **This app was made with AI.** Its code, sounds, icon and this README were written by Claude, Anthropic's AI model, working from one person's direction and feedback. A person chose what to build and judged the results, but did not write the code by hand. Read the [testing notes](#testing-status) before relying on it.

Screening is a menu bar screenshot app for macOS, built to feel like it came with the Mac. There is also a
[Linux version](linux/README.md) for KDE Plasma and other desktops, built to be a distribution's system screenshot tool. It captures a selection, a window or the entire screen, saves the result to a folder you choose and copies it to the clipboard, then lets you mark it up in a Liquid Glass editor.

## Features

### Capture

- **Selection, window or entire screen.** The screen freezes while you choose, so nothing changes under you.
- **Saved and copied automatically.** Every normal capture goes to your folder as a PNG and onto the clipboard.
- **Clipboard-only shortcut.** One shortcut only copies: no file, no editor, no preview.
- **Capture Text.** Select an area and its text is copied. Recognition runs on your Mac using Apple's Vision framework.
- **Self-timer.** A 5 second countdown from the menu bar, for capturing menus and hover states.
- **Recent screenshots.** Your last five, one click away in the menu.

### Look and feel

- **Selection box.** Rounded corners, a soft luminous edge and a moving shimmer, in the spirit of lifting a subject in Photos.
- **Shadow on every screenshot.** A macOS-style drop shadow on a transparent background. Window captures keep their rounded corners, and the window itself stays at full resolution.
- **Capture animation.** The screen ripples like a liquid, starting at your pointer. A GPU shader bends the real pixels, so nothing is drawn on top.
- **Capture sounds.** Tink, Liquid, Scanner, Instant Camera or none. The three custom sounds are synthesized by the scripts in this repo.

### Editor

| Key | Tool |
| --- | --- |
| V | Select, move and delete annotations |
| C | Crop |
| P | Pen |
| A | Arrow |
| R | Rectangle |
| T | Text |
| N | Numbered step |
| H | Highlight |
| B | Blur, which pixelates first so the text underneath can't be recovered |
| S | Turn the shadow on or off |

| Shortcut | Action |
| --- | --- |
| ⌘Z / ⇧⌘Z | Undo / redo |
| ⌘C | Copy the edited image |
| ⌘P | Pin to screen |
| ⌘S or ⌘↩ | Save and close |
| Esc | Copy the image as it looks now, then close. The saved file is left as captured |
| ↩ | Apply the crop |
| Delete | Delete the selected annotation |

The editor has no window background: the screenshot and its Liquid Glass controls float on their own, and dragging the empty space around the image moves the window. The toolbar sits right under the image. Crop, pen, arrow, rectangle and text are always on it, along with the color, Pin, Copy, Delete and Done. The **⋯** button slides out select, numbered steps, highlight and blur, plus undo, redo and the shadow toggle. Pressing one of those tools' keys brings them out too. The toolbar's Liquid Glass shows the desktop behind it. The toolbar collapses in stages as the window narrows, so nothing clips.

### After a capture

Settings lets you choose what happens next:

- **Open Editor**, the default.
- **Show Thumbnail**, a floating preview in the corner. Click it to edit, drag it into another app, or pin it.
- **Do Nothing**.

**Pin to Screen** keeps a screenshot floating above your other windows for reference. Drag it to move it, and right-click to copy or unpin.

## Default shortcuts

| Shortcut | Action |
| --- | --- |
| ⌃⇧1 | Capture entire screen |
| ⌃⇧2 | Capture selection |
| ⌃⇧3 | Capture window |
| ⌃⇧4 | Copy to clipboard only |
| ⌃⇧5 | Capture text |

All of them can be changed in Settings. While selecting, press Esc or right-click to cancel.

## Download

Get the `.dmg` from the [latest release](https://github.com/TheRoben-Dev/Screening/releases/latest), open it and drag Screening to Applications. It needs macOS 26 or later.

**macOS will block the first launch.** The app isn't signed with an Apple Developer ID or notarized, so macOS can't verify who made it, and it may say the app can't be opened. To open it anyway:

1. Try to open Screening, then dismiss the warning.
2. Go to **System Settings > Privacy & Security** and scroll down to the Security section.
3. Click **Open Anyway** next to the Screening message, then confirm.

You only have to do this once. Only do it if you're comfortable running AI-written software from an unverified developer. You can read the source here and build it yourself instead.

**Updating:** from version 1.1, Screening checks GitHub for a new release once a day, downloads it and offers to install it and relaunch. You can also pick **Check for Updates…** in the menu, or turn automatic checks off in Settings. Each release counts as a new app to macOS, so you may need to grant Screen Recording again. See [Permissions](#permissions).

## Requirements for building

- macOS 26 or later, because the interface uses Liquid Glass APIs
- Xcode 26 or later
- [XcodeGen](https://github.com/yonaskolb/XcodeGen): `brew install xcodegen`

## Build from source

```bash
scripts/build.sh
```

This generates the Xcode project, builds a Release version and installs it to `/Applications/Screening.app`, replacing any existing copy.

To package a `.dmg` without installing anything:

```bash
scripts/make_dmg.sh
```

To work on it in Xcode:

```bash
xcodegen generate
open Screening.xcodeproj
```

To run the tests:

```bash
xcodegen generate
xcodebuild -project Screening.xcodeproj -scheme Screening test
```

If `xcode-select` points at the Command Line Tools, put `DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer` in front of the `xcodebuild` command. `scripts/build.sh` already does this.

### If your project folder is in iCloud Drive

iCloud adds file attributes that make `codesign` fail with "resource fork, Finder information, or similar detritus not allowed". `scripts/build.sh` avoids this by keeping build products in `~/Library/Caches/Screening`. Use `-derivedDataPath` outside iCloud for your own `xcodebuild` commands too.

## Permissions

Screening needs **Screen Recording** access. Your first capture brings up the system prompt. Turn Screening on in System Settings under Privacy & Security, then quit and reopen the app.

Builds are signed ad hoc, so macOS treats every rebuild or new release as a new app and the old permission stops applying. If Screening doesn't detect its access after an update, quit it and reset the entry:

```bash
tccutil reset ScreenCapture com.theroben.Screening
```

Then capture again and grant access. Signing with a stable certificate stops this from recurring. Set `CODE_SIGN_IDENTITY` and `DEVELOPMENT_TEAM` in `project.yml`.

Global shortcuts use Carbon hotkeys, so they don't need Accessibility access. The app is not sandboxed, which lets it save to any folder you choose. Screenshots stay on your Mac. The only network traffic is the update check, which asks GitHub's public API for the latest release and downloads its disk image. It sends nothing about you or your screenshots, and you can turn it off in Settings.

## How it works

| Area | Approach |
| --- | --- |
| App | SwiftUI `MenuBarExtra`, with AppKit for windows and panels. It becomes a regular app with a Dock icon only while a window is open. |
| Capture | ScreenCaptureKit. The system's window shadow option squeezes the window into the same output size, so windows are captured without it and `ScreenshotShadow` adds the shadow afterward. |
| Window picking | `CGWindowList`, because it reports windows front to back and ScreenCaptureKit doesn't promise an order. |
| Editor | One Core Graphics drawing path serves both the canvas and the export, so what you see is what gets saved. Annotations are stored in image pixels. |
| Capture animation | A Metal fragment shader treats the screen as a liquid height field. Bending, shading and highlights all come from its slope. The shader compiles from source at launch, so building doesn't need Xcode's separate Metal Toolchain. |
| Sounds | Original and synthesized with the Python standard library. No samples are used. |

```
Screening/
  App/        Menu bar app, capture flow, sounds, clipboard and file output, floating panels
  Capture/    ScreenCaptureKit, selection overlay, shadow, capture animation, text recognition
  Editor/     Model, canvas, annotations and export, toolbar, window
  Settings/   Preferences, global hotkeys, settings window
  Resources/  Generated sounds
ScreeningTests/  Unit tests that also drive the real editor and overlay views
scripts/         Build script, plus generators for the sounds and icon
project.yml      XcodeGen project definition
```

### Publishing a release

The updater reads the latest GitHub release. Its tag must be the version with a `v` in front, it needs a `.dmg` asset, and the version must be higher than the installed one. If the release notes include a line like `**SHA-256:** \`<hash>\``, the download is checked against it before installing.

1. Raise `MARKETING_VERSION` (and `CURRENT_PROJECT_VERSION`) in `project.yml`.
2. Run `scripts/make_dmg.sh`, then `shasum -a 256 build/Screening-<version>.dmg` and put the hash in the release notes.
3. `gh release create v<version> build/Screening-<version>.dmg --title "Screening <version>" --notes-file <notes>`

To change a sound, edit its script and run it, for example `python3 scripts/make_liquid_sound.py`, then rebuild.

### Launch arguments

These are useful for development and scripting:

```bash
/Applications/Screening.app/Contents/MacOS/Screening --trigger display
/Applications/Screening.app/Contents/MacOS/Screening --edit image.png --shadow
/Applications/Screening.app/Contents/MacOS/Screening --settings
```

`--trigger` accepts `area`, `window`, `display`, `clipboardOnly` or `text`.

## Testing status

This project has only been built and run on one Apple silicon Mac, on macOS 27 with Xcode 27. The Intel half of the universal build has never been run.

**Checked:**

- The automated test suite passes. It covers annotation rendering and export, crop, undo, blur, the shadow, text recognition, shader compilation and toolbar sizing, and it drives the editor and overlay with simulated mouse events.
- Real full-screen captures were run, confirming the saved file, the clipboard contents and the editor opening. The clipboard-only action was confirmed to create no file or window.
- The animation, selection box, toolbar layouts and thumbnail were inspected as still frames from test windows.

**Not fully checked by the AI that built it,** because it couldn't press keys or click on the machine:

- Physical hotkeys and real mouse selection on the overlay
- Clicking to pick a window, end to end
- Dragging the thumbnail, moving pinned images, and opening the toolbar's menus and popover
- The animations in motion, and how the sounds actually sound
- Multiple displays and mixed display scales

The person directing the project used the app and gave feedback throughout, but that isn't a formal test pass. Please open an issue if something misbehaves.

## Known limitations

- Region captures save as sharp rectangles, while the selection box has rounded corners.
- Scrolling capture and screen recording aren't included.
- Releases are signed ad hoc and not notarized, so macOS warns on first launch. See [Download](#download).
- Files reopened from Recent Screenshots already have any shadow baked in, so the editor can't remove it from them.

## Linux

The `linux/` folder holds a native Qt 6 port that matches the macOS features, made first for KDE Plasma 6 on
Wayland. See [linux/README.md](linux/README.md) to build it, and [docs/INTEGRATION.md](docs/INTEGRATION.md) for
the command line, D-Bus API, shortcuts and packaging that a distribution hooks into. From 1.1.3 on it shares this
repository's release tags, so a `v<version>` tag covers both. The first Linux release is `linux-v1.1.2`.

## License

Screening is released under the [MIT License](LICENSE). You can use, change, fork, sell or redistribute it however you like. The one condition is that copies keep the copyright and license notice.

Screening isn't affiliated with or endorsed by Apple. Apple, macOS, AirDrop and Liquid Glass are trademarks of Apple Inc.
