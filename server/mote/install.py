"""Writes the script behind `curl … | bash`.

The script downloads from this server, checks the file, and hands over to the app's own installer. The checksum is written into the
script, so the file has to be exactly the one Mote mirrored. Everything goes into the home folder, which is what SteamOS and Bazzite
need. bash runs the script, so it doesn't matter which shell the line is pasted into.
"""

from __future__ import annotations

import re
from shlex import quote
from typing import Any

from .manifest import App

HOST = re.compile(r"[A-Za-z0-9]([A-Za-z0-9.-]{0,250}[A-Za-z0-9])?(:\d{1,5})?|\[[0-9a-fA-F:]+\](:\d{1,5})?")

START = """\
#!/usr/bin/env bash
# Installs @NAME@ @VERSION@ from Mote. It uses no root, unless a line below says sudo.
set -euo pipefail

say() { printf '%s\\n' "$*"; }
fail() { printf 'error: %s\\n' "$*" >&2; exit 1; }

# Only ever removes the folder mktemp made.
clean() {
  case "${work:-}" in
    "$HOME"/Applications/.mote.??????) rm -rf -- "${work:?}" ;;
  esac
}

# In a function, so nothing runs if the script arrives only in part.
main() {
  local store=@STORE@@STEAM@ free
  while [ $# -gt 0 ]; do
    case "$1" in
@OPTIONS@
      *) fail "unknown option: $1" ;;
    esac
  done
@USER@
  for tool in curl sha256sum @TOOLS@; do
    command -v "$tool" >/dev/null 2>&1 || fail "$tool is missing"
  done
@ARCH@
  mkdir -p "$HOME/Applications"
  # Not in /tmp: on SteamOS and Bazzite that is a small disk in memory.
  work=$(mktemp -d "$HOME/Applications/.mote.XXXXXX")
  trap clean EXIT
  free=$(df -Pk "$work" | awk 'NR==2 {print $4}')
  [ "$free" -gt @NEED@ ] || fail "about @NEED_MB@ MB of free space is needed in $HOME/Applications"

  say "Downloading @NAME@ @VERSION@"
  curl -fL --retry 3 --progress-bar -o "$work/$file" "$store/files/@ID@/@VERSION@/$file" || fail "the download failed"
  printf '%s  %s\\n' "$sum" "$work/$file" | sha256sum -c --quiet - >/dev/null 2>&1 || fail "the file doesn't match its checksum. Nothing was installed"
"""
END = """
  @AFTER@
}

main "$@"
"""

ARCHIVE = """
  tar -xzf "$work/$file" -C "$work"
  # The app's own installer. Its input is closed, because the rest of this script is on it.
  bash "$work"/@INSTALLER@ $steam </dev/null
"""
SCRIPT = """
  # The app's own installer, told to use this server.
  curl -fsSL --retry 3 -o "$work/install.sh" "$store/files/@ID@/@VERSION@/"@SCRIPT@ || fail "the installer could not be downloaded"
  printf '%s  %s\\n' @SCRIPT_SUM@ "$work/install.sh" | sha256sum -c --quiet - >/dev/null 2>&1 || fail "the installer doesn't match its checksum"
  env @SOURCE@="$store/files/@ID@/@VERSION@" bash "$work/install.sh" </dev/null
"""
FOLDER = """
  tar -xzf "$work/$file" -C "$work"
  local data="${XDG_DATA_HOME:-$HOME/.local/share}" old="" place
  place=@PLACE@/@FOLDER@
  if [ -e "$place" ]; then
    old="$work/old"
    mv "$place" "$old"
  fi
  mkdir -p "$data/applications"
  mv "$work"/@ROOT@ "$place" || { [ -z "$old" ] || mv "$old" "$place"; fail "could not write $place"; }
  mkdir -p "$HOME/.local/bin"
  ln -sfn "$place"/@PROGRAM@ "$HOME/.local/bin"/@PROGRAM@
@ENTRY@
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$data/applications" >/dev/null 2>&1 || true
  say "@NAME@ is in $place and in your app menu."
@LIBRARY@"""
# The archive brings a menu entry, which only needs the right paths.
OWN_ENTRY = """\
  sed -E -e "s|^(Try)?Exec=[^ ]+|\\\\1Exec=$place"/@PROGRAM@"|" -e "s|^Icon=.*|Icon=$place"/@ICON@"|" \\
    "$place"/@DESKTOP@ >"$data/applications/$(basename @DESKTOP@)\""""
