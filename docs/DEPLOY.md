# Deploying Mote

## Install

It needs Ubuntu 24.04 or later, Docker with Compose, and about 6 GB for the app files. The library is optional and needs about 49 GB, and
twice that for a while when a new edition replaces an old one.

```sh
curl -fsSLO https://github.com/TheRoben-Dev/mote/releases/latest/download/install.sh
sudo bash install.sh
```

It shows the folders, the port and the user it will use, and asks before it changes anything. Running it again is safe.

| Option | Default | Meaning |
|---|---|---|
| `--port` | 8430 | Port on 127.0.0.1. A port that is in use is refused |
| `--mirror` | `~/mote/mirror` | Folder for the app files |
| `--library` | asks | Folder for the library, or `off` |
| `--user` | who ran sudo | Whose home folder it uses, and who the containers run as |
| `--proxy-network` | none | The Docker network of a proxy in a container, see below |
| `--yes` | | Takes the defaults without asking |

| Path | Contents |
|---|---|
| `/etc/mote/mote.env` | Settings. Updates never change it |
| `/etc/mote/services.ini` | Your services and their addresses |
| `/etc/mote/apps/`, `/etc/mote/libraries/` | Your own manifests |
| `/etc/mote/private/github-token` | Optional, see below. Only the worker's container sees it |
| `/var/lib/mote/` | Database, published data, status and backups |
| `/opt/mote/` | Releases. `current` points at the running one |
| `~/mote/mirror`, `~/mote/library` | The large files. Containers only get these two folders, never your home folder |

## Publish it on your tailnet

