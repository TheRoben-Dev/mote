# Ryoku

**力と美のために, for the sake of power and beauty.** An unofficial CSS Loader theme for Steam's Game Mode
in the style of [Ryoku Linux](https://ryoku.dev) (the Arch-based Wayland desktop by ryoku-dev): warm bone
type on pure black, paper and ink, one vermilion mark, soft corners, and sumi-e scenery under a red sun.
It also re-skins every Decky-Library plugin while it's active. Not affiliated with the Ryoku project.

![Ryoku, Settings with a game's Play button and menu (mock-up preview)](docs/preview.png)

## The look
| | |
|---|---|
| Palette | Pure black `#000000`, warm inks `#0C0B0A` / `#1A1816`, rule `#3B3632`, bone `#6E665D` / `#A89E91` / `#EAE0D0`. Vermilion `#E2342A` (朱) for Play, the current tab, badges, the rail dot and the brush chip. |
| Shape | 8px corners on buttons, rows and covers, 14px on panels and menus, pill toggles and sliders. 1px hairlines, 2px for the active thing. No glow, no drop shadow. |
| Focus | Ryoku's bone plate: a focused button, menu item, tab or sidebar entry fills with bone and ink text. A focused settings row is ink 2 with a 2px bone bar. |
| Type | Fraunces (Ryoku's editorial serif) for titles and the clock, JetBrains Mono for numbers, tabs and labels, Inter for body text. |
| Motifs | A short slanted vermilion brush chip in the corner of dialogs, menus and Quick Access (drawn with a gradient, not Ryoku's logo). Home's game art is washed in ink (warm monochrome). Diagonal hatch for empty or reserved areas. |
| Backdrop | Original, generated scenery (`tools/render_backdrop.py`): ink-wash ridges fading into mist, a red sun, birds and grass, ordered-dithered like Ryoku's own artwork. 26–38 KB indexed PNGs. |
| Motion | None. No animations, no blur, no backdrop filters. |

**Style only.** Colours, borders, corner radii, backgrounds and type faces. Steam's layout, spacing, sizes,
text case and element positions are untouched; nothing is injected into the page.

## Options (Quick Access → CSS Loader → Ryoku)
| Option | Values |
|---|---|
| Backdrop | **Ink sun** (black, grey ridges, vermilion sun) · Blue hour (blue ridges, rose sun) · Red field (red field, black sun) · Plain black. Like Ryoku's desktop, the frame retints with the scene: inks and accent follow it. |
| Accent | **Scene** (whatever the backdrop picks) · Vermilion · Rose · Gold · Bone |
| Font | **Ryoku** (serif titles, mono labels, Inter body) · Labels only (keeps Steam's body font) · Steam default |
| Hero art | **Ink wash** (Home's game art as a warm grey print) · Colour |
| Plugin skin | **Ryoku** · Nightgrid |

![The three scenes: Ink sun, Blue hour, Red field](docs/scenes.png)

## Plugins
The Decky-Library plugins draw their own UI from the Nightgrid token contract (`var(--ng-*)`), with their
Nightgrid look as the fallback. `css/plugin-skin.css` defines those tokens, so Quick Access panels and full
plugin pages switch to black and bone, 8px corners, no glow or focus lift, Fraunces page titles, mono
section labels, vermilion accents and a vermilion focused primary button. Turn Ryoku off, or set Plugin
skin to Nightgrid, and they look as before.
![A plugin page with the Ryoku skin: Itch Library (mock-up from the plugin's real CSS)](docs/preview-plugins.png)

## Install
Easiest: **Library Hub** (0.3.3+) → Themes → Ryoku → Install.

By hand: extract `Ryoku.zip` into `~/homebrew/themes/` (or run `install.sh` next to it), then
Quick Access → CSS Loader → ⟳ Refresh and enable **Ryoku**. Turn other Game Mode themes (Nightgrid,
Lowpoly, Dossier) off first; they style the same elements.

## Files
- `Ryoku/css/tokens.css` design tokens; every other file uses only these
- `Ryoku/css/plugin-skin.css` the plugin token contract
- `Ryoku/css/options/` scene, accent, font and hero options
- `Ryoku/fonts/` Fraunces (subset, wght 300–700), JetBrains Mono, Inter (SIL OFL 1.1, licences included)
- `Ryoku/images/ink-sun.png`, `blue-hour.png`, `red-field.png` from `tools/render_backdrop.py`
- `tools/preview/` the mock-ups behind `docs/preview*.png` (`node tools/preview/render.js [mock.html|plugin.html] [out.png]`)

## Credits
Style after Ryoku Linux (GPL-3.0, [ryoku-dev/ryoku](https://github.com/ryoku-dev/ryoku)). No Ryoku code,
logo or wallpaper is included: Ryoku's showroom wallpapers are third-party artwork without a
redistribution licence, so every image here is generated from noise by this repo's own script.

## Releases
Bump `version` in `Ryoku/theme.json` and push; `ryoku-release.yml` publishes `ryoku-theme-vX.Y.Z`
with `Ryoku.zip` and its SHA-256, which Library Hub installs.

Not yet tested on hardware as of v0.1.0. Selectors are the same CSS Loader stable names Dossier uses.
