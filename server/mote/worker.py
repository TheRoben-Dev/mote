"""The two background programs. Each does one round, waits, and stops cleanly when Docker asks it to."""

from __future__ import annotations

import logging
import signal
import threading
import time

import httpx

from .config import Config
from .db import Store
from .files import now_iso, write_json
from .github import GitHub
from .shelf import Shelf
from .sync import Sync

log = logging.getLogger("mote.worker")
PEEK = 5.0


def stopper() -> threading.Event:
    event = threading.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: event.set())
    return event


def heartbeat(config: Config, stop: threading.Event) -> None:
    """Its own thread, so a long download doesn't look like a dead worker."""
    def beat() -> None:
        while not stop.is_set():
            write_json(config.data / "worker.json", {"at": now_iso()})
            stop.wait(60)
    threading.Thread(target=beat, daemon=True).start()


def sync_forever(config: Config, stop: threading.Event | None = None) -> None:
    stop = stop or stopper()
    store = Store(config.db)
    with httpx.Client(headers={"User-Agent": config.user_agent}, follow_redirects=True, timeout=30) as client:
        sync = Sync(config, store, GitHub(config, store, client))
        heartbeat(config, stop)
        # First of all, so an update of Mote shows its new catalogue even without a network.
        sync.publish()
        request, last = config.control / "sync", 0.0
        while not stop.is_set():
            asked = request.exists()
            if asked or time.monotonic() - last > config.sync_minutes * 60 or not last:
                try:
                    sync.run(stop.is_set)
                except Exception:
                    log.exception("this sync failed, and the next one starts from the beginning")
                last = time.monotonic()
                # Removed last: the page shows "Checking" for as long as it's there.
                if asked:
                    request.unlink(missing_ok=True)
            stop.wait(PEEK)


def keep_library(config: Config, stop: threading.Event | None = None) -> int:
    stop = stop or stopper()
    with httpx.Client(headers={"User-Agent": config.user_agent}) as client:
        shelf = Shelf(config, client)
        while not stop.is_set():
            try:
                shelf.run(stop.is_set)
            except Exception:
                log.exception("this round of the library failed")
            if not shelf.available():
                # A container sees a disk that is mounted later only after a restart. Docker starts this one again.
                log.error("the library folder isn't there. Its disk may not be mounted")
                stop.wait(30)
                return 1
            stop.wait(PEEK)
    return 0
