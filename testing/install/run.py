#!/usr/bin/env python3
"""Pastes every install command from Mote into clean Linux containers, under bash and under fish, with the real files.

Needs Docker and a network for the files, which are kept in --files and checked against the checksums GitHub gave.

    python testing/install/run.py [--files DIR] [--only APP ...] [--system arch ...]
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "testing"), str(ROOT / "server")]
SYSTEMS = {"arch": "archlinux:latest", "ubuntu": "mote-install-ubuntu", "fedora": "fedora:43"}
# Ubuntu comes without curl, and the app page says so.
UBUNTU = """FROM ubuntu:24.04
RUN --mount=type=secret,id=ca,target=/run/ca.crt,mode=0444 set -e; if [ -s /run/ca.crt ]; then \\
    sed -i "s|http://|https://|" /etc/apt/sources.list.d/ubuntu.sources; echo 'Acquire::https::CAInfo "/run/ca.crt";' >/etc/apt/apt.conf.d/90ca; fi; \\
  chmod 1777 /tmp; apt-get update -q; apt-get install -yq --no-install-recommends curl ca-certificates
"""
FISH = "https://github.com/fish-shell/fish-shell/releases/download/4.2.1/fish-4.2.1-linux-x86_64.tar.xz"
PORT = 8440

# What has to be true afterwards: a menu entry whose program and icon exist, nothing left behind, nothing outside the home folder.
CHECK = r"""
set -u
app=$1 bad=0
no() { echo "NOT OK: $*"; bad=1; }
entries=$(find "$HOME/.local/share/applications" -name '*.desktop' -newer "$HOME/.before" 2>/dev/null)
[ -n "$entries" ] || no "no menu entry"
for entry in $entries; do
  start=$(sed -n 's/^Exec=//p' "$entry" | head -1)
  program=""
  eval "set -- $start"
  for part in "$@"; do case "$part" in /*) program=$part; break ;; esac; done
  [ -x "$program" ] || no "$entry starts $program, which isn't there"
  icon=$(sed -n 's/^Icon=//p' "$entry" | head -1)
  case "$icon" in /*) [ -s "$icon" ] || no "the icon $icon isn't there" ;; esac
  echo "$(basename "$entry"): $program"
done
left=$(find "$HOME/Applications" -maxdepth 1 -name '.mote.*' 2>/dev/null)
[ -z "$left" ] || no "left behind: $left"
exit $bad
"""


def sh(*args: str, check: bool = True, **more: object) -> subprocess.CompletedProcess[str]:
    done = subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False, **more)  # type: ignore[call-overload]
    if check and done.returncode:
        raise SystemExit(f"FAILED: {' '.join(args)[:200]}\n{done.stdout[-3000:]}")
    return done  # type: ignore[no-any-return]


def fetch(url: str, target: Path, digest: str | None = None) -> None:
    """Downloads once. A file that is already there still has to match."""
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(target.name + ".part")
        sh("curl", "-fsSL", "--retry", "3", "-o", str(part), url)
        part.rename(target)
    if digest and hashlib.sha256(target.read_bytes()).hexdigest() != digest:
        raise SystemExit(f"FAILED: {target} doesn't have the checksum GitHub gave")


def fill(state: Path, files: Path) -> list[str]:
    """Mote's own state from recorded releases, with the real files behind every command."""
    import serve
    from mote.config import Config
    from mote.db import Store
    from mote.files import read_json
    from mote.manifest import load_apps
    from mote.sync import Sync

    serve.prepare(state)
    config = Config.load()
    apps = [a for a in load_apps(config.catalogue)[0] if a.install and a.install["type"] != "binary"]
    shown = {a["id"]: a for a in read_json(config.data / "catalogue.json", {"apps": []})["apps"]}
    raws = Store(config.db)
    jobs = []
    for app in apps:
        assert app.install
        for line in app.lines:
            offered = next(ln for ln in shown[app.id]["lines"] if ln["label"] == line.label)
            wanted = {app.install["file"].replace("{version}", offered["version"]), *(f.name for f in line.files if f.support)}
            for raw in raws.releases(line.repo.lower()):
                for a in raw["assets"]:
                    here = config.mirror / app.id / offered["version"] / a["name"]
                    if a["name"] in wanted and here.exists() and offered["version"] in raw["tag"]:
                        digest = (a.get("digest") or "").removeprefix("sha256:") or None
                        jobs.append((a["url"], files / app.id / offered["version"] / a["name"], digest, here))
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda j: fetch(*j[:3]), jobs))
    for _, source, _, here in jobs:
        here.unlink()
        os.link(source, here) if source.stat().st_dev == here.parent.stat().st_dev else here.write_bytes(source.read_bytes())
    assert Sync
    return [a.id for a in apps]


def try_system(system: str, apps: list[str], fish: Path) -> list[str]:
    name, report = f"mote-install-{system}-{os.getpid()}", []
    sh("docker", "run", "-d", "--rm", "--name", name, "--network", "host", "-v", f"{fish}:/usr/local/bin/fish:ro", SYSTEMS[system], "sleep", "3600")
    try:
        for shell in ("bash", "fish"):
            sh("docker", "exec", name, "useradd", "--create-home", "--shell", "/bin/bash", f"with-{shell}")

        def one(shell: str) -> list[str]:
            run = ["docker", "exec", "-u", f"with-{shell}", "-w", f"/home/with-{shell}", "-e", f"HOME=/home/with-{shell}", name]
            lines = []
            for app in apps:
                for turn in ("first", "again"):
                    started = time.time()
                    sh(*run, "sh", "-c", 'touch "$HOME/.before"; sleep 0.05')
                    done = sh(*run, shell, "-c", f"curl -fsSL http://127.0.0.1:{PORT}/install/{app} | bash", check=False)
                    after = sh(*run, "bash", "-c", CHECK, "check", app, check=False)
                    good = done.returncode == 0 and after.returncode == 0
                    lines.append(f"{'ok ' if good else 'BAD'} {system:7} {shell:5} {app:16} {turn} {time.time() - started:4.1f}s")
                    if not good or turn == "first":
                        lines += [f"      {ln}" for ln in (done.stdout.replace("\r", "\n").splitlines()[-8:] if not good else []) + after.stdout.splitlines()]
            return lines

        with ThreadPoolExecutor(2) as pool:
            for lines in pool.map(one, ("bash", "fish")):
                report += lines
    finally:
        sh("docker", "kill", name, check=False)
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--files", type=Path, default=ROOT / ".state" / "install-files")
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--system", nargs="*", default=list(SYSTEMS))
    given = parser.parse_args()
    state = Path(tempfile.mkdtemp(prefix="mote-install-"))
    os.environ |= {"MOTE_STATE": str(state), "MOTE_VERSION": "0.1.0"}
    apps = [a for a in fill(state, given.files) if not given.only or a in given.only]
    fetch(FISH, given.files / "fish.tar.xz")
    sh("tar", "-xJf", str(given.files / "fish.tar.xz"), "-C", str(given.files))
    if "ubuntu" in given.system:
        proxy, ca = os.environ.get("HTTPS_PROXY"), os.environ.get("SSL_CERT_FILE")
        extra = ["--build-arg", "HTTPS_PROXY", "--secret", f"id=ca,src={ca}"] if proxy and ca else ["--secret", "id=ca,src=/dev/null"]
        sh("docker", "build", "-q", "--network", "host", *extra, "-t", SYSTEMS["ubuntu"], "-", input=UBUNTU)
    import uvicorn
    from mote.app import create_app

    server = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=PORT, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.1)
    bad = False
    with ThreadPoolExecutor(3) as pool:
        for lines in pool.map(lambda system: try_system(system, apps, (given.files / "fish").resolve()), given.system):
            print("\n".join(lines), flush=True)
            bad |= any(ln.startswith("BAD") for ln in lines)
    server.should_exit = True
    print("FAILED" if bad else "all passed")
    return bad


if __name__ == "__main__":
    sys.exit(main())
