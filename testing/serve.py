"""Runs Mote on this computer with real, recorded data and no network, for development, browser tests and screenshots.

    python testing/serve.py [port] [--state DIR] [--library FILE.zim | --no-library] [--slow SECONDS] [--login]

Files in the mirror have the right names and sizes but are empty, so nothing large is stored. Everything is made again at each start.
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "server")]

SERVICES = """
[trailnet]
name = TrailNet
open = http://trailnet.test
check = http://127.0.0.1:8420/health
group = mine
app = trailnet
[lightcone-server]
name = Lightcone Server
open = http://lightcone.test
check = http://127.0.0.1:8650/
group = mine
app = lightcone-server
[plex]
name = Plex
open = http://plex.test
check = http://127.0.0.1:32400/identity
group = other
text = Films and series
[portainer]
name = Portainer
open = http://portainer.test
check = http://127.0.0.1:9000/
group = other
text = Containers
[fireshare]
name = Fireshare
open = http://fireshare.test
check = http://127.0.0.1:8080/
group = other
text = Shared clips
[old]
name = Old Wiki
open = http://old.test
check = http://127.0.0.1:8099/
[nas]
name = NAS
open = http://nas.test
group = other
text = Files
"""

# Stand-ins for the icons motectl fetches: one that is light, one that is black, and the rest have none.
ICONS = {
    "plex": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><path fill="#e5a00d" d="M2 0h2l3 4-3 4H2l3-4z"/></svg>',
    "portainer": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><path d="M1 1h6v6H1z"/></svg>',
}


def stamp(**ago: float) -> str:
    return (datetime.now(UTC) - timedelta(**ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def prepare(state: Path, mirror: bool = True) -> None:
    """The state a server has after its first sync."""
    from github import FakeGitHub
    from mote import docs
    from mote.catalogue import pick, releases_of
    from mote.config import Config
    from mote.db import Store, migrate
    from mote.files import write_bytes, write_json
    from mote.github import GitHub
    from mote.manifest import load_apps
    from mote.sync import Sync

    config = Config.load()
    for folder in (config.mirror, config.control, config.status, config.etc):
        folder.mkdir(parents=True, exist_ok=True)
    migrate(config.db)
    store = Store(config.db)
    now = datetime(2026, 12, 23, 18, 20, tzinfo=UTC).timestamp()
    sync = Sync(config, store, GitHub(config, store, FakeGitHub().client(), lambda: now), lambda: now)
    sync.read_github()
    apps, _ = load_apps(config.catalogue)
    sync.pictures.sync(apps)
    if mirror:
        for app in apps:
            for line in app.lines:
                raws = store.releases(line.repo.lower())
                for release in pick(line, releases_of(line, raws), now, count=config.mirror_versions):
                    for a in release.assets:
                        path = config.mirror / app.id / str(release.version) / a.name
                        path.parent.mkdir(parents=True, exist_ok=True)
                        with open(path, "wb") as f:
                            f.truncate(a.size)
                        store.save_mirrored(app.id, str(release.version), a.name, a.size, a.digest or "0" * 64, "SHA256SUMS" if a.digest else None, int(now))
    write_json(config.data / "sync.json", {"syncedAt": stamp(minutes=4), "checkedAt": stamp(minutes=4), "problems": [], "failed": [], "mirrorProblems": []})
    write_json(config.data / "worker.json", {"at": stamp()})
    sync.publish()
    docs.build(config)
    write_bytes(config.etc / "services.ini", SERVICES.encode())
    for i, icon in enumerate(ICONS.values()):
        write_bytes(config.status / "icons" / f"{i:032x}.svg", icon.encode())
    write_json(config.status / "icons.json", {name: {"file": f"{i:032x}.svg"} for i, name in enumerate(ICONS)})
    write_json(config.status / "folders.json", {"mirror": "/home/me/mote/mirror", "library": "/home/me/mote/library"})
    write_json(config.status / "docker.json", {"root": "/var/lib/docker", "used": 6_400_000_000, "free": 41_000_000_000})


def keep_checking(state: Path) -> None:
    """What the probe on the host, the worker and the librarian write once a minute."""
    from mote.files import write_json

    since, down = stamp(days=3), stamp(minutes=43)
    while True:
        up = {"state": "up", "at": stamp(seconds=20), "since": since, "ms": 12}
        write_json(state / "status" / "services.json", {
            "old": {"state": "down", "at": stamp(seconds=20), "since": down, "why": "Connection refused", "missing": 0, "gone": True},
            "paperless.test": up, "trailnet": up, "plex": up, "portainer": up,
            "fireshare": {"state": "down", "at": stamp(seconds=20), "since": down, "why": "Connection refused", "ms": None},
        })
        write_json(state / "status" / "detected.json", {"paperless.test": {"name": "Paperless", "open": "http://paperless.test", "check": "http://127.0.0.1:8010/"}})
        write_json(state / "data" / "worker.json", {"at": stamp()})
        write_json(state / "data" / "shelf.json", {"at": stamp(), "available": True, "disk": {"free": 780_000_000_000, "total": 1_000_000_000_000}})
        time.sleep(50)


def shelve(state: Path, zim: Path, port: int) -> subprocess.Popen[bytes]:
    """Starts kiwix-serve with one file, as if it had been downloaded."""
    from mote.config import Config
    from mote.shelf import MARKER, Shelf

    config = Config.load()
    config.library.mkdir(parents=True, exist_ok=True)
    (config.library / MARKER).touch()
    name = "wikipedia_en_all_nopic_2026-06.zim"
    shutil.copyfile(zim, config.library / name)
    import httpx

    shelf = Shelf(config, httpx.Client())
    shelf.save("wikipedia-en", file=name, edition="2026-06", size=zim.stat().st_size, checkedAt=stamp(days=2))
    shelf.catalogue([name])
    program = os.environ.get("MOTE_KIWIX_SERVE") or "kiwix-serve"
    return subprocess.Popen(
        [program, "--port", str(port), "--address", "127.0.0.1", "--library", str(config.library / "library.xml")], stdout=subprocess.DEVNULL,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("port", type=int, nargs="?", default=8430)
    parser.add_argument("--state", type=Path)
    parser.add_argument("--library", type=Path)
    parser.add_argument("--no-library", action="store_true")
    parser.add_argument("--slow", type=float, default=0, help="seconds to wait before every library answer")
    parser.add_argument("--login", action="store_true", help="with a stand-in login server, so Settings asks who you are")
    given = parser.parse_args()
    state = given.state or Path(tempfile.mkdtemp(prefix="mote-dev-"))
    os.environ |= {"MOTE_STATE": str(state), "MOTE_VERSION": os.environ.get("MOTE_VERSION", "0.1.0"), "MOTE_KEEP_FREE_GB": "20"}
    if given.login:
        from login import FakeLogin

        issuer = f"http://127.0.0.1:{given.port + 2000}"
        FakeLogin(issuer).serve(given.port + 2000)
        os.environ |= {"MOTE_LOGIN": issuer, "MOTE_ADDRESS": f"http://127.0.0.1:{given.port}"}
    kiwix = None
    if not given.no_library:
        os.environ["MOTE_KIWIX"] = f"http://127.0.0.1:{given.port + 1000}"
    prepare(state)
    if not given.no_library:
        zim = given.library
        if zim is None:
            from library import make

            zim = make(state / "small.zim")
        kiwix = shelve(state, zim, given.port + 1000)
    import uvicorn
    from mote import library
    from mote.app import create_app

    if given.slow:
        original = library.Libraries._get

        async def later(self: library.Libraries, path: str, params: object, seconds: float) -> object:
            import asyncio

            await asyncio.sleep(given.slow)
            return await original(self, path, params, seconds)  # type: ignore[arg-type]
        library.Libraries._get = later  # type: ignore[method-assign,assignment]
    threading.Thread(target=keep_checking, args=(state,), daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    started = time.strftime("%H:%M")
    print(f"Mote with recorded data at http://127.0.0.1:{given.port}, since {started}", flush=True)
    try:
        uvicorn.run(create_app(), host="127.0.0.1", port=given.port, log_level="warning", access_log=False)
    finally:
        if kiwix:
            kiwix.terminate()
        if given.state is None:
            shutil.rmtree(state, ignore_errors=True)


if __name__ == "__main__":
    main()
