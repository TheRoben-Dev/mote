#!/usr/bin/env bash
# Installs Mote on Ubuntu. Safe to run again: it repairs the install and never downgrades it.
#
#   sudo ./install.sh [--port 8430] [--mirror FOLDER] [--library FOLDER | --library off] [--user NAME]
#                     [--proxy-network NAME] [--version 1.2.3] [--yes]
#
# It shows the folders it will use and asks before it changes anything. It doesn't touch Tailscale, Caddy or DNS.
# docs/DEPLOY.md shows how to publish Mote on your tailnet.
set -euo pipefail

port="" mirror="" library="" user="${SUDO_USER:-}" network="" version="" yes="" api="https://api.github.com" repo="TheRoben-Dev/mote"
while (($#)); do
  case "$1" in
    --port) port="${2:?}"; shift 2 ;;
    --mirror) mirror="${2:?}"; shift 2 ;;
    --library) library="${2:?}"; shift 2 ;;
    --user) user="${2:?}"; shift 2 ;;
    --proxy-network) network="${2:?}"; shift 2 ;;
    --version) version="${2:?}"; shift 2 ;;
    --yes) yes=1; shift ;;
    --api) api="${2:?}"; shift 2 ;;
    --repo) repo="${2:?}"; shift 2 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done
fail() { echo "error: $*" >&2; exit 1; }
# Reads from the terminal, so it also works when the script itself comes through a pipe.
ask() {
  local answer=""
  if [[ -z $yes ]]; then
    read -r -p "$1" answer </dev/tty || fail "there is no terminal to ask on. Add --yes to take the defaults"
  fi
  printf '%s' "$answer"
}
# The free space where a folder is, or will be.
free() {
  local at=$1
  while [[ ! -e $at ]]; do at=$(dirname "$at"); done
  df -B1 --output=avail,target "$at" | awk 'NR==2 {printf "%.0f GB free on %s", $1 / 1e9, $2}'
}

[[ $EUID -eq 0 ]] || fail "run this with sudo"
for tool in python3 curl docker systemctl ss; do command -v "$tool" >/dev/null || fail "$tool is missing"; done
docker compose version >/dev/null 2>&1 || fail "the Docker Compose plugin is missing (package docker-compose-plugin or docker-compose-v2)"
docker info >/dev/null 2>&1 || fail "Docker isn't running"
python3 -c 'import sys, tarfile; sys.exit(not (sys.version_info >= (3, 11) and hasattr(tarfile, "data_filter")))' \
  || fail "Python 3.11.4 or newer is needed (Ubuntu 24.04 or later)"
case "$(uname -m)" in x86_64 | aarch64) ;; *) fail "$(uname -m) is not supported" ;; esac

env_file=/etc/mote/mote.env
if [[ -f $env_file ]]; then
  setting() { sed -n "s/^$1=//p" "$env_file"; }
  [[ -z $port || $port == "$(setting MOTE_PORT)" ]] || fail "Mote is set to port $(setting MOTE_PORT). Change MOTE_PORT in $env_file and run: sudo motectl apply"
  [[ -z $library ]] || fail "the library is set up already. Use: sudo motectl library on, off or move"
  [[ -z $mirror && -z $network ]] || fail "change that in $env_file, then run: sudo motectl apply"
  port=$(setting MOTE_PORT)
else
  port=${port:-8430}
fi
if ! [[ $port =~ ^[0-9]+$ ]] || ((port < 1 || port > 65535)); then fail "invalid port: $port"; fi

ours=$(docker ps --filter label=com.docker.compose.project=mote --filter label=com.docker.compose.service=app --format '{{.Ports}}')
if [[ $ours != *":$port->"* ]] && [[ -n $(ss -Hltn "sport = :$port") ]]; then
  fail "port $port is already in use: $(ss -Hltnp "sport = :$port" | head -1 | sed 's/.*users:/users:/'). Pick another with --port"
fi

