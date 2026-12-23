# Adding an app

An app is one file, `catalogue/apps/<id>.yaml`. The id is lowercase with dashes and becomes the address, `/app/<id>`. The versions, dates,
sizes, notes and checksums come from GitHub, so a new release never needs a change here.

Settings in Mote shows a draft for every new repo and every new series of tags it finds. Copy it, finish it, and check it:

```sh
cd server && ../.venv/bin/python -m mote.cli check
```

## The smallest one that works

```yaml
name: Nightlight
tagline: A lamp for late evenings.
category: utilities
repo: TheRoben-Dev/Nightlight
lines:
  - tag: v{version}
    files:
      - { name: "Nightlight-{version}.dmg", platform: macos, label: Mac }
```

## Everything it can say

| Key | Meaning |
|---|---|
| `name`, `tagline` | As shown. Keep the tagline to one short sentence |
| `category` | `homelab`, `media`, `games`, `utilities`, `server`, `decky` or `system` |
| `repo` | Where the icon, screenshots and documents come from |
| `about` | A paragraph for the app page |
| `icon`, `screenshots`, `docs` | Paths in the repo. A screenshot is `{ src, alt }`. Documents can be read and searched in Mote |
| `aliases` | Other words that should find it, such as an old name |
| `featured` | 1 is first on the home page |
| `status` | `active` (default), `pre-alpha`, `in-development` or `archived` |
| `updates` | How it stays current: `self`, `hub` (Library Hub does it) or `manual` (default) |
| `parent` | The id of the app it belongs under, such as `library-hub` |
| `kind: service`, `service` | A service. Its main button opens the entry with this id in the server's `services.ini` |
| `notes` | Steps per platform: `title`, `text`, `steps`, `command` and `link`. `macos` notes show up after a download starts |

### Lines and files

A line is one series of releases. Most apps have one. Give an app more when its platforms are versioned apart, or when several apps share a
repo: only tags that fit the pattern count, so `server-v{version}` never picks up `v1.2.0` or a rolling tag such as `latest`. A line can
name another `repo` if the files are published there.

Mote offers the newest stable release, or the newest test build if there is no stable one. Releases without any of the files are skipped.

| File key | Meaning |
|---|---|
| `name` | The file's exact name. `{version}` and `*` work |
| `platform` | `macos`, `windows`, `linux`, `decky`, `server`, `tizen` or `androidtv`. The first file for a platform is its main download |
| `arch`, `label`, `needs` | What the page says about it |
| `extra: true` | Listed, but never the main download |
| `support: true` | Kept on the server for the installer, and not listed |

### One-line installs

`install` adds `curl … | bash` for Linux. Mote writes the script. It downloads the file from this server, compares its checksum, and then:

| `type` | What happens | Needs |
|---|---|---|
| `archive` | Unpacks it and runs the app's own installer | `file`, `installer` (path inside it), `steam: true` if it knows `--restart-steam` |
| `script` | Runs an installer from the release, told to download from here | `file`, `script`, `source` (the variable that holds the address) |
| `folder` | Unpacks it into the home folder and adds a menu entry | `file`, `root`, `folder`, `program`, `icon`, and `desktop` or `entry` |
| `appimage` | Puts it in `~/Applications` and adds a menu entry | `file`, `folder` |
| `binary` | Runs it | `file`, `arch`, `run` |

`after` is a last line to show. `folder` also takes `place: data` for `~/.local/share`, and `library`, a system library it needs with what
to say when it's missing. Everything goes into the home folder, because SteamOS and Bazzite have a read-only system. Try it with
`testing/install/run.py --only <id>`.

## Not in the store on purpose

`catalogue/ignored.yaml` lists repos and tags that Mote shouldn't suggest, each with the reason.

## A private app, or one only on your server

This repo is public, so a manifest here names its repo to everyone. For a private repo, put the same file in `/etc/mote/apps/` on the
server, and a read-only token in `/etc/mote/private/github-token` ([how](DEPLOY.md#a-github-token)). It shows up at the next sync.

## Another library

Every ZIM file from Kiwix works. Add `catalogue/libraries/<id>.yaml`, or `/etc/mote/libraries/<id>.yaml` on the server, with the same keys as
[wikipedia-en.yaml](../catalogue/libraries/wikipedia-en.yaml). It needs a full-text index, and Mote refuses it without one. Nothing is
downloaded until you press the button in Settings.

## Tests

`testing/record.py` records the repo's releases for the tests. Then add the app to `EXPECTED` in `server/tests/test_catalogue.py`.