NEW_ENTRY = """\
  printf '[Desktop Entry]\\nType=Application\\nName=%s\\nComment=%s\\nExec="%s"\\nIcon=%s\\nTerminal=false\\nCategories=%s\\nStartupWMClass=%s\\n' \\
    @QNAME@ @QTAGLINE@ "$place"/@PROGRAM@ "$place"/@ICON@ @CATEGORIES@ @PROGRAM@ >"$data/applications/"@ENTRY_ID@.desktop"""
# Said last, so it isn't missed. The app is installed either way.
MISSING = """\
  case "$(ldconfig -p 2>/dev/null || true)" in *@LIBRARY_FILE@*) ;; *) say @LIBRARY_HELP@ ;; esac
"""
APPIMAGE = """
  local place="$HOME/Applications"/@FOLDER@ data="${XDG_DATA_HOME:-$HOME/.local/share}" start icon
  mkdir -p "$place" "$data/applications" "$data/icons"
  chmod +x "$work/$file"
  # The picture is behind one or more links, and each has to be unpacked by its own name.
  (
    cd "$work"
    step=.DirIcon
    for _ in 1 2 3 4; do
      "./$file" --appimage-extract "$step" >/dev/null 2>&1 || break
      [ -L "squashfs-root/$step" ] || break
      step="$(dirname "$step")/$(readlink "squashfs-root/$step")"
      step=${step#./}
    done
    cp -L squashfs-root/.DirIcon "$data/icons/"@ID@.png
  ) 2>/dev/null || true
  mv -f "$work/$file" "$place"/@FOLDER@.AppImage
  start="\\"$place"/@FOLDER@".AppImage\\""
  # AppImages need FUSE 2, which newer systems leave out. Without it they can unpack themselves instead.
  case "$(ldconfig -p 2>/dev/null)" in *libfuse.so.2*) ;; *) start="env APPIMAGE_EXTRACT_AND_RUN=1 $start" ;; esac
  icon="$data/icons/"@ID@.png
  printf '[Desktop Entry]\\nType=Application\\nName=%s\\nComment=%s\\nExec=%s\\nIcon=%s\\nTerminal=false\\nCategories=Utility;\\n' \\
    @QNAME@ @QTAGLINE@ "$start" "$icon" >"$data/applications/"@ID@.desktop
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$data/applications" >/dev/null 2>&1 || true
  say "@NAME@ is in $place and in your app menu."
"""
BINARY = """
  chmod +x "$work/$file"
  say "The next step asks for your password."
  @RUN@
"""


class NotInstallable(Exception):
    pass


def store_address(host: str, proto: str) -> str:
    """The address the script was asked for, so no host name is written down anywhere. It goes into a script, so it is checked."""
    if not HOST.fullmatch(host):
        raise NotInstallable("the address of this server is not usable")
    return f"{'https' if proto == 'https' else 'http'}://{host}"


