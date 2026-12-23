<p align="center">
  <img src="docs/readme/banner.png" alt="Photon Orchestrator" width="100%">
</p>

<p align="center">
  <b>A personal Arch Linux distribution with KDE Plasma, built around the Nightgrid apps.</b><br>
  Gaming-ready, Apple-friendly and themed end to end: every icon, pointer, sound and splash is drawn for it.
</p>

<p align="center">
  <a href="https://github.com/TheRoben-Dev/Photon-Arch/actions/workflows/build.yml"><img alt="Build and verify" src="https://github.com/TheRoben-Dev/Photon-Arch/actions/workflows/build.yml/badge.svg"></a>
  <a href="https://github.com/TheRoben-Dev/Photon-Arch/actions/workflows/updates.yml"><img alt="App updates" src="https://github.com/TheRoben-Dev/Photon-Arch/actions/workflows/updates.yml/badge.svg"></a>
  <img alt="Version" src="https://img.shields.io/badge/version-0.1%20(pre--release)-0D0F14?labelColor=07080B">
  <img alt="Base" src="https://img.shields.io/badge/base-Arch%20Linux-0D0F14?labelColor=07080B">
  <img alt="Desktop" src="https://img.shields.io/badge/desktop-KDE%20Plasma%206-0D0F14?labelColor=07080B">
</p>

---

> **Status: pre-release, working towards v0.1.** The signed repository and its three update channels are live. The live ISO boots and installs in CI and on real hardware, and every push is verified by a full install, reboot and rollback test in a VM. Some features below are built and VM-tested but not yet confirmed on hardware; [CHANGELOG.md](CHANGELOG.md) says which.

<p align="center">
  <img src="docs/readme/launcher.png" alt="Photon desktop with the launcher open over the Welcome app" width="100%">
</p>

## What Photon is

Photon Orchestrator is plain Arch Linux plus one extra pacman repository, `[photon]`. Everything that makes it Photon ships as a package: the theme, the system apps, the defaults, the integrations and Roben's own apps. An installed system therefore follows every change through ordinary updates, with no reinstall and no scripts to rerun.

- **Arch underneath.** Official Arch repositories, `linux-zen` with `linux-lts` as a fallback, Btrfs with Snapper and bootable snapshots in Limine.
- **KDE Plasma on top**, restyled as **Nightgrid**: black and graphite surfaces, white type, and red used only as an accent (the active window, a selected row, progress).
- **One rule for outside software:** no third-party repository is ever added to `pacman.conf`. Anything from outside Arch is rebuilt into `[photon]` at a pinned version, so nobody else's outage can block an OS update (D-32).

## Features

### Control Center and Welcome

<img src="docs/readme/control-center.png" alt="Control Center, AirPlay page" width="100%">

**Control Center** is one settings window that holds every KDE settings page and Photon's own, grouped into Updates, Network, Devices, AirPlay, Remote access, Gaming, Power, Apps, Appearance, System and About, with search and an overview. Photon's pages cover updates and channels, SSH, Game Mode, Idle Node and Wake-on-LAN, peripherals, home network, graphics drivers and a copyable system report. Opening a page never asks for a password; only a change does.

**Welcome** opens at the first login and walks through Steam sign-in, Apple Music, apps for the peripherals that are plugged in, remote access, the computer's name and the update channel. Each step can be skipped and changed later.

### AirPlay, both ways

- **Receive:** the PC appears as an AirPlay 2 speaker and as a screen-mirroring target for iPhone, iPad and Mac. An optional Classic AirPlay mode brings back pause, skip and the progress bar in the media player.
- **Send:** play the PC's sound to AirPlay speakers, HomePods or a Mac, and pull it back with one "Play on this computer" button.
- Only open on networks you mark as home; elsewhere the firewall keeps AirPlay closed.

### Apple devices

- **iCloud:** calendar and contacts in KDE, iCloud Drive and Photos in `~/iCloud`, with a reminder before Apple's 30-day sign-in runs out.
- **AirPods:** battery per bud and case, ear detection and noise control (LibrePods).
- **Magic Keyboard, Trackpad and Mouse:** battery levels, top-row mode, ⌥/⌘ swap, ISO (Swedish) key fixes, and optional Mac-style shortcuts (⌘C, ⌘V, ⌘Tab, ⌘Space) with ⌘ ⌥ ⌃ ⇧ glyphs in menus.
- **iPad as a second screen** over the home network, **LocalSend** for sharing both ways, and experimental **AirDrop** receiving on a Wi-Fi adapter that can do it.
- **Apple Music** with Cider or Sidra installed in one click.

### Gaming

- **Game Mode:** the Steam Deck interface (gamescope session) from the login screen and back without passwords, with Decky Loader on by default.
- **GE-Proton** installed system-wide, so Steam never has to download it.
- **NVIDIA** chosen automatically at install from the graphics card.
- **Windows apps** open with a double-click.

### Idle Node

Leave the PC on for remote access at a fraction of the power: Idle Node freezes the desktop or Game Mode in place, switches the screen off and keeps SSH, networking and other services running. Wake-on-LAN and sleep are set up alongside it, and Idle Node can start by itself after a set idle time, never while a game, a download, an update or audio is running.

### Roben's apps, built in and always current

