# Mote

A self-hosted home for my apps, my websites and an offline Wikipedia. It runs on one Ubuntu server, and only on a tailnet.

- **Apps.** Every app I make, for the device you're on, with older versions, release notes and one-line installs for Linux. New releases
  on GitHub show up by themselves. Their files are kept on the server, so downloads work when GitHub doesn't.
- **Websites.** Shortcuts to everything that runs on the network, each with its own icon, and whether it's up.
- **Search.** One box for apps, websites, my own documents and the full text of the English Wikipedia, with a reader made for it.
- **Guests and an admin.** Everyday use never asks for a login. Settings can, with a login server of your own.
- **No looking after.** It updates itself, and goes back to the old version when a new one doesn't work.

Mote is also the small figure in the search box. It listens while you type, and closes up when it has found something.

## Install

On the server:

```sh
curl -fsSLO https://github.com/TheRoben-Dev/mote/releases/latest/download/install.sh
sudo bash install.sh
```

It shows every folder it will use and asks before it changes anything. [docs/DEPLOY.md](docs/DEPLOY.md) has the rest: publishing it on a
tailnet, the library, updates and backups.

## Add an app

Add one file to `catalogue/apps/`. See [docs/ADDING_AN_APP.md](docs/ADDING_AN_APP.md).

## Run it here

You need Python 3.13, Node 22 and `kiwix-serve` (package `kiwix-tools`).

```sh
python -m venv .venv && .venv/bin/pip install -r server/requirements.lock -e 'server[dev]'
npm ci --ignore-scripts --prefix web && npm run build --prefix web
.venv/bin/python testing/serve.py       # http://127.0.0.1:8430, with recorded releases and a small library, and no network
```

`npm run dev --prefix web` serves the interface with live reload next to it.

## Check a change

```sh
.venv/bin/ruff check server testing deploy/motectl && (cd server && ../.venv/bin/mypy && ../.venv/bin/pytest)
cd web && npm run typecheck && npm run lint && npm test && npm run e2e
npm run screenshots                     # every page at phone, 1280x800, laptop and 4K size, in web/screenshots/out
```

Two more need Docker. They take one and four minutes:

```sh
.venv/bin/python testing/install/run.py # every install command in clean Arch, Ubuntu and Fedora containers, under bash and fish
.venv/bin/python testing/lumen/run.py   # install, updates, rollback, power cuts and library moves on a disposable Ubuntu server
```

## How it fits together

| Part | What it does |
|---|---|
| `server/mote` | One Python program with three jobs: `serve` (the web app), `worker` (GitHub and the mirror) and `librarian` (library files) |
| `web` | The interface: Preact and plain CSS. The drawing of Mote is in `web/src/core/mesh.ts`, and its first sketch in `docs/mote-reference.html` |
| `catalogue` | The apps, the libraries, and what to ignore on GitHub |
| `deploy` | The installer, the Compose file and `motectl`, which runs on the server itself: updates, backups, service checks, moving the library |
| `testing` | Recorded GitHub answers, a small library, and the tests with containers |

The web app never talks to GitHub, and the browser never talks to `kiwix-serve`. No container gets the Docker socket or your home folder.