def script(app: App, summary: dict[str, Any], support: dict[str, str], store: str) -> str:
    """`support` holds the checksums of mirrored files that aren't offered by themselves, such as an installer."""
    how = app.install
    if how is None:
        raise NotInstallable(f"{app.name} has no installer for Linux")
    kind = how["type"]
    # The line that has the file, at its current version.
    for line, offered in zip(app.lines, summary["lines"], strict=True):
        if offered["version"] and (kind == "binary" or how["file"] in {s.name for s in line.files}):
            break
    else:
        raise NotInstallable(f"{app.name} has no release to install")
    version = offered["version"]
    here = {f["name"]: f for f in offered["files"] if f["mirrored"]}

    def named(pattern: str, **more: str) -> str:
        for key, value in {"version": version, **more}.items():
            pattern = pattern.replace("{" + key + "}", value)
        return pattern

    steam = "Options: --restart-steam closes and restarts Steam, so the app appears in it at once."
    options = [f"      -h | --help) say {quote(steam if how.get('steam') else 'There are no options.')}; exit 0 ;;"]
    if how.get("steam"):
        options.append("      --restart-steam) steam=--restart-steam; shift ;;")
    if kind == "binary":
        cases, sizes = [], [0]
        for machine, arch in how["arch"].items():
            file = here.get(named(how["file"], arch=arch))
            if file:
                sizes.append(file["size"])
                cases.append(f"    {machine}) file={quote(file['name'])} sum={file['sha256']} ;;")
        if not cases:
            raise NotInstallable(f"{app.name} isn't on this server yet")
        arch_check = "\n".join(['  local file sum', '  case "$(uname -m)" in', *cases, '    *) fail "there is no build for $(uname -m)" ;;', "  esac"])
        size = max(sizes)
    else:
        file = here.get(named(how["file"]))
        if file is None:
            raise NotInstallable(f"{app.name} isn't on this server yet")
        arch_check = f"  local file={quote(file['name'])} sum={file['sha256']}"
        if file["arch"] == "x86_64":
            arch_check = f'  [ "$(uname -m)" = x86_64 ] || fail {quote(app.name + " needs an x86_64 computer")}\n{arch_check}'
        size = file["size"]
    body = {"archive": ARCHIVE, "script": SCRIPT, "folder": FOLDER, "appimage": APPIMAGE, "binary": BINARY}[kind]
    need = size * (2 if kind in {"binary", "appimage"} else 6) // 1000
    root = '  [ "$(id -u)" != 0 ] || fail "run this as yourself, not as root. It installs into your home folder"'
    values = {
        "NAME": app.name, "VERSION": version, "ID": app.id, "STORE": quote(store), "OPTIONS": "\n".join(options),
        "STEAM": ' steam=""' if how.get("steam") else "", "USER": root if kind != "binary" else "",
        "TOOLS": {"binary": "sudo", "appimage": "awk"}.get(kind, "tar gzip awk"), "ARCH": arch_check,
        "NEED": str(need), "NEED_MB": str(max(1, need // 1000)),
        "AFTER": f"say {quote(named(how['after']))}" if how.get("after") else "say Done.", "QNAME": quote(app.name), "QTAGLINE": quote(app.tagline),
    }
    if kind == "archive":
        values["INSTALLER"] = quote(how["installer"])
    elif kind == "folder":
        values |= {k.upper(): quote(named(how[k])) for k in ("folder", "root", "program", "icon")}
        values["PLACE"] = '"$data"' if how.get("place") == "data" else '"$HOME/Applications"'
        if "entry" in how:
            values |= {"ENTRY_ID": quote(how["entry"]["id"]), "CATEGORIES": quote(how["entry"]["categories"])}
            body = body.replace("@ENTRY@", NEW_ENTRY)
        else:
            values["DESKTOP"] = quote(named(how["desktop"]))
            body = body.replace("@ENTRY@", OWN_ENTRY)
        library = how.get("library")
        body = body.replace("@LIBRARY@", MISSING if library else "")
        if library:
            values |= {"LIBRARY_FILE": quote(library["file"]), "LIBRARY_HELP": quote(library["help"])}
    elif kind == "appimage":
        values["FOLDER"] = quote(how["folder"])
    elif kind == "script":
        if how["script"] not in support:
            raise NotInstallable(f"{app.name}'s installer isn't on this server yet")
        values |= {"SCRIPT": quote(how["script"]), "SCRIPT_SUM": support[how["script"]], "SOURCE": how["source"]}
    else:
        values["RUN"] = " ".join('"$work/$file"' if part == "{file}" else quote(part) for part in how["run"]) + " </dev/tty"
    return re.sub(r"@([A-Z_]+)@", lambda m: values[m[1]], START + body + END)
