# Lightcone

A controller-first media hub for Steam Deck (SteamOS, Bazzite), TVs and desktops. Movies, shows and
music from your own folders and from Jellyfin or Plex, played through libmpv. Named after the cone
of light a cinema projector throws across the room.

![Controller mode](docs/images/controller-mode.jpg)

Two UI modes, with the same features in each:

- **Controller mode** is a 10-foot layout. A plays, B goes back, the bumpers switch sections and the triggers seek. There is no cursor, but touch and mouse still work. Search uses Steam's on-screen keyboard in Game Mode.
- **Desktop mode** is a traditional window. It has a sidebar, a grid/list toggle, a sortable table, a mini player and keyboard shortcuts.

The mode is picked automatically (Controller in Game Mode / Big Picture, Desktop elsewhere). You can switch it any time from Settings → Layout or the sidebar.

![Desktop mode](docs/images/desktop-mode.jpg)

## Status

**0.12 (test builds).** Plex and Jellyfin sources, collections and watchlist, seasons, up next, chapters, seek previews, downloads, phone remote, ambient mode, Swedish, and the 0.12 Cinema night round (pre-show, lights down for Hue/Home Assistant/other smart lights, ticket stubs, reviews, usher's pick, festival nights). Full history in [CHANGELOG.md](CHANGELOG.md).

## Repository layout and releases

| Folder | What | Workflow | Release tags |
|---|---|---|---|
| `src/`, `tests/`, `tools/` | The native app (Godot 4 C#): Linux/Steam Deck, Windows, macOS | `ci.yml` | `v<version>` (stable, marked latest), `v<version>-test.<run>` (pre-release) |
| `server/` | Lightcone Server: headless Jellyfin + companion and its web app (incl. TV mode) | `server.yml` | `server-v*`, rolling `server-install` |
| `tizen/` | Lightcone TV for Samsung (sideload .wgt) | `tizen.yml` | `tizen-v*`, rolling `tizen-install` |
| `androidtv/` | Lightcone for Android TV / Google TV (sideload APK) | `androidtv.yml` | `androidtv-v*`, rolling `androidtv-install` |
| `web/` | Lightcone Web, the earlier self-hosted PWA that Lightcone Server replaced (kept for reference) | `web.yml` | `web-v*` |

- Only the native app publishes `v*` releases. Everything else is created with `--latest=false`, and the in-app updater ignores other tags, so server and TV releases never reach the desktop updater.
- Native test build: run **CI** manually with `test_build` ticked. Stable release: run **CI** manually on `main` with `release` ticked (pushes to `main` only build and test).
- Server, TV and web apps: bump the folder's `VERSION` and push to `main`; a version with no release yet is published.

## Install

Download the latest release from [Releases](https://github.com/TheRoben-Dev/Lightcone/releases).

**Linux / Steam Deck (Desktop Mode):**

```sh
tar xzf Lightcone-linux-x86_64.tar.gz && ./Lightcone/install.sh
```

This installs to `~/Applications/Lightcone`, adds a menu entry (`dev.theroben.lightcone`, also offered under "Open with" for video and audio files) and adds a Steam shortcut with art. Use `--restart-steam` if Steam is open.

Playback needs nothing else installed: the build carries its own libmpv. `~/Applications/Lightcone/lightcone probe` shows the engine, the codecs it decodes and the hardware decoders it has.

### Linux: opening files from the command line

```sh
lightcone movie.mkv                      # play it straight away (Lightcone.x86_64 takes the same arguments)
lightcone ~/Music/Album/ intro.mp4       # a folder plays its media in natural sort order; several items form a queue
lightcone https://example.com/clip.mp4   # http(s) URLs, and file:// URIs (percent-decoded)
lightcone --enqueue next.flac            # add to what's playing instead of replacing it
lightcone --quit-on-end movie.mkv        # quit when it ends or you leave the player
lightcone --help
```

- Video opens in the player and audio in the music player. When the queue ends or you back out, Lightcone stays on Home.
- If Lightcone is already running, the items go to it (over a socket in `$XDG_RUNTIME_DIR/lightcone/`), its window is raised, and the command exits 0. Without items, `lightcone` just starts the app.
- Opened files are not added to the library, the watch history or Jellyfin/Plex. Only the resume position is kept, on this device.
- A missing or unplayable file shows the usual error. If Lightcone was started only for it, it then exits with status 1.
- Controller or desktop mode is picked as usual, so opening a file in Game Mode still gets controller mode.
- Windows: unchanged (no command-line opening yet).

### Linux: system packages

Lightcone can be packaged with its files in `/opt/lightcone` and the launcher linked at `/usr/bin/lightcone`. [tools/release/arch/PKGBUILD](tools/release/arch/PKGBUILD) is a working example built from the release tarball. The tarball's `share/` folder holds the desktop entry, icons (SVG and 256 px PNG) and AppStream metainfo, laid out like `/usr/share`.

- Install an empty file at `/usr/share/lightcone/packaged`, or set `LIGHTCONE_PACKAGED=1`. Lightcone then hides its updater and rollback, never checks GitHub, never writes in its install folder, and shows "Updates are handled by your system" in Settings → Updates.
- Everything the app writes lives under XDG folders: settings in `~/.config/lightcone`, library data and logs in `~/.local/share/lightcone`, artwork and libmpv caches in `~/.cache/lightcone`. Godot's own log is in `~/.local/share/godot/app_userdata/Lightcone`.
- `lightcone steam-add` writes the path you ran it from (`/usr/bin/lightcone`, or the app binary in `/opt/lightcone`). It replaces older Lightcone shortcuts to the same install, so running it twice doesn't add a second one, and it exits 0 with a note when Steam has no user config yet.
- Stable releases are tagged `v<version>` with `SHA256SUMS` next to the tarball. Server and TV releases use their own prefixes (`server-v*`, `tizen-v*`, `androidtv-v*`, `web-v*`), so filter on `v[0-9]*`.

### Linux: hardware decoding and `LIGHTCONE_LIBMPV`

The hardware decoders tried depend on the GPU that draws Lightcone:

| GPU | Order tried | How frames reach the screen |
|---|---|---|
| AMD, Intel (incl. Steam Deck, ROG Ally) | VA-API, then auto-copy | `vaapi` on EGL: zero-copy (dma-buf). `vaapi-copy` on GLX: through system memory. |
| NVIDIA (proprietary or open kernel driver) | NVDEC, then Vulkan video (only if the libmpv has it), then VA-API, then auto-copy | `nvdec`: CUDA-GL interop, a GPU-to-GPU copy into the GL texture with no CPU copy. `vulkan-copy`, `nvdec-copy` and `vaapi-copy`: through system memory. |
| NVIDIA on Mesa (nouveau, NVK), others | as AMD/Intel | |

Anything that fails falls back to software decoding without an error. The decoder in use is logged once per playback (`decoder:` in `app.log`) and shown in the player's info overlay (Y / the info button). Settings → Playback → Hardware decoding still offers Automatic, copy-back and software only.

`LIGHTCONE_LIBMPV=<path>` makes Lightcone use another libmpv, such as your distro's: `LIGHTCONE_LIBMPV=/usr/lib/libmpv.so.2 lightcone`. Lightcone checks that the library has the render API and a client API of 2.0 or newer. If it can't load the file or the check fails, it logs why and uses the bundled libmpv instead. `lightcone probe` and the log show which library was loaded. Hardware decoder names the chosen library doesn't support are skipped.

**Windows:** unzip `Lightcone-windows-x86_64.zip` and double-click **Install Lightcone.cmd**. It installs per user with no admin rights, and adds a Start menu entry and an Apps & features entry.

**macOS (Apple silicon and Intel):** unzip `Lightcone-macos-universal.zip` and move `Lightcone.app` to Applications.

- The app is signed ad hoc, not notarized, so on first launch right-click it and choose **Open**. Or run `xattr -dr com.apple.quarantine /Applications/Lightcone.app`.

Updates install from inside the app (Settings → Updates) and keep one previous version to roll back to. System packages are the exception: their package manager updates them (see Linux: system packages above).

## Playback

Lightcone embeds libmpv through mpv's render API. Video is drawn into a Godot texture on Godot's own OpenGL context, so the UI sits on top.

- **GL context:** EGL on Linux (`opengl3_es`) for zero-copy VA-API on AMD/Intel, or desktop OpenGL (GLX) on NVIDIA's driver, where NVDEC uses CUDA-GL interop. CGL on macOS (VideoToolbox), WGL on Windows.
- **Software fallback:** `--video-sw` or `LIGHTCONE_VIDEO_SW=1`.
- **Benchmark:** `Lightcone --bench[=<file>]` plays for 30 s and writes `bench-*.txt` next to the logs. It records the render path, hwdec in use, dropped frames, fps and the subtitle tracks found. See [docs/bench.md](docs/bench.md) for the Steam Deck and Mac checklist.
- **Design:** [docs/video-playback-spike.md](docs/video-playback-spike.md).

Controls in the player:

| | Controller | Keyboard / mouse |
|---|---|---|
| Play / pause | A | Space, click |
| Seek | LT / RT, d-pad ← → | J / L, ← → |
| Audio & subtitles | X or Start | A, button |
| Skip intro / info | Y | button |
| Back (video stops, music keeps playing) | B | Esc |
| Full screen | (always) | F, double-click |

## Build

Requirements: .NET 8 SDK, [Godot 4.7.2 .NET](https://godotengine.org/download), and a libmpv: either the system's (`libmpv2` on Debian/Ubuntu, `mpv-libs` on Fedora, `brew install mpv`), or the one releases ship, built with `tools/libmpv/build.sh <out>` and picked up through `LIGHTCONE_LIBMPV=<out>/libmpv.so.2`.

```sh
dotnet build Lightcone.sln            # core, host, playback, CLI (warnings are errors)
dotnet test Lightcone.sln             # unit tests (+ a real libmpv playback test when libmpv is present)
dotnet run --project src/Lightcone.Cli -- probe
godot --path src/Lightcone.App -- --demo   # the app, with the sample library
tools/smoke/run-ui-smoke.sh "$(command -v godot)" /tmp/shots   # UI smoke test under Xvfb
```

Layout: see [docs/architecture.md](docs/architecture.md).

## License

See [LICENSE](LICENSE).
