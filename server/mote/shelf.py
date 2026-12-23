"""Keeps library files up to date: finds a new edition, downloads it, proves that it opens and searches, and only then switches.

This runs in its own container, next to kiwix-serve, because the library folder may be on a disk of its own. If that disk is missing,
these two stop and the rest of Mote doesn't notice.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import time
import uuid
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote, urljoin
from xml.sax.saxutils import quoteattr

import httpx

from .config import Config
from .files import now_iso, read_json, write_bytes, write_json
from .manifest import Library, load_libraries
from .mirror import HEX, sha256_file

log = logging.getLogger("mote.shelf")
MARKER = ".mote-library"  # Made by the installer. An empty mount point doesn't have it.
PARTIAL = ".partial"
MONTH = 30 * 24 * 3600
RETRY = 6 * 3600
MIB = 1 << 20
ZIM = b"ZIM\x04"


class ShelfError(Exception):
    pass


class Withdrawn(ShelfError):
    """The source no longer has the edition that was being downloaded."""


class Interrupted(ShelfError):
    """Worth trying again soon."""


def book_id(path: Path) -> str:
    """The id in the file's own header. Raises if it isn't a ZIM file."""
    with open(path, "rb") as f:
        head = f.read(24)
    if len(head) < 24 or head[:4] != ZIM:
        raise ShelfError(f"{path.name} isn't a ZIM file")
    return str(uuid.UUID(bytes=head[8:24]))


class Shelf:
    def __init__(self, config: Config, client: httpx.Client, clock: Callable[[], float] = time.time, patience: float = 180):
        self.config, self.client, self.clock, self.patience = config, client, clock, patience
        self.root = config.library
        self.state_file = config.data / "library.json"

    # State, which the web app reads

    def state(self) -> dict[str, dict[str, Any]]:
        found: dict[str, dict[str, Any]] = read_json(self.state_file, {})
        return found

    def save(self, name: str, **changes: Any) -> dict[str, Any]:
        state = self.state()
        entry = {**state.get(name, {}), **changes}
        state[name] = {k: v for k, v in entry.items() if v is not None}
        write_json(self.state_file, state)
        return state[name]

    def available(self) -> bool:
        return (self.root / MARKER).is_file() and os.access(self.root, os.W_OK)

    def beat(self) -> None:
        there = self.available()
        found = shutil.disk_usage(self.root) if there else None
        write_json(self.config.data / "shelf.json", {
            "at": now_iso(), "available": there, "disk": {"free": found.free, "total": found.total} if found else None,
            "limit": self.config.library_limit, "keepFree": self.config.keep_free,
        })

    # Finding

    def offer(self, lib: Library) -> dict[str, Any]:
        """The newest edition at the source, with its size and checksum."""
        before, after = lib.file.split("{edition}")
        try:
            page = self.client.get(lib.source, follow_redirects=True, timeout=30)
            page.raise_for_status()
            pattern = re.compile(rf"{re.escape(before)}(\d{{4}}-\d{{2}}){re.escape(after)}(?![\w.])")
            editions = {m[1]: m[0] for m in pattern.finditer(page.text)}
            if not editions:
                raise ShelfError(f"no {lib.file} at {lib.source}")
            edition = max(editions)
            url = urljoin(lib.source, editions[edition])
            head = self.client.head(url, follow_redirects=True, timeout=30, headers={"Accept-Encoding": "identity"})
            head.raise_for_status()
            sums = self.client.get(f"{url}.sha256", follow_redirects=True, timeout=30)
            sums.raise_for_status()
        except httpx.HTTPError as error:
            raise ShelfError(f"couldn't reach the source ({type(error).__name__})") from None
        match = HEX.search(sums.text[:10_000])
        size = int(head.headers.get("content-length") or 0)
        if not match or size <= 0:
            raise ShelfError("the source gives no size or checksum")
        return {"edition": edition, "file": editions[edition], "url": url, "size": size, "sha256": match[0].lower()}

    def room(self, offer: dict[str, Any]) -> str | None:
        """Why it doesn't fit, or None. The old edition stays until the new one works, so there has to be room for both."""
        partial = self.root / PARTIAL / offer["file"]
        left = offer["size"] - (partial.stat().st_size if partial.exists() else 0)
        if (self.root / offer["file"]).exists():
            return None
        used = sum(p.stat().st_size for p in self.root.glob("*.zim"))
        gb = 1e9
        if used + offer["size"] > self.config.library_limit:
            total = (used + offer["size"]) / gb
            return f"needs {total:.1f} GB while both editions are here, and the library's limit is {self.config.library_limit / gb:.0f} GB"
        free = shutil.disk_usage(self.root).free
        if free - left < self.config.keep_free:
            return f"needs {left / gb:.1f} GB, {free / gb:.1f} GB is free, and {self.config.keep_free / gb:.0f} GB has to stay free"
        return None

    # Downloading

    def download(self, lib: Library, offer: dict[str, Any], stop: Callable[[], bool]) -> bool:
        """False if it was told to stop. The part that is here is used next time."""
        target, partial = self.root / offer["file"], self.root / PARTIAL / offer["file"]
        if target.exists():
            return True
        partial.parent.mkdir(exist_ok=True)
        size, have = offer["size"], partial.stat().st_size if partial.exists() else 0
        if have > size:
            partial.unlink()
            have = 0
        headers = {"Accept-Encoding": "identity"} | ({"Range": f"bytes={have}-"} if have else {})
        if have < size:
            try:
                with self.client.stream("GET", offer["url"], headers=headers, follow_redirects=True, timeout=httpx.Timeout(30, read=120)) as response:
                    if response.status_code in (404, 410):
                        raise Withdrawn("the source has removed this edition, so the newest one is looked up again")
                    if response.status_code not in (200, 206):
                        raise ShelfError(f"the source answered {response.status_code}")
                    if response.status_code == 200:
                        have = 0
                    elif not response.headers.get("content-range", "").startswith(f"bytes {have}-"):
                        raise ShelfError("the source continued from the wrong place")
                    told = 0.0
                    with open(partial, "ab" if have else "wb") as f:
                        for chunk in response.iter_raw():
                            have += len(chunk)
                            if have > size:
                                f.close()
                                partial.unlink()
                                raise ShelfError("the download is larger than the source said")
                            f.write(chunk)
                            if time.monotonic() - told > 5:
                                told = time.monotonic()
                                f.flush()
                                self.save(lib.id, download={"edition": offer["edition"], "have": have, "size": size})
                                self.beat()
                            if stop():
                                return False
                            if have % (512 * MIB) < len(chunk) and shutil.disk_usage(self.root).free < self.config.keep_free:
                                raise ShelfError("the disk is filling up, so the download has paused")
            except httpx.HTTPError as error:
                raise Interrupted(f"the download was interrupted ({type(error).__name__})") from None
        if partial.stat().st_size != size:
            raise Interrupted(f"the download stopped at {partial.stat().st_size:,} of {size:,} bytes")
        self.save(lib.id, download={"edition": offer["edition"], "have": size, "size": size, "verifying": True})
        if sha256_file(partial) != offer["sha256"]:
            partial.unlink()
            raise ShelfError("the download doesn't match its checksum, and starts over next time")
        book_id(partial)
        with open(partial, "rb") as f:
            os.fsync(f.fileno())
        os.chmod(partial, 0o644)
        os.replace(partial, target)
        return True

    # Switching

    def catalogue(self, files: list[str]) -> None:
        """The list kiwix-serve reads. It watches this file, so a change needs no restart."""
        books = []
        for name in sorted(set(files)):
            path = self.root / name
            if path.is_file():
                stem = quoteattr(path.stem)
                books.append(f'  <book id={quoteattr(book_id(path))} path={quoteattr(name)} title={stem} name={stem} language="eng"/>')
        content = '<?xml version="1.0" encoding="UTF-8"?>\n<library version="20110515">\n' + "\n".join(books) + "\n</library>\n"
        target = self.root / "library.xml"
        if not target.exists() or target.read_text("utf-8") != content:
            write_bytes(target, content.encode())

    def proves(self, lib: Library, file: str) -> None:
        """Asks kiwix-serve for a title, an article and a full-text search from the new file. Raises if any of them fails."""
        book, base, until = file.removesuffix(".zim"), self.config.kiwix, time.monotonic() + self.patience
        why = "kiwix-serve doesn't answer"
        while time.monotonic() < until:
            try:
                titles = [self.client.get(f"{base}/suggest", params={"content": book, "term": t, "count": 5}, timeout=30) for t in ("wat", "a")]
                if titles[0].status_code == 200:
                    found = [t["path"] for answer in titles for t in answer.json() if t.get("kind") == "path"]
                    if not found:
                        raise ShelfError("the new file has no titles")
                    page = self.client.get(f"{base}/raw/{book}/content/{quote(found[0])}", timeout=30, follow_redirects=True)
                    search = self.client.get(f"{base}/search", params={"content": book, "pattern": "water", "format": "xml", "pageLength": 3}, timeout=60)
                    if page.status_code != 200 or not page.content:
                        raise ShelfError("the new file opens, but its articles don't")
                    if search.status_code != 200 or "<item>" not in search.text:
                        raise ShelfError("the new file can't be searched, so it has no full-text index")
                    return
                why = "kiwix-serve doesn't find the new file"
                # It compares whole seconds, so a second change within the same one goes unseen until the time moves on.
                os.utime(self.root / "library.xml")
            except httpx.HTTPError:
                why = "kiwix-serve doesn't answer"
            except (ValueError, KeyError, TypeError):
                raise ShelfError("kiwix-serve has changed its answers") from None
            time.sleep(min(1.0, self.patience / 20))
        raise ShelfError(why)

    def switch(self, lib: Library, offer: dict[str, Any]) -> None:
        old = self.state().get(lib.id, {}).get("file")
        everyone = [e["file"] for e in self.state().values() if e.get("file")]
        self.catalogue([*everyone, offer["file"]])
        self.proves(lib, offer["file"])
        self.save(
            lib.id, file=offer["file"], edition=offer["edition"], size=offer["size"], sha256=offer["sha256"], since=now_iso(),
            offer=None, download=None, problem=None, wanted=None,
        )
        if old and old != offer["file"]:
            time.sleep(min(5.0, self.patience / 20))  # For searches that started in the old one.
            self.catalogue([e["file"] for e in self.state().values() if e.get("file")])
            (self.root / old).unlink(missing_ok=True)
            log.info("%s is now %s, and %s is gone", lib.id, offer["file"], old)

    # The routine

    def run(self, stop: Callable[[], bool] = lambda: False) -> None:
        """One round. Cheap when there is nothing to do."""
        self.beat()
        if not self.available():
            return
        self.catalogue([e["file"] for e in self.state().values() if e.get("file")])
        for lib in load_libraries(self.config.catalogue, self.config.etc):
            if stop():
                return
            request = self.config.control / f"library-{lib.id}"
            asked = request.exists()
            if asked:
                request.unlink(missing_ok=True)
                self.save(lib.id, wanted=True, tryAt=0)
            entry = self.state().get(lib.id, {})
            if entry.get("tryAt", 0) > self.clock():
                continue
            try:
                self.one(lib, entry, stop)
            except (ShelfError, OSError) as error:
                log.warning("%s: %s", lib.id, error)
                # An interrupted download continues soon. Anything else waits longer.
                pause = 300 if isinstance(error, (Interrupted, Withdrawn)) else RETRY
                again: dict[str, Any] = {"offer": None, "checkedAt": None} if isinstance(error, Withdrawn) else {}
                self.save(lib.id, problem=str(error), tryAt=int(self.clock() + pause), **again)

    def one(self, lib: Library, entry: dict[str, Any], stop: Callable[[], bool]) -> None:
        checked = entry.get("checkedAt")
        age = self.clock() - datetime.fromisoformat(checked).timestamp() if checked else MONTH + 1
        offer = entry.get("offer")
        if age > MONTH or (offer is None and entry.get("wanted")):
            offer = self.offer(lib)
            if entry.get("file") and offer["edition"] <= entry.get("edition", ""):
                offer = None
            entry = self.save(lib.id, offer=offer, checkedAt=datetime.fromtimestamp(self.clock()).astimezone().isoformat(), problem=None)
        if offer is None:
            self.save(lib.id, wanted=None)
            return
        problem = self.room(offer)
        self.save(lib.id, problem=problem)
        # The first download is never started without being asked for. After that, new editions replace the old one by themselves.
        if problem or not (entry.get("wanted") or entry.get("file")):
            if problem:
                self.save(lib.id, tryAt=int(self.clock() + RETRY))
            return
        if self.download(lib, offer, stop):
            self.switch(lib, offer)
