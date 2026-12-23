# Changelog

All notable changes to this project. Newest first.

## Unreleased

### M1: signed repo and update channel (2026-11-29, verified in CI, not yet published)

- Named the distro Photon Orchestrator, package and repo prefix `photon` (D-01).
- Added `photon-keyring`, `photon-release` (os-release, `photon-channel`) and `photon-migrate` (runner, pacman hook, user unit, baseline migrations).
- Added CI scripts and workflows: build, `namcap`, sign, assemble per-channel repositories, publish to GitHub Releases, promote, and a clean-container verification of install, channel switch, upgrade and migrations.
- Added `docs/signing.md`, `docs/migrations.md`, `docs/etc-files.md`, `docs/testing.md`.
- CI run 6 passed: build, `namcap`, signing, and 30-odd checks from a clean Arch container (install from stable, switch to testing, upgrade, migration delivery, idempotence, failure and retry, tampered package refused).
- Added an MIT `LICENSE`, matching the app repos.
- Changed D-06 to the CachyOS gamescope session after comparing upstream activity.
- Wrote the Savefile Wayland capture request (`docs/upstream-requests/savefile.md`); Savefile is in the default install (D-16).

### M0: discovery and plan (2026-11-29)

- Read the six linked app repos (Nightgrid, Lightcone, Luma Modman, Scanline, Cnema/Savefile, Nightgrid Node) and wrote `docs/app-integration.md`.
- Wrote `docs/PLAN.md`, `docs/ARCHITECTURE.md` and `docs/DECISIONS.md` (D-01 to D-15 with recommendations, plus D-16 to D-19 found during discovery), including a record of what was verified against current Arch and upstream state.
- Summarized proposed upstream changes in `docs/upstream-requests/README.md`.
- Scaffolded the monorepo layout with placeholder READMEs. No packaging, ISO, installer or CI code yet.