Out of the box, Mote has no passwords, and an admin [sign-in](#sign-in-for-settings) is optional. **Your tailnet is the boundary** either way, so it only listens on `127.0.0.1` until you publish it. Never use `tailscale funnel`,
a Cloudflare Tunnel or a router port. It needs its own name, because it doesn't work under a path, and HTTPS, because browsers only install
an app and allow offline use with it.

### Caddy in a container

A container can't reach the server's `127.0.0.1`, so Mote joins Caddy's Docker network instead. Find its name, set it, and apply:

```sh
docker inspect caddy --format '{{range $name, $_ := .NetworkSettings.Networks}}{{$name}} {{end}}'
sudo sed -i 's/^MOTE_PROXY_NETWORK=.*/MOTE_PROXY_NETWORK=caddy_default/' /etc/mote/mote.env
sudo motectl apply
```

Then add this to the Caddyfile, with your own name, and reload Caddy. The name's DNS record points at the server's Tailscale address.

```caddyfile
mote.example.com {
    @outside not remote_ip 100.64.0.0/10 fd7a:115c:a1e0::/48
    abort @outside
    reverse_proxy mote:8430
}
```

The two middle lines matter. Caddy usually listens on every address, so without them anyone on the LAN can reach Mote by sending that name to
the server's LAN address. If Caddy then refuses you on the tailnet too, Docker is hiding the real address from it: don't remove the lines, use
Tailscale Serve. A certificate for a name that only resolves inside the tailnet needs the DNS challenge, the same as your other names.

If Caddy uses the host's network, leave `MOTE_PROXY_NETWORK` empty and use `reverse_proxy 127.0.0.1:8430`.

Caddy and Tailscale Serve can't share a port. If `tailscale serve status` shows anything on port 443, Tailscale answers there for every
device on the tailnet and rejects Caddy's names with a TLS error, while a test on the server itself still reaches Caddy. Move that service to
Caddy or to another port, and always test from another device.

### Tailscale Serve

```sh
sudo tailscale serve status                                       # see what is published already
sudo tailscale serve --bg --https=8431 http://127.0.0.1:8430
```

### Check that nothing else can reach it

```sh
sudo ss -Hltn 'sport = :8430'                                     # only 127.0.0.1:8430
curl -m 5 http://<LAN address>:8430/health                        # from another device: refused
curl -m 5 -k --resolve mote.example.com:443:<LAN address> https://mote.example.com/health      # refused, with Caddy
```

## Sign-in for Settings

By default, everyone who can open Mote can also use Settings. With a login server, Settings and everything that changes something on the
server asks for an admin. Everyone else is a guest: search, websites, downloads, install commands and the library never ask.

Mote doesn't keep passwords. It uses [Authelia](https://www.authelia.com), which runs next to it as a separate Docker project, so your other
websites can use the same login later. Both names have to be under the same domain, and both need HTTPS.

```sh
sudo motectl login setup login.example.com mote.example.com --user you     # asks for a password, and prints lines for Caddy
sudo motectl login on                                                      # after Caddy is reloaded
```

`setup` starts the login server on `127.0.0.1:9091`, or on the port you give with `--port`. Mote doesn't use it yet. The lines it prints are
for a Caddy that uses the host's network. They also let Mote's own containers in, because Mote asks the login server who signed in.

`on` first checks that Mote's container reaches the login server by its name with a valid certificate. If not, it changes nothing.

| Command | What it does |
|---|---|
| `sudo motectl login off` | Mote without a login again. Use it if the login server is broken and you need Settings |
| `sudo motectl login password you` | Sets a new password |
| `sudo motectl login code` | Shows the code that Authelia asks for when you add a passkey at `https://login.example.com` |
| `sudo motectl login up` | Starts it again, with changed settings, or with the version that came with a new release of Mote |

A sign-in lasts a week in Mote. Signing out ends it in Mote only, so signing in again may not ask for the password.
Taking someone out of the `admins` group works from their next sign-in.

Its settings are in `/etc/mote-login` and its database in `/var/lib/mote-login`. They hold secrets and aren't in Mote's backups. Without them,
run `setup` again. If the login server is down, only Settings is closed.

## Websites

Mote finds the websites on this server by itself, once a minute:

- **New ones** come from Caddy's own configuration, which it gives to this server only, on `127.0.0.1:2019`. Every name with a `reverse_proxy`
  behind it is added once it answers. Its name comes from its container. When its route is taken out of Caddy, it goes away.
- **Removed ones** disappear when Docker has no container for them any more and nothing has listened on their port for ten minutes. The Websites
  page names them, and they come back by themselves. A container that is stopped or crashed still exists, so that website stays, as down.

Only websites checked on this server can be recognised as removed. One on another machine, or a program outside Docker, stays as down.
A container that no name in Caddy leads to isn't added, because there is no address to open.

`/etc/mote/services.ini` adds other websites, and changes the name, text or icon of one that was found. The file explains itself, and changes
show up within a minute. To leave a website off the page:

```ini
[status]
open = https://status.example.com
hide = yes
```

Each one has two addresses. `open` is where its shortcut goes. `check` is what the server asks once a minute, and the page never shows it.
The checks don't run in a container, because a container can't reach services on `127.0.0.1`. A systemd timer runs `motectl probe` on the
server, and Mote reads its results from a file.

Any answer below 500 means up, so a login page counts. A refused connection, no answer within 8 seconds or an error of 500 and up means down.
Unknown means that nothing could be learned: no check, a name that can't be looked up, a certificate that isn't valid, or a last check more
than five minutes ago. The shortcut always works.

The same command fetches each website's own icon, the one a browser shows in its tab, and looks again once a week. It asks only that website
and nothing on the internet, and keeps the file only if it really is a picture. If an icon isn't found or doesn't look good, set `icon` to
the address of another picture, or to the path of one on the server.

## The library

```sh
sudo motectl library on [/path/to/folder]     # nothing is downloaded yet
sudo motectl library move /path/to/folder
sudo motectl library speed                    # how fast it answers here
sudo motectl library off                      # keeps the files
```

After `on`, Settings shows the size of the newest edition and the free space, and has the button that starts the download. An interrupted
download continues where it was. Mote compares the checksum, then opens an article and searches in the new file before it's used.

Once a month it looks for a new edition. The old one keeps working until the new one does, and is then deleted. Without room for both, it
keeps the old one and says so in Settings.

`move` works between disks. It checks that the new folder is empty, that its disk has room and can hold a file this large, and that Mote may
write there. It copies while the old one keeps answering, reads the copy back to compare it, and switches. The old files are removed once Mote
has an answer from the new folder. If anything fails, or the power goes, the library is in the old folder or in the new one, and never lost.

A file named `.mote-library` marks the folder. If the library is on another disk and that disk isn't mounted, the marker is missing: Mote then
says that the folder isn't there and writes nothing. It notices the disk again within ten minutes.

Apps, services and your documents work the same when the library is off, slow or missing.

## Settings

Edit `/etc/mote/mote.env`, then run `sudo motectl apply`.

| Setting | Default | Meaning |
|---|---|---|
| `MOTE_PORT` | 8430 | Port on 127.0.0.1 |
| `MOTE_MIRROR` | `~/mote/mirror` | Folder for app files. Move them yourself first, or they are downloaded again |
| `MOTE_LIBRARY`, `MOTE_LIBRARY_ON` | | Set by `motectl library`. Don't edit these two |
| `MOTE_PROXY_NETWORK` | none | See above |
| `MOTE_LOGIN`, `MOTE_ADDRESS` | none | Set by `motectl login`. Don't edit these two |
| `MOTE_CADDY` | `http://127.0.0.1:2019` | Where Caddy tells what it serves. `off` finds no new websites |
| `MOTE_MIRROR_VERSIONS` | 3 | Versions kept of each app: the newest and two older ones |
| `MOTE_MIRROR_LIMIT_GB` | 30 | Older versions go first when it's full. The only copy of an app is never deleted |
| `MOTE_LIBRARY_LIMIT_GB` | 120 | Limit for the library, with both editions in it |
| `MOTE_KEEP_FREE_GB` | 20 | What always stays free on both disks |
| `MOTE_SYNC_MINUTES` | 30 | How often to ask GitHub |
| `MOTE_CHECK_HOURS` | 6 | How often to look for a new version of Mote |
| `MOTE_UPDATE_WINDOW` | 00:00-24:00 | When it may update itself, in server time |
| `MOTE_BACKUP_HOUR`, `MOTE_BACKUP_KEEP` | 4, 14 | The daily backup, and how many of each kind to keep |
| `MOTE_HEALTH_TIMEOUT` | 120 | Seconds a new version gets to become healthy |

### A GitHub token

Without one, GitHub allows 60 questions an hour, which is enough for the default settings. A token is only needed for private repos. Make a fine-grained one for just
those repos, with read-only access to Contents, and save it:

```sh
sudo install -m 600 /dev/stdin /etc/mote/private/github-token     # paste it, then Ctrl+D
sudo motectl apply                                                # lets the worker read it
```

## Updates

Mote looks for a release every six hours, and installs it by itself unless you turn that off in Settings.

1. Verify the checksum of the release and pull its image by digest. Until here nothing has changed.
2. Stop the web app and the worker, and back up the database. The library keeps running.
3. Update the database, and switch the image, Compose file, `motectl` and systemd units.
4. Wait until the web app answers with the new version and the worker runs.
5. If that takes too long, put the old version and the backup back.

A version that failed isn't tried again by itself. Every step is written down first, so after a power cut the next boot finishes the update or
undoes it. App files and the library are never touched.

```sh
sudo motectl status
sudo motectl update                           # now, also outside the window
journalctl -u mote.service -n 100
docker logs mote-worker-1                     # GitHub and the mirror. Also mote-app-1, mote-librarian-1 and mote-kiwix-1
```

## Backups

Made daily and before every update, in `/var/lib/mote/backups`: the database and `/etc/mote` without the token. The app files and the library
aren't in them, because both can be downloaded again.

```sh
sudo motectl backup
sudo motectl restore /var/lib/mote/backups/daily-...
```

## Health

`/health` answers with the version, the last sync, the apps that failed, the library, and the size and free space of the mirror. `status` is
`ok` or `degraded`, with the reasons in `problems`. Code 503 means that the database can't be read.

Settings shows where Docker keeps its own files and how large they are. Logs are limited to 15 MB for each container, and old images are
removed after an update.

## Remove it

```sh
sudo systemctl disable --now mote.timer mote.path mote-probe.timer
sudo docker compose -p mote down
sudo rm -r /opt/mote /etc/mote /var/lib/mote /usr/local/bin/motectl /etc/systemd/system/mote.* /etc/systemd/system/mote-probe.*
```

With a login server, also:

```sh
sudo docker rm -f mote-login-login-1
sudo rm -r /etc/mote-login /var/lib/mote-login
```

The large files stay in `~/mote`. Delete that folder yourself if you don't want them.
