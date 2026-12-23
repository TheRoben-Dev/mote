"""Keeps the newest version of every app on this server, and a few older ones.

A file is downloaded next to its final place, checked, and only then given its real name. The app serves nothing else, so a
half-finished or altered file can't be downloaded.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import shutil
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from .catalogue import Asset, Release, pick, releases_of
from .config import Config
from .db import Store
from .github import GitHub, GitHubError
from .manifest import App

log = logging.getLogger("mote.mirror")
PARTIAL = ".partial"
CHUNK = 1 << 16  # What has not filled a chunk is lost when a download is cut off.
HEX = re.compile(r"\b[0-9a-fA-F]{64}\b")


class MirrorError(Exception):
    pass


class NoSpace(MirrorError):
    pass


@dataclass(frozen=True)
class Item:
    app: str
    version: str
    asset: Asset
    release: Release
    age: int  # 0 is the newest version, 1 the one before it, and so on.

    @property
    def newest(self) -> bool:
        return self.age == 0

    @property
    def key(self) -> tuple[str, str, str]:
        return self.app, self.version, self.asset.name

    @property
    def path(self) -> str:
        return "/".join(self.key)


def safe_name(name: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+~-]{0,200}", name))


def wanted(apps: list[App], raws: dict[str, list[dict[str, Any]]], have: set[tuple[str, str, str]], now: float, count: int) -> list[Item]:
    """What should be here: first the newest version of everything, then the older ones, small files before large ones."""
    items = []
    for app in apps:
        mine = {(v, n) for a, v, n in have if a == app.id}
        for line in app.lines:
            for age, release in enumerate(pick(line, releases_of(line, raws.get(line.repo.lower(), [])), now, mine, count)):
                items += [Item(app.id, str(release.version), a, release, age) for a in release.assets if safe_name(a.name)]
    return sorted(items, key=lambda i: (i.age, i.asset.size))


def sha256_file(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class Mirror:
    def __init__(self, config: Config, store: Store, github: GitHub, clock: Callable[[], float] = time.time):
        self.config = config
        self.store = store
        self.github = github
        self.clock = clock
        self.root = config.mirror
        self.sums: dict[str, dict[str, str]] = {}

    def file(self, key: tuple[str, str, str]) -> Path:
        return self.root.joinpath(*key)

    def available(self) -> bool:
        """The folder is made by the installer. If it's gone, a disk may be missing, and filling another one would be worse."""
        return self.root.is_dir() and os.access(self.root, os.W_OK)

    def used(self) -> int:
        return sum(r["size"] for r in self.store.mirrored().values())

    def free(self) -> int:
        return shutil.disk_usage(self.root).free

    def forget_missing(self) -> None:
        """A file somebody removed or cut short is downloaded again."""
        for key, row in self.store.mirrored().items():
            path = self.file(key)
            if not path.is_file() or path.stat().st_size != row["size"]:
                log.warning("%s is missing or has the wrong size", "/".join(key))
                self.store.forget_mirrored(*key)

    # Checksums

    def _address(self, item: Item, api: str, public: str) -> str:
        """The API address also works for private repos. The public one doesn't use up the rate limit."""
        private = self.github.headers(api) and self.store.repos().get(item.release.line.repo.lower(), {}).get("private")
        return api if private else public

    def _text(self, item: Item, asset: dict[str, Any]) -> str:
        """A small file from the release, such as SHA256SUMS."""
        if asset["size"] > 1_000_000:
            raise MirrorError(f"{asset['name']} is too large to be a checksum file")
        try:
            return self.github._get(self._address(item, asset["api"], asset["url"]), accept="application/octet-stream").text
        except GitHubError as error:
            raise MirrorError(f"{asset['name']}: {error}") from None

    def expected(self, item: Item) -> list[tuple[str, str]]:
        """Every checksum published for a file, with where it came from. All of them have to match."""
        found: list[tuple[str, str]] = []
        name, assets = item.asset.name, {a["name"]: a for a in item.release.raw["assets"]}
        sums = next((a for n, a in assets.items() if n.lower() in {"sha256sums", "sha256sums.txt"}), None)
        if sums and sums["name"] != name:
            if sums["api"] not in self.sums:
                lines = [line.split(None, 1) for line in self._text(item, sums).splitlines()]
                self.sums[sums["api"]] = {p[1].strip().lstrip("*").removeprefix("./"): p[0].lower() for p in lines if len(p) == 2 and HEX.fullmatch(p[0])}
            if value := self.sums[sums["api"]].get(name):
                found.append((value, "SHA256SUMS"))
        if own := assets.get(f"{name}.sha256"):
            match = HEX.search(self._text(item, own))
            if not match:
                raise MirrorError(f"{own['name']} holds no checksum")
            found.append((match[0].lower(), own["name"]))
        if value := self._in_notes(item):
            found.append((value, "the release notes"))
        if item.asset.digest:
            found.append((item.asset.digest, "GitHub's digest"))
        return found

    @staticmethod
    def _in_notes(item: Item) -> str | None:
        """Only when it's clear which file a hash belongs to: on a line with its name, or the only hash of a release with one file."""
        body = item.release.raw["body"]
        for line in body.splitlines():
            if item.asset.name in line and (match := HEX.search(line)):
                return match[0].lower()
        hashes = {h.lower() for h in HEX.findall(body)}
        return hashes.pop() if len(hashes) == 1 and len(item.release.raw["assets"]) == 1 else None

    # Downloading

    def fetch(self, item: Item) -> None:
        """Downloads one file, continuing where an earlier try stopped. Raises MirrorError and publishes nothing if it isn't right."""
        checks = self.expected(item)
        size = item.asset.size
        partial = self.root / PARTIAL / f"{hashlib.sha256('/'.join((*item.key, str(size), item.asset.digest or '')).encode()).hexdigest()[:32]}"
        partial.parent.mkdir(exist_ok=True)
        have = partial.stat().st_size if partial.exists() else 0
        if have > size:
            partial.unlink()
            have = 0
        if self.free() - (size - have) < self.config.keep_free:
            raise NoSpace(f"needs {size - have:,} bytes, and {self.config.keep_free:,} have to stay free")
        if have < size:
            self._stream(item, partial, have)
        got = partial.stat().st_size
        if got != size:
            raise MirrorError(f"the download stopped at {got:,} of {size:,} bytes")
        digest = sha256_file(partial)
        wrong = [source for value, source in checks if value != digest]
        if wrong:
            partial.unlink()
            raise MirrorError(f"doesn't match the checksum in {wrong[0]}")
        target = self.file(item.key)
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(partial, "rb") as f:
            os.fsync(f.fileno())
        os.chmod(partial, 0o644)
        os.replace(partial, target)
        self.store.save_mirrored(*item.key, size, digest, checks[0][1] if checks else None, int(self.clock()))
        log.info("mirrored %s, %s", item.path, f"checked against {checks[0][1]}" if checks else "no published checksum")

    def _stream(self, item: Item, partial: Path, have: int) -> None:
        url = self._address(item, item.asset.api, item.asset.url)
        headers = {"Accept": "application/octet-stream", "Accept-Encoding": "identity", **self.github.headers(url)}
        if have:
            headers["Range"] = f"bytes={have}-"
        try:
            with self.github.client.stream("GET", url, headers=headers, timeout=httpx.Timeout(30, read=60)) as response:
                if response.status_code == 416:
                    partial.unlink(missing_ok=True)
                    raise MirrorError("the download could not be continued, and starts over next time")
                if response.status_code not in (200, 206):
                    raise MirrorError(f"GitHub answered {response.status_code}")
                start = have if response.status_code == 206 else 0
                if start and not response.headers.get("content-range", "").startswith(f"bytes {have}-"):
                    raise MirrorError("GitHub continued from the wrong place")
                written = start
                with open(partial, "ab" if start else "wb") as f:
                    for chunk in response.iter_bytes(CHUNK):
                        written += len(chunk)
                        if written > item.asset.size:
                            f.close()
                            partial.unlink()
                            raise MirrorError("the download is larger than GitHub said")
                        f.write(chunk)
        except httpx.HTTPError as error:
            raise MirrorError(f"the download was interrupted ({type(error).__name__})") from None

    # Keeping within the limits

    def _remove(self, key: tuple[str, str, str]) -> None:
        # Forgotten first: the app must never offer a file that is being removed.
        self.store.forget_mirrored(*key)
        path = self.file(key)
        path.unlink(missing_ok=True)
        for folder in (path.parent, path.parent.parent):
            try:
                folder.rmdir()
            except OSError:
                break
        log.info("removed %s", "/".join(key))

    def clean(self, apps: list[App], items: list[Item]) -> None:
        """Drops versions that are too old to keep, once the ones that replace them are complete here."""
        have = self.store.mirrored()
        keep = {i.key for i in items}
        lines: dict[str, list[Item]] = {}
        for item in items:
            lines.setdefault(item.app, []).append(item)
        known = {a.id for a in apps}
        for key in sorted(set(have) - keep):
            app = key[0]
            if app not in known:
                continue  # Its manifest is gone or broken. That is no reason to delete the files.
            replacements = [i for i in lines.get(app, []) if i.newest]
            if replacements and all(i.key in have for i in replacements):
                self._remove(key)
        partials = self.root / PARTIAL
        for path in partials.iterdir() if partials.is_dir() else []:
            if self.clock() - path.stat().st_mtime > 7 * 24 * 3600:
                path.unlink(missing_ok=True)

    def make_room(self, item: Item, items: list[Item]) -> bool:
        """True if the file fits. Older versions make way for newer ones, oldest and largest first, but never the only copy of an app."""
        limit = self.config.mirror_limit
        have = self.store.mirrored()
        used = sum(r["size"] for r in have.values())
        if used + item.asset.size <= limit:
            return True
        newest = {i.key for i in items if i.newest}
        complete = {k[0] for k in newest} - {k[0] for k in newest - set(have)}
        ages = {i.key: i.age for i in items}
        old = [k for k in have if k[0] in complete and k not in newest and ages.get(k, 99) > item.age]
        spare = sorted(old, key=lambda k: (-ages.get(k, 99), -int(have[k]["size"])))
        if used + item.asset.size - sum(have[k]["size"] for k in spare) > limit:
            return False
        for key in spare:
            self._remove(key)
            used -= have[key]["size"]
            if used + item.asset.size <= limit:
                break
        return True

    def run(self, apps: list[App], raws: dict[str, list[dict[str, Any]]], changed: Callable[[], None], stop: Callable[[], bool] = lambda: False) -> list[str]:
        """Brings the mirror up to date. Returns what's wrong. `changed` is called after each new file."""
        if not self.available():
            return [f"the mirror folder {self.root} is missing or can't be written"]
        self.sums.clear()
        self.forget_missing()
        now = int(self.clock())
        items = wanted(apps, raws, set(self.store.mirrored()), now, self.config.mirror_versions)
        self.clean(apps, items)
        waiting = self.store.attempts()
        problems = []
        for item in items:
            if stop():
                break
            if item.key in self.store.mirrored():
                continue
            if (late := waiting.get(item.path)) and late["next"] > now:
                problems.append(f"{item.path}: {late['error']}")
                continue
            if item.release.raw.get("gone"):
                continue
            if not self.make_room(item, items):
                if item.newest:
                    problems.append(f"{item.path}: doesn't fit in the mirror's limit")
                continue
            try:
                self.fetch(item)
            except NoSpace as error:
                problems.append(f"{item.path}: {error}")
                continue
            except (MirrorError, OSError) as error:
                log.warning("%s: %s", item.path, error)
                self.store.failed(item.path, str(error), now)
                problems.append(f"{item.path}: {error}")
                continue
            self.store.succeeded(item.path)
            changed()
        self.clean(apps, items)
        changed()
        return problems
