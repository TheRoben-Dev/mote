# Shim

CAD for the small things you print. An offline desktop modeller for boxes, brackets, spacers and clips: Tinkercad's ease, real millimetre precision, and a tool that knows your printer. Linux and macOS first, Windows after. MIT licence.

**Status: MVP (0.2.x).** What's in:

- Shapes: box, cylinder, sphere, cone, wedge, tube, text (raised or engraved).
- Booleans (Manifold): join, hole, intersect, new body. Patterns (linear, circular), mirror, place on plate, center.
- Drag parts across the plate with grid snap; push/pull flat faces (P).
- Screw holes M2–M12 and #4-40 to 3/8"-16 with countersink, counterbore or nut trap; hardware pockets for heat-set inserts (by length), magnets, bearings and nuts (Advanced). Print fit: tight, normal, loose.
- Templates: box with lid, Gridfinity bin and baseplate, L bracket, wall hook, cable clip, fan mount, phone stand.
- Files: open and save as 3MF (slicers open it; Shim keeps the feature list inside), export STL or 3MF, send to Bambu Studio or OrcaSlicer, import watertight STL/3MF meshes.
- Print checks for the A1 mini: fit, on-plate, overhangs, thin floors and walls around pockets, small text.

## Install the test build

Linux (x86_64, uses your system WebKitGTK 4.1):

```sh
curl -fsSL https://raw.githubusercontent.com/TheRoben-Dev/Shim/main/scripts/install.sh | bash
```

macOS (Apple silicon): the `.dmg` from the [latest release](https://github.com/TheRoben-Dev/Shim/releases/latest); right-click → Open the first time.

Every push to `main` publishes a release `v0.1.N`. Installed copies check GitHub on start and every 30 minutes, install the new build in place and offer a restart (Settings → Updates to turn that off). Source builds and package-manager installs don't update themselves.

## Week 1: viewport performance test

**Result so far: PASS.** On CachyOS with Hyprland/Wayland, WebKitGTK 2.54 and an RTX 4070 SUPER, all three render modes held the display's 60 fps with 200k triangles, and with 1M. The viewport stays on three.js/WebGL. Details in [docs/perf-results.md](docs/perf-results.md).

### Run it

The risk for this stack is WebGL speed in WebKitGTK on Linux. The test answers it on your machine: it orbits a 200,000-triangle part, times every frame, and gives PASS, WARN or FAIL against your display's refresh rate.

**Quickest, no build (Arch / KDE, x86_64):** downloads the latest prebuilt binary, which uses your system WebKitGTK:

```sh
curl -fsSL https://raw.githubusercontent.com/TheRoben-Dev/Shim/main/scripts/perf-test.sh | bash
```

**Or build from source:**

```sh
sudo pacman -S --needed rust nodejs pnpm base-devel webkit2gtk-4.1 mesa-utils
git clone https://github.com/TheRoben-Dev/Shim && cd Shim
pnpm install && pnpm tauri build --no-bundle     # needs rust, nodejs, pnpm, webkit2gtk-4.1
scripts/perf-test.sh                             # runs auto, gpu and compat; ~2 min
```

or `cd packaging/arch && makepkg -si`, then `/usr/share/shim/perf-test.sh`. A prebuilt binary is also in the `shim-*-linux-x86_64.tar.gz` of each [release](https://github.com/TheRoben-Dev/Shim/releases). Avoid the AppImage for this test: it bundles its own WebKitGTK.

The script writes `shim-perf-<time>/summary.md` (and copies it to the clipboard if `wl-copy` is installed). Paste it into the Shim project thread. Install `mesa-utils` first so the report can name your GPU; WebKit hides it from WebGL.

You can also run it from inside the app (**PERF TEST** tab, then **COPY REPORT**), or one mode at a time:

```sh
shim --perf-test --render gpu --tris 200000 --seconds 8 --out ./reports
```

Exit code 0 is PASS or WARN, 2 is FAIL. Reports are also kept in `~/.local/share/dev.shim.Shim/perf/`.

**What the verdict means**

| Verdict | Rule (test part, lit and overhang-tinted) | Next step |
|---|---|---|
| PASS | ≥ 90 % of the refresh rate (capped at 60) and p95 frame ≤ 1.5 refreshes | Stay on three.js/WebGL |
| WARN | ≥ 30 fps | Try the other render modes; if none pass, plan the fallback |
| FAIL | < 30 fps or a software renderer | wgpu viewport (below) |

The stress scene (5× the triangles) is reported for headroom but not judged.

**Fallback if it fails:** the viewport moves to a native wgpu surface in a child window under the webview, with Svelte still drawing the panels around it. The document, IPC and mesh format (`SHM1`, raw f32 buffers) stay as they are; only `ui/src/lib/viewport` is replaced by a Rust renderer. That costs about a week.

## Develop

```sh
pnpm install
pnpm tauri dev          # the app
pnpm dev                # interface only, in a browser (a JS stand-in answers for Rust)
pnpm check && pnpm test # svelte-check, vitest
cargo test --workspace  # core + app
```

Linux build deps (Ubuntu names): `libwebkit2gtk-4.1-dev libgtk-3-dev librsvg2-dev libssl-dev patchelf`. Arch: `webkit2gtk-4.1 gtk3 base-devel`.

## Layout

| Path | What |
|---|---|
| `core/` | `shim-core`: the document (feature list as JSON), edits and their inverses, undo history, tessellation, the `SHM1` mesh wire format. No Tauri; all tested. |
| `app/` | The Tauri 2 app: commands, settings, Linux render modes, the `--perf-test` runner. |
| `ui/` | Svelte 5 interface and the three.js viewport. |
| `scripts/perf-test.sh` | Runs the performance test in each render mode and collects the reports. |
| `packaging/` | Arch PKGBUILD and the desktop entry. |

**Document model.** A document is an ordered list of features (primitive, transform, join/cut/intersect, suppressed). Every change is an `Edit`; applying one returns its inverse, and the history stores those pairs, never document copies. Dragging a field folds into one undo step until release. It will be saved as JSON inside the 3MF from week 5.

**Viewport.** Z is up and the plate is Z = 0, like the slicer. The plate is the A1 mini's 180 × 180 mm. It redraws only when something changes. Meshes cross IPC as raw little-endian bytes (`tauri::ipc::Response`) and become typed-array views without a copy.

**From Nightgrid.** The design tokens, theme system (SHIM is the black, graphite and red theme; NIGHTGRID is kept as an option), Panel, base and component styles, settings store, and the Linux render-mode logic for WebKitGTK (DMA-BUF and NVIDIA explicit-sync handling) come from [Nightgrid](https://github.com/TheRoben-Dev/nightgrid).

## Keys

`Ctrl/⌘+Z` undo, `Ctrl/⌘+Shift+Z` or `Ctrl+Y` redo, `Delete` removes the selected feature, `F` frames everything, `Esc` clears the selection. In a number field: arrows step 1 mm (Shift 10, Alt 0.1); drag the field's label to scrub.