| App | What it is |
|---|---|
| [Nightgrid](https://github.com/TheRoben-Dev/Nightgrid) | Homelab command center: terminals, files, Docker, monitoring and services over SSH |
| [Lightcone](https://github.com/TheRoben-Dev/Lightcone) | Controller-first media hub for local files, Jellyfin and Plex |
| [Luma ModMan](https://github.com/TheRoben-Dev/Luma-Modman) | Controller-first mod manager for Steam, Heroic, Lutris and Flatpak games |
| [Savefile](https://github.com/TheRoben-Dev/Cnema) | Video library and background game clipper |
| [Scanline](https://github.com/TheRoben-Dev/Scanline) | Controller-first frontend for emulators |
| [Screening](https://github.com/TheRoben-Dev/Screening) | Screenshot tool with a floating markup editor, on the Print key |

They are wired into Plasma (search, shortcuts, menus, Steam shortcuts, release notes after an update) rather than just installed. Every six hours a workflow compares them, and every other app Photon builds from someone else's release (Zen Browser, GE-Proton, Decky Loader, OpenLogi, Sidra, UxPlay, LibrePods, Fluxer and more), with upstream, test-builds the new versions and publishes the ones that pass. No manual version bumps.

### Made for it: icons, pointers, sounds, splash and wallpaper

<table>
  <tr>
    <td width="50%"><img src="docs/readme/icon-themes.png" alt="Photon icon themes in System Settings"></td>
    <td width="50%"><img src="docs/readme/files.png" alt="Dolphin with Photon's graphite folders"></td>
  </tr>
</table>

- **Icon theme** of about 1,470 names: apps, every settings page, launcher categories, devices, file types and panel status icons, each drawn at a large and a small size.
- **Four folder styles** to choose from: graphite (default), graphite with a red tab, outline and light.
- **Mouse pointers** redrawn in the macOS manner: black, white edge, faint halo.
- **Sound theme** synthesised for Photon: dark, tactile and mechanical, with a 4.3-second signature login sound.
- **Animated wallpaper**, "Photon Grid": slow glow pulses travel the grid lines and a band of light passes over the name. It never visibly repeats, and it rests behind fullscreen windows, on battery and with animations off.
- **Boot splash** and session splash that match.

<details>
<summary><b>Icon sheet, folder styles and boot splash</b></summary>
<br>
<img src="docs/readme/icons.png" alt="Photon icon sheet" width="100%">
<br><br>
<img src="docs/readme/folders.png" alt="The four folder styles" width="100%">
<br><br>
<img src="docs/readme/boot-splash.png" alt="Photon boot splash" width="100%">
</details>

## Install

Photon installs from its live ISO onto a whole disk. **The chosen disk is erased completely**; dual boot on the same disk is not supported by the installer.

1. **Get the ISO.** Until v0.1 is released it is built by CI: open the latest successful [Build and verify](https://github.com/TheRoben-Dev/Photon-Arch/actions/workflows/build.yml) run and download the `live-iso` artifact (signed in to GitHub). To build it yourself, see [iso/README.md](iso/README.md).
2. **Write it to a USB stick** with your usual tool (`dd`, Rufus in DD mode, balenaEtcher, Ventoy).
3. **Boot it** in UEFI mode. Secure Boot works through a shim with a per-build key; enroll it when prompted, or turn Secure Boot off for the install.
4. **Run the installer** from a terminal on the live desktop:

   ```sh
   sudo photon-install
   ```

   It asks for the disk, user, hostname and whether to include gaming and NVIDIA, then installs, sets up snapshots and reboots into Plasma. For an unattended install, pass `--config <file>`; the options are listed by `photon-install --help`.

Requirements: x86_64, UEFI, a disk of at least 24 GB (more for games). The keyboard layout defaults to Swedish and the language to English, both changeable in the installer and later.

## Updates and channels

Photon publishes three signed channels on [GitHub Releases](https://github.com/TheRoben-Dev/Photon-Arch/releases). A channel also includes every more stable one, so newer packages win.

| Channel | Who it is for | Gets |
|---|---|---|
| `stable` | Everyday use (default) | Builds promoted from testing by hand |
| `testing` | Trying the next release | Nightly builds from `main` |
| `dev` | Following development | Every change as soon as it builds and passes its tests |

Update from **Control Center → Updates and channel**, or from a terminal:

```sh
photon-update status            # channel, waiting updates, whether a restart is needed
photon-update install           # pacman -Syu, then Flatpak, in a visible terminal
photon-update channel testing   # switch channel (stable, testing, dev)
```

`photon-channel get|list|set` does the same at the pacman level. System changes that an update needs (config moves, renamed packages) run as migrations inside the update, so nothing has to be done by hand.

**Rollback:** every update takes a Btrfs snapshot, and each snapshot is a boot entry in Limine. If an update goes wrong, boot the previous snapshot from the menu and confirm the rollback from the running system.

## Repository

```
docs/                 plan, decisions, architecture, app integration, testing
packages/
  photon-*            Photon's own packages: release and channels, theme, settings,
                      desktop, installer, Control Center, Welcome, AirPlay, Apple,
                      gaming and Game Mode, NVIDIA, Idle Node, integrations, UI kit
  *-bin/              Roben's apps and other prebuilt releases, repackaged
  aur-vendored/       outside packages rebuilt into [photon] at a pin
iso/                  archiso profile for the live medium
ci/                   build, sign, publish, update-tracking and VM test scripts
.github/workflows/    build and verify, app updates, promote, verify published
```

Start with [docs/PLAN.md](docs/PLAN.md) for milestones, [docs/DECISIONS.md](docs/DECISIONS.md) for every decision and why, [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how it fits together, and [docs/testing.md](docs/testing.md) for building and testing locally.

### Ground rules

- No secrets in this repository. Signing keys and tokens live in GitHub Actions secrets.
- Everything distro-specific ships in a package, so installed systems follow changes through updates.
- No third-party pacman repositories, ever. Outside software is repackaged into `[photon]`.

---

<sub>Based on Arch Linux. Not affiliated with or endorsed by Arch Linux, KDE or Apple. AirPlay, AirPods, iCloud, iPad, iPhone and Mac are trademarks of Apple Inc. Screenshots are from the CI install test in a VM at 1280×800.</sub>