if [[ ! -f $env_file ]]; then
  [[ -n $user && $user != root ]] || fail "say which user Mote runs as: --user NAME. It keeps its large files in that user's home folder"
  uid=$(id -u "$user") gid=$(id -g "$user") || fail "there is no user $user"
  home=$(getent passwd "$user" | cut -d: -f6)
  [[ $uid -ne 0 && -d $home ]] || fail "$user has no home folder to use"
  # A leading ~ is that user's home folder, also when it was typed as an answer.
  # shellcheck disable=SC2088
  place() { case "$1" in "~") printf '%s' "$home" ;; "~/"*) printf '%s' "$home/${1:2}" ;; /*) printf '%s' "$1" ;; *) fail "$1 has to be a full path" ;; esac; }

  mirror=$(place "${mirror:-$home/mote/mirror}")
  if [[ -z $library ]]; then
    echo "The library is an offline Wikipedia of about 49 GB. Updating it needs room for two copies for a while."
    echo "Nothing is downloaded now. Mote asks again, with the exact size, before the first download."
    echo "The default folder has $(free "$home")."
    library=$(ask "Press Enter to use $home/mote/library, or type another folder, or off: ")
  fi
  case "$library" in [yY] | [yY][eE][sS]) library="" ;; [nN] | [nN][oO]) library=off ;; esac
  if [[ $library != off ]]; then library=$(place "${library:-$home/mote/library}"); fi
  if [[ -n $network ]]; then docker network inspect "$network" >/dev/null 2>&1 || fail "Docker has no network called $network"; fi

  cat <<EOF

This is what will be set up:

  App files    $mirror  ($(free "$mirror"))
  Library      $(if [[ $library == off ]]; then echo off; else echo "$library  ($(free "$library"))"; fi)
  Settings     /etc/mote
  Database     /var/lib/mote, with its backups
  Program      /opt/mote, /usr/local/bin/motectl and two systemd timers
  Address      127.0.0.1:$port${network:+, and http://mote:8430 on the Docker network $network}
  Runs as      $user ($uid:$gid), in Docker

EOF
  answer=$(ask "Go on? [y/N] ")
  [[ -n $yes || $answer == [yY]* ]] || fail "nothing was changed"

  install -d -m 755 /etc/mote /etc/mote/apps /etc/mote/libraries
  install -d -m 750 -g "$gid" /etc/mote/private
  cat >"$env_file" <<EOF
# Mote's settings. All of them are described in docs/DEPLOY.md. After a change, run: sudo motectl apply
MOTE_PORT=$port
MOTE_UID=$uid
MOTE_GID=$gid
MOTE_MIRROR=$mirror
# Change these two with: sudo motectl library on, off or move
MOTE_LIBRARY=$([[ $library == off ]] || printf '%s' "$library")
MOTE_LIBRARY_ON=$([[ $library == off ]] && echo off || echo on)
MOTE_PROXY_NETWORK=$network
MOTE_REPO=$repo
MOTE_API=$api
EOF
  chmod 644 "$env_file"
fi

if [[ -x /opt/mote/current/motectl ]]; then
  installed=$(basename "$(readlink -f /opt/mote/current)")
  echo "Mote $installed is installed. Checking it."
  exec /opt/mote/current/motectl install --version "$installed" --image unused --bundle /dev/null
fi

work=$(mktemp -d)
trap 'rm -rf "${work:?}"' EXIT
get() { curl -fsSL --retry 3 -H "Accept: $2" -o "$3" "$1"; }

if [[ -n $version ]]; then
  get "$api/repos/$repo/releases/tags/v$version" application/vnd.github+json "$work/api.json" || fail "there is no release v$version of $repo"
else
  get "$api/repos/$repo/releases/latest" application/vnd.github+json "$work/api.json" || fail "could not find a release of $repo"
fi
asset() { python3 -c 'import json,sys; print(next(a["url"] for a in json.load(open(sys.argv[1]))["assets"] if a["name"]==sys.argv[2]))' "$work/api.json" "$1"; }
get "$(asset release.json)" application/octet-stream "$work/release.json"
get "$(asset mote-host.tar.gz)" application/octet-stream "$work/host.tar.gz"
field() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$work/release.json" "$1"; }
echo "$(field hostSha256)  $work/host.tar.gz" | sha256sum --check --quiet || fail "the download doesn't match its checksum"

mkdir "$work/host"
tar -xzf "$work/host.tar.gz" -C "$work/host" --no-same-owner
[[ -f /etc/mote/services.ini ]] || install -m 644 "$work/host/services.example.ini" /etc/mote/services.ini
python3 "$work/host/motectl" install --version "$(field version)" --image "$(field image)" --bundle "$work/host.tar.gz"
ln -sfn /opt/mote/current/motectl /usr/local/bin/motectl
systemctl start --no-block mote.service
cat <<EOF

Mote is installed. It is reading GitHub and filling the mirror now.
Next, in this order:

  1. Name your services in /etc/mote/services.ini
  2. Publish Mote on your tailnet. docs/DEPLOY.md has the exact lines for Caddy and for Tailscale Serve. Don't use Funnel.
EOF
