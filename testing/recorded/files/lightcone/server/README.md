# Lightcone Server

Your own Lightcone at home: a headless [Jellyfin](https://jellyfin.org) plus the Lightcone
companion, installed together on one Ubuntu or Debian machine. Everyone in the household gets an
account; media goes in from any browser. The Lightcone app is the best way to watch it; the web
app (any browser, installable on iPhone and iPad) is the compatible option.

## Install

On Ubuntu Server 22.04+ or Debian 12 (x86-64 or ARM64):

```sh
curl -fsSL https://github.com/TheRoben-Dev/Lightcone/releases/download/server-install/install.sh | sudo bash
# test builds:
curl -fsSL https://github.com/TheRoben-Dev/Lightcone/releases/download/server-install/install.sh | sudo bash -s -- --channel test
```

It installs Docker if needed, creates the `lightcone` user and `lightcone-media` group, makes
`/srv/lightcone/media/{Movies,Shows}` and `/srv/lightcone/inbox`, tests the GPU for hardware
transcoding, installs the `lightcone-host` helper, starts the stack and prints the address and a
setup code. Open the address in a browser, enter the code and make the owner account.

Re-running the installer is safe (it keeps accounts, settings and media). Options: `--port`,
`--hwaccel qsv|vaapi|nvenc|none`, `--channel stable|test`.

## Using it

- **Lightcone app:** Sources › Lightcone Server › sign in, or use a pairing code (web app ›
  Settings › Devices). Then pick who's watching. Switch profiles from the same source.
- **Browser:** open the address; pair once, then Who's watching.
- **Add media:** the Add media button (uploads resume after a dropped connection), the Inbox
  network share (Settings › Storage), or a watched folder. Files are sorted into
  `Movies/Name (Year)/` and `Shows/Name/Season NN/`; unsure matches wait for a confirm.
- **Existing media and NAS:** Settings › Storage connects SMB/NFS shares (mounted on the host under
  `/mnt/lightcone/<name>`); Settings › Libraries adds any folder as it is. Nothing is renamed.
- **Accounts:** Settings › People. Kids accounts see titles up to an age rating and can't add media.

## Managing

```
lightcone-server status | setup-code | pair | reset-password <user> | logs [helper|jellyfin]
lightcone-server restart | update | backup [file] | restore <file> | uninstall [--purge]
```

Updates also run from Settings › Updates; a version that doesn't start is rolled back.

## How it fits together

| Piece | What it does |
| --- | --- |
| `lightcone-jellyfin` | Stock Jellyfin 10.11, no web client, only on the internal Docker network |
| `lightcone-server` | The companion (port 8650): accounts, web app, uploads and sorter, `/jellyfin` proxy for the app |
| `lightcone-host` | Small root service on `/run/lightcone/host.sock`: NAS mounts, Samba Inbox share, updates |

Only port 8650 is published. Don't forward it to the internet; Tailscale (or another VPN) is the
safe way in from outside, and the installer suggests it.

## Development

```sh
cd server/app && npm install && npm run dev        # Vite on :5173, proxies /api to :8650
dotnet run --project server/server                  # companion on :8650 (needs a Jellyfin: LIGHTCONE_JELLYFIN_URL)
dotnet test server/tests
docker build -f server/Dockerfile -t lightcone-server .
sudo server/install.sh --local server/deploy --image lightcone-server --tag dev
```

CI (`.github/workflows/server.yml`) builds and tests every push, installs the stack on a fresh
Ubuntu runner and runs `server/tests/integration.sh`. Bump `server/VERSION` to publish
`server-v<version>` and the `ghcr.io/theroben-dev/lightcone-server` image (the desktop app's
updater only reads `v<version>` tags).
