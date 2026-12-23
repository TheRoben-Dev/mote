"""App and library manifests: small YAML files that hold everything the store knows about a product.

The ones in catalogue/ ship with Mote. Files in the server's own apps/ and libraries/ folders are added to them, and
replace one with the same name. That is where anything private belongs.
"""

from __future__ import annotations

import fnmatch
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

log = logging.getLogger("mote.manifest")

ID = re.compile(r"[a-z0-9][a-z0-9-]{0,40}")
REPO = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+")
CATEGORIES = {
    "homelab": "Homelab", "media": "Media", "games": "Games", "utilities": "Utilities",
    "server": "Server tools", "decky": "Decky", "system": "Systems",
}
PLATFORMS = {
    "macos": "Mac", "windows": "Windows", "linux": "Linux", "decky": "Steam Deck and ROG Ally with Decky", "server": "Servers",
    "tizen": "Samsung TV", "androidtv": "Android TV",
}
STATUSES = {"active", "pre-alpha", "in-development", "archived"}
UPDATES = {"self", "manual", "hub"}


class ManifestError(ValueError):
    pass


@dataclass(frozen=True)
class FileSpec:
    name: str
    platform: str | None
    arch: str | None
    label: str
    needs: str | None
    extra: bool  # Offered, but never as the main download.
    support: bool  # Only mirrored, for an installer. Never offered.

    def matches(self, asset: str, version: str) -> bool:
        return fnmatch.fnmatchcase(asset, self.name.replace("{version}", _literal(version)))


def _literal(text: str) -> str:
    return re.sub(r"([*?\[])", r"[\1]", text)


@dataclass(frozen=True)
class Line:
    """One series of releases. An app has more than one when its platforms are versioned apart."""

    tag: str
    repo: str
    label: str | None
    files: tuple[FileSpec, ...]


@dataclass(frozen=True)
class App:
    id: str
    name: str
    tagline: str
    category: str
    kind: str
    repo: str
    lines: tuple[Line, ...]
    status: str
    updates: str
    featured: int | None
    parent: str | None
    service: str | None
    about: str | None
    aliases: tuple[str, ...]
    icon: str | None
    screenshots: tuple[tuple[str, str], ...]
    docs: tuple[str, ...]
    install: dict[str, Any] | None
    notes: dict[str, dict[str, Any]] = field(default_factory=dict)
    private: bool = False

    @property
    def repos(self) -> set[str]:
        return {self.repo, *(line.repo for line in self.lines)}


@dataclass(frozen=True)
class Library:
    id: str
    name: str
    title: str
    language: str
    source: str
    file: str
    live: str
    license: dict[str, str]


APP_KEYS = {
    "name", "tagline", "category", "kind", "repo", "lines", "status", "updates", "featured", "parent", "service", "about", "aliases",
    "icon", "screenshots", "docs", "install", "notes",
}
FILE_KEYS = {"name", "platform", "arch", "label", "needs", "extra", "support"}
INSTALL_KEYS = {
    "archive": ({"file", "installer"}, {"steam", "after"}),
    "script": ({"file", "script", "source"}, {"after"}),
    "folder": ({"file", "root", "folder", "program", "icon"}, {"after", "desktop", "entry", "place", "library"}),
    "appimage": ({"file", "folder"}, {"after"}),
    "binary": ({"file", "arch", "run"}, {"after"}),
}
NOTE_KEYS = {"title", "text", "command", "steps", "link"}


def _need(ok: bool, message: str) -> None:
    if not ok:
        raise ManifestError(message)


def _path(value: Any, what: str) -> str:
    _need(isinstance(value, str) and bool(value) and not value.startswith("/") and ".." not in value.split("/"), f"{what} is not a path in the repo")
    return str(value)


