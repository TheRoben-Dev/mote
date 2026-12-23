<p align="center">
  <img src="docs/images/header.png" alt="TrailNet: your game companion, on your own server. A build check on a computer and the start page on a phone.">
</p>

<p align="center">
  <a href="https://github.com/TheRoben-Dev/trailnet/releases/latest"><img src="https://img.shields.io/github/v/release/TheRoben-Dev/trailnet?label=release&color=ffc96b&labelColor=231f55" alt="Latest release"></a>
  <a href="https://github.com/TheRoben-Dev/trailnet/actions/workflows/ci.yml"><img src="https://github.com/TheRoben-Dev/trailnet/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
</p>

<p align="center">
  <b>Know what to fix, what to farm and what your odds are.</b><br>
  For Honkai: Star Rail and Zenless Zone Zero, with a map and checklist for Red Dead Redemption 2.<br><br>
  <a href="#install-on-a-server">Install</a> · <a href="#what-it-does">What it does</a> · <a href="#run-it-from-a-clone">Run it from a clone</a> · <a href="CHANGELOG.md">What's new</a>
</p>

TrailNet brings your builds, farming, pulls and progress together in one app that runs on your own server. Install it on your
phone and computer, and it keeps working when you're offline.

- **No game login.** Your public UID or Steam profile is enough. TrailNet never asks for a password, cookies or a warp history link.
- **Yours alone.** Your profiles stay on your server, reachable only inside your tailnet.
- **Shows its work.** Every score can be opened to see how it adds up, and every recommendation names its source.
- **Looks after itself.** Game data and the app update on their own, and a release that fails is rolled back.

## See what holds a character back

Import your showcase by UID. The build check scores every relic, shows why, and puts the fix that helps most at the top.

<img src="docs/images/build-check.jpg" alt="The build check for Acheron: 66 of 100, a score for each relic, what to fix first and the stats outside battle.">

## Made for your phone too

<img src="docs/images/phones.png" alt="Four phone screens: the start page, a build check, Farm next and the character list.">

## A quick look around

<table>
  <tr>
    <td width="50%" valign="top"><img src="docs/images/farm-next.jpg" alt="Farm next, with the most useful place to farm at the top."><br><b>Farm next.</b> One list of where your energy does the most, across all your characters.</td>
    <td width="50%" valign="top"><img src="docs/images/teams.jpg" alt="Two teams for Memory of Chaos, each matched to the enemies' weaknesses."><br><b>Teams.</b> Who to bring from the characters you own, matched to the enemies you're about to fight.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="docs/images/pull-calculator.jpg" alt="The pull calculator: a 72.6% chance with 112 pulls, and a curve of the odds."><br><b>Pull calculator.</b> Your odds from where you are now, worst luck included.</td>
    <td width="50%" valign="top"><img src="docs/images/zenless.jpg" alt="The build check for Ellen in Zenless Zone Zero: 88 of 100."><br><b>Zenless Zone Zero.</b> The same tools, with drive discs, W-Engines and Battery Charge.</td>
  </tr>
</table>

## Guides that keep the story to themselves

Tell TrailNet how far you are. Anything beyond that is hidden in guides, search, character lists and notifications, and it opens
up as you play.

<p align="center">
  <img src="docs/images/spoilers.jpg" width="640" alt="A guide with one part replaced by a note that it lies beyond your trail, and a button to reveal it once.">
</p>

## What it does

- **Build check:** import your public showcase by UID and see what holds each character back, with the math shown.
  Set speed targets, and see how your relics and drive discs improve.
- **Farm next:** where farming would help your characters most.
- **Upgrades:** what a character still needs for the level and traces you want, and the Trailblaze Power or Battery Charge it takes.
- **Teams:** who to bring from the characters you own, for the endgame modes, bosses and caverns, or for weaknesses you
  choose.
- **Pull calculator:** exact odds for a character, a light cone, or both.
- **Pull planner:** what you can afford across several banners, with dates from the game's own notices.
- **Map, checklist and wildlife:** for Red Dead Redemption 2, everything to find and everything that counts for 100%, with progress read from
  Steam or a PC save.
- **Achievements:** connect your Steam profile once and they fill in by themselves where a game shares them, for now Red Dead Redemption 2.
  Tick the others by hand. The ones you haven't reached stay hidden.
- **Reminders:** a daily notification about events that end, endgame resets and warps you marked.
- **Lore:** the games' own books, letters, archives and character stories in one place, opened as you play.
- **Guides and progress:** written guides that hide what you haven't reached yet, on every device and offline.

> TrailNet is a fan project and is not affiliated with HoYoverse or Rockstar Games. The HoYoverse game names and the
> artwork in the screenshots belong to COGNOSPHERE. TrailNet never suggests spending money.

## Install on a server

Needs Ubuntu or Debian with systemd, Docker with Compose v2, Python 3.12 or newer and Tailscale.

```sh
curl -fsSLO https://github.com/TheRoben-Dev/trailnet/releases/latest/download/install.sh
less install.sh
sudo bash install.sh
```

The script ends with the Tailscale command to run. Everything else is in [docs/DEPLOY.md](docs/DEPLOY.md).

## Run it from a clone

Needs Python 3.12 or newer and Node 22 or newer.

```sh
python3 -m venv .venv && .venv/bin/pip install -r server/requirements.lock
(cd web && npm ci && npm run build)
cd server
../.venv/bin/python -m trailnet.cli migrate
../.venv/bin/python -m trailnet.cli sync      # a few minutes the first time, then only what changed
../.venv/bin/python -m trailnet.cli serve     # http://127.0.0.1:8420
```

State lives in `.state/`. For live reload, keep the server running and start `npm run dev` in `web/`.

## Check a change

| What | Command |
|---|---|
| Web types, lint, unit tests | `cd web && npm run typecheck && npm run lint && npm test` |
| Server lint, types, tests | `pip install -e 'server[dev]'`, then `cd server && ruff check . ../games && mypy && pytest` |
| Modules, content, spoiler tags | `cd server && python -m trailnet.cli check` |
| Names in guides that give the story away, after a sync | `cd server && python ../testing/guide_names.py ../.state/data` |
| Browser tests, including spoiler leaks | `cd web && npm run e2e` |
| Install, update, rollback, power loss (Docker) | `python3 testing/lumen/run.py` |

GitHub runs all of it on every push.

The pictures on this page are made by `cd web && npm run screenshots`, from the game data you synced and a demo profile. Run it
again when the interface changes, and look at the pictures before you commit them.

## Read more

- [DEPLOY.md](docs/DEPLOY.md): install, backup, restore, rollback, Tailscale, private repositories, releases
- [SCORING.md](docs/SCORING.md): how the build check and Farm next count
- [UPGRADES.md](docs/UPGRADES.md): what the upgrade planner counts, and what it estimates
- [SYNC.md](docs/SYNC.md): devices, conflicts, offline use, and what hiding spoilers does and doesn't promise
- [DESIGN.md](docs/DESIGN.md): how the interface looks, and how to build new parts that fit
- [ADDING_A_GAME.md](docs/ADDING_A_GAME.md): game modules, guides and spoiler tags
- [DATA_SOURCES.md](docs/DATA_SOURCES.md): every source, its license and its gaps
- [PLAN.md](docs/PLAN.md): how it's built and why
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
