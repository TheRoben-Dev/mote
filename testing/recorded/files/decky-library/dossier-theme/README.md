# Dossier

**Nightgrid · Dossier language, draft 1: "Light, on record."** A CSS Loader theme for Steam's Game Mode
that keeps Nightgrid's DNA (ink canvas, the rule grid, mono data, square everything) and gives it a
quieter, printed finish. It also re-skins every Decky-Library plugin while it's active.

![Dossier, Settings with a game's Play button and menu (mock-up preview)](docs/preview.png)

## The language
| | |
|---|---|
| Palette | Neutrals lead: ink `#050506` / `#131316`, rule `#3A3A40`, paper `#5E5C58` / `#9A9893` / `#ECEAE5`. Signal red `#E3263C` only for 1–3 marks per view (Play, destructive, new-item badges, the photon ray). No cyan. |
| Shape | Radius 0. 1px hairline frames with `+` crosshairs in the corners instead of glow and drop shadow; 2px for the active thing. |
| Focus | A focused button, menu item, tab or sidebar entry inverts (paper fill, ink text). A focused settings row is ink 2 with a 2px paper bar. |
| Type | Instrument Serif for titles and the clock, JetBrains Mono for numbers, tabs and labels, Inter for body text. |
| Motifs | Diagonal hatch for empty or reserved areas (free storage, disabled buttons, missing cover art). Leader line, indexed caption, barcode of real data and the photon field live in the backdrop still. |
| Motion | None. No animations, no blur, no backdrop filters. The backdrop is one pre-rendered PNG (40 KB). |

**Style only.** Colours, borders, backgrounds and type faces. Steam's layout, spacing, sizes, text case
and element positions are untouched; nothing is injected into the page.

## Options (Quick Access → CSS Loader → Dossier)
| Option | Values |
|---|---|
| Font | **Dossier** (serif titles, mono labels, Inter body) · Labels only (keeps Steam's body font) · Steam default |
| Backdrop | **Photon field** · Grid only · Plain ink |
| Hero art | **Monochrome** (Home's game art as a grey print) · Colour |
| Plugin skin | **Dossier** · Nightgrid |

## Plugins
The Decky-Library plugins draw their own UI from the Nightgrid token contract
(`var(--ng-data, #00E5FF)`, `var(--ng-glow, 1)`, …), with their Nightgrid look as the fallback.
Dossier's `css/plugin-skin.css` defines those tokens, so Quick Access panels and full plugin pages
(Itch, Epic, GOG, Amazon, Grid Art, Library Hub, Vex, Ally Tweaks …) switch to ink and paper,
flat hairlines (no glow, no focus lift), serif page titles, mono section labels and a Signal red
focused primary button. Turn Dossier off, or set Plugin skin to Nightgrid, and they look as before.
![A plugin page with the Dossier skin: Itch Library (mock-up from the plugin's real CSS)](docs/preview-plugins.png)

Game artwork the store plugins already generated (cover/hero images) is a saved image and keeps its look.

## Install
Easiest: **Library Hub** → Themes → Dossier → Install.

By hand: extract `Dossier.zip` into `~/homebrew/themes/` (or run `install.sh` next to it), then
Quick Access → CSS Loader → ⟳ Refresh and enable **Dossier**. Turn other Game Mode themes (Nightgrid,
Lowpoly) off first; they style the same elements.

## Files
- `Dossier/css/tokens.css` design tokens; every other file uses only these
- `Dossier/css/plugin-skin.css` the plugin token contract
- `Dossier/fonts/` Instrument Serif, JetBrains Mono, Inter (SIL OFL 1.1, licences included). Faces only download when text needs them.
- `Dossier/images/photon.png`, `grid.png` backdrop stills, from `tools/render_backdrop.py`
- `tools/preview/` the mock-ups behind `docs/preview*.png` (`node tools/preview/render.js [mock.html|plugin.html] [out.png]`)

## Releases
Bump `version` in `Dossier/theme.json` and push; `dossier-release.yml` publishes `dossier-theme-vX.Y.Z`
with `Dossier.zip` and its SHA-256, which Library Hub installs.

Not yet tested on hardware as of v0.1.1. Selectors are the same CSS Loader stable names Nightgrid and
Lowpoly use.