def parse_app(name: str, raw: Any, private: bool = False) -> App:
    _need(bool(ID.fullmatch(name)), "the file name must be lowercase letters, digits and dashes")
    _need(isinstance(raw, dict), "not a mapping")
    unknown = set(raw) - APP_KEYS
    _need(not unknown, f"unknown keys: {', '.join(sorted(map(str, unknown)))}")
    for key in ("name", "tagline", "category", "repo"):
        _need(isinstance(raw.get(key), str) and bool(raw[key]), f"{key} is missing")
    _need(raw["category"] in CATEGORIES, f"category must be one of {', '.join(CATEGORIES)}")
    _need(bool(REPO.fullmatch(raw["repo"])), "repo must be owner/name")
    status, updates, kind = raw.get("status", "active"), raw.get("updates", "manual"), raw.get("kind", "app")
    _need(status in STATUSES, f"status must be one of {', '.join(sorted(STATUSES))}")
    _need(updates in UPDATES, f"updates must be one of {', '.join(sorted(UPDATES))}")
    _need(kind in {"app", "service"}, "kind must be app or service")
    _need(kind == "app" or bool(raw.get("service")), "a service needs the name of its entry in services.ini")

    lines = []
    _need(isinstance(raw.get("lines"), list), "lines is missing (use [] for an app without releases)")
    for item in raw["lines"]:
        tag, repo = item.get("tag"), item.get("repo", raw["repo"])
        _need(isinstance(tag, str) and tag.count("{version}") == 1, "a line's tag needs one {version}")
        _need(bool(REPO.fullmatch(repo)), "a line's repo must be owner/name")
        files = []
        for spec in item.get("files", []):
            _need(set(spec) <= FILE_KEYS and isinstance(spec.get("name"), str), f"invalid file in {tag}: {spec}")
            support = bool(spec.get("support"))
            _need(support or spec.get("platform") in PLATFORMS, f"{spec['name']}: platform must be one of {', '.join(PLATFORMS)}")
            _need(support or bool(spec.get("label")), f"{spec['name']}: label is missing")
            files.append(FileSpec(
                spec["name"], spec.get("platform"), spec.get("arch"), str(spec.get("label", "")), spec.get("needs"),
                bool(spec.get("extra")), support,
            ))
        lines.append(Line(tag, repo, item.get("label"), tuple(files)))
    _need(len({(line.repo, line.tag) for line in lines}) == len(lines), "two lines have the same tag")

    install = raw.get("install")
    if install is not None:
        _need(install.get("type") in INSTALL_KEYS, f"install type must be one of {', '.join(INSTALL_KEYS)}")
        needed, optional = INSTALL_KEYS[install["type"]]
        keys = set(install) - {"type"}
        _need(needed <= keys <= needed | optional, f"install needs {', '.join(sorted(needed))}")
        names = {f.name for line in lines for f in line.files}
        if install["type"] == "folder":
            _need(("desktop" in install) != ("entry" in install), "install needs either desktop, a file in the archive, or entry, to write one")
            _need(set(install.get("entry", {"id": 0, "categories": 0})) == {"id", "categories"}, "install.entry needs id and categories")
            _need(install.get("place", "applications") in {"applications", "data"}, "install.place must be applications or data")
            _need(set(install.get("library", {"file": 0, "help": 0})) == {"file", "help"}, "install.library needs file and help")
        if install["type"] != "binary":
            _need(install["file"] in names, "install.file must be one of the files")
    notes = raw.get("notes", {})
    for platform, note in notes.items():
        _need(platform in PLATFORMS and set(note) <= NOTE_KEYS and "title" in note, f"invalid note for {platform}")

    return App(
        id=name, name=raw["name"], tagline=raw["tagline"], category=raw["category"], kind=kind, repo=raw["repo"], lines=tuple(lines),
        status=status, updates=updates, featured=raw.get("featured"), parent=raw.get("parent"), service=raw.get("service"),
        about=raw.get("about"), aliases=tuple(map(str, raw.get("aliases", []))),
        icon=_path(raw["icon"], "icon") if raw.get("icon") else None,
        screenshots=tuple((_path(s["src"], "a screenshot"), str(s["alt"])) for s in raw.get("screenshots", [])),
        docs=tuple(_path(d, "a doc") for d in raw.get("docs", [])), install=install, notes=notes, private=private,
    )


def parse_library(name: str, raw: Any) -> Library:
    _need(bool(ID.fullmatch(name)) and isinstance(raw, dict), "not a valid library")
    keys = {"name", "title", "language", "source", "file", "live", "license"}
    _need(set(raw) == keys, f"needs exactly {', '.join(sorted(keys))}")
    _need(raw["file"].count("{edition}") == 1 and "/" not in raw["file"], "file needs one {edition}")
    _need(raw["source"].startswith(("https://", "http://")) and raw["source"].endswith("/"), "source must be a folder's address")
    return Library(id=name, **raw)



def load_apps(catalogue: Path, own: Path | None = None, strict: bool = False) -> tuple[list[App], list[str]]:
    """Every valid app, and what's wrong with the others. One bad file never takes the store down."""
    apps: dict[str, App] = {}
    problems = []
    for folder, private in ((catalogue / "apps", False), (own / "apps" if own else None, True)):
        for path in sorted(folder.glob("*.yaml")) if folder else []:
            try:
                apps[path.stem] = parse_app(path.stem, yaml.safe_load(path.read_text("utf-8")), private)
            except (ManifestError, yaml.YAMLError, OSError, KeyError, TypeError, AttributeError) as error:
                problems.append(f"{path.name}: {str(error) or type(error).__name__}")
    for app in list(apps.values()):
        if app.parent and app.parent not in apps:
            problems.append(f"{app.id}: its parent {app.parent} doesn't exist")
    if strict and problems:
        raise ManifestError("; ".join(problems))
    return sorted(apps.values(), key=lambda a: a.name.lower()), problems


def load_libraries(catalogue: Path, own: Path | None = None) -> list[Library]:
    found: dict[str, Library] = {}
    for folder in (catalogue / "libraries", own / "libraries" if own else None):
        if folder is None:
            continue
        for path in sorted(folder.glob("*.yaml")):
            try:
                found[path.stem] = parse_library(path.stem, yaml.safe_load(path.read_text("utf-8")))
            except (ManifestError, yaml.YAMLError, OSError, KeyError, TypeError, AttributeError) as error:
                log.error("library %s is ignored: %s", path.name, error)
    return list(found.values())


@dataclass(frozen=True)
class Ignored:
    repos: frozenset[str]
    tags: dict[str, tuple[str, ...]]

    def repo(self, name: str) -> bool:
        return any(fnmatch.fnmatchcase(name.split("/")[-1].lower(), p) for p in self.repos)

    def tag(self, repo: str, tag: str) -> bool:
        return any(fnmatch.fnmatchcase(tag, p) for p in self.tags.get(repo.split("/")[-1].lower(), ()))


def load_ignored(catalogue: Path) -> Ignored:
    raw = yaml.safe_load((catalogue / "ignored.yaml").read_text("utf-8")) or {}
    return Ignored(
        frozenset(r.lower() for r in raw.get("repos", {})),
        {r.lower(): tuple(t) for r, t in raw.get("tags", {}).items()},
    )
