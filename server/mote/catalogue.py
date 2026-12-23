"""Works out what each product offers, from its manifest and the releases Mote knows about. No network and no clock of its own."""

from __future__ import annotations

import re
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .manifest import App, FileSpec, Ignored, Line
from .markup import headline, render
from .versions import Version, version_in

# A new release gets this long to finish uploading before Mote offers it with a file missing.
UPLOAD_GRACE = 3600


@dataclass(frozen=True)
class Asset:
    spec: FileSpec
    name: str
    size: int
    url: str
    api: str
    digest: str | None


@dataclass(frozen=True)
class Release:
    line: Line
    version: Version
    raw: dict[str, Any]
    assets: tuple[Asset, ...]

    @property
    def test(self) -> bool:
        return bool(self.raw["pre"]) or bool(self.version.pre)

    @property
    def offered(self) -> list[Asset]:
        return [a for a in self.assets if not a.spec.support]


def match_files(line: Line, raw: dict[str, Any], version: Version) -> tuple[Asset, ...]:
    found = []
    for spec in line.files:
        for asset in raw["assets"]:
            if spec.matches(asset["name"], str(version)):
                found.append(Asset(spec, asset["name"], asset["size"], asset["url"], asset["api"], asset["digest"]))
                break
    return tuple(found)


def releases_of(line: Line, raws: list[dict[str, Any]]) -> list[Release]:
    """This line's releases, newest version first. Rolling tags and other products in the same repo don't match its tag."""
    found: dict[Version, Release] = {}
    for raw in raws:
        version = version_in(raw["tag"], line.tag)
        if version is None:
            continue
        # The same tag can exist twice if a release was deleted and made again. The one still on GitHub counts.
        if version in found and raw.get("gone"):
            continue
        found[version] = Release(line, version, raw, match_files(line, raw, version))
    return sorted(found.values(), key=lambda r: r.version, reverse=True)


def pick(line: Line, releases: list[Release], now: float, mirrored: AbstractSet[tuple[str, str]] = frozenset(), count: int = 1) -> list[Release]:
    """The newest releases to offer, newest first.

    Stable ones if there are any, otherwise test builds. A release without any of the files is skipped, and so is one that
    GitHub no longer has, unless it is mirrored.
    """
    def usable(r: Release) -> bool:
        if line.files and not r.offered:
            return False
        if r.raw.get("gone") and not any((str(r.version), a.name) in mirrored for a in r.offered):
            return False
        return not (uploading(r) and len(releases) > 1)

    def uploading(r: Release) -> bool:
        missing = len(r.assets) < len(line.files)
        return missing and now - datetime.fromisoformat(r.raw["at"]).timestamp() < UPLOAD_GRACE

    candidates = [r for r in releases if usable(r)]
    stable = [r for r in candidates if not r.test]
    return (stable or candidates)[:count]


def files_of(app: App, release: Release, mirrored: dict[tuple[str, str, str], dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for a in release.offered:
        here = mirrored.get((app.id, str(release.version), a.name))
        out.append({
            "name": a.name, "size": a.size, "platform": a.spec.platform, "arch": a.spec.arch, "label": a.spec.label, "needs": a.spec.needs,
            "extra": a.spec.extra, "mirrored": here is not None, "sha256": here["sha256"] if here else a.digest,
            "proof": here["proof"] if here else ("GitHub's digest" if a.digest else None),
            "url": f"/files/{app.id}/{release.version}/{a.name}" if here else None,
            "github": None if release.raw.get("gone") else a.url,
        })
    return out


def entry(
    app: App, raws: dict[str, list[dict[str, Any]]], repos: dict[str, dict[str, Any]], pictures: dict[str, Any],
    mirrored: dict[tuple[str, str, str], dict[str, Any]], now: float,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """An app's line in the catalogue, and the longer page that is only read when it's opened."""
    lines: list[dict[str, Any]] = []
    history: list[dict[str, Any]] = []
    for line in app.lines:
        known = releases_of(line, raws.get(line.repo.lower(), []))
        have = {(v, n) for a, v, n in mirrored if a == app.id}
        offered = pick(line, known, now, have)
        current = offered[0] if offered else None
        lines.append({
            "label": line.label, "version": str(current.version) if current else None, "date": current.raw["at"] if current else None,
            "test": current.test if current else False, "files": files_of(app, current, mirrored) if current else [],
            "headline": headline(current.raw["body"]) if current else "",
        })
        for r in known:
            if r.raw.get("gone") and not any((str(r.version), a.name) in have for a in r.offered):
                continue
            gone = bool(r.raw.get("gone"))
            folder = r.raw["url"].split("/releases/")[0] + "/blob/HEAD/"
            history.append({
                "version": str(r.version), "line": line.label, "date": r.raw["at"], "test": r.test, "url": None if gone else r.raw["url"],
                "notes": render(r.raw["body"], folder, 3), "headline": headline(r.raw["body"]), "files": files_of(app, r, mirrored),
                "current": current is not None and r.version == current.version,
            })
    history.sort(key=lambda h: h["date"], reverse=True)
    repo = repos.get(app.repo.lower())
    released = [ln for ln in lines if ln["version"]]
    newest = max(released, key=lambda ln: ln["date"]) if released else None
    summary = {
        "id": app.id, "name": app.name, "tagline": app.tagline, "category": app.category, "kind": app.kind, "status": app.status,
        "updates": app.updates, "featured": app.featured, "parent": app.parent, "service": app.service, "aliases": list(app.aliases),
        "icon": pictures.get("icon"), "lines": lines, "version": newest["version"] if newest else None,
        "date": newest["date"] if newest else None, "test": bool(newest and newest["test"]), "headline": newest["headline"] if newest else "",
        "source": repo["url"] if repo else f"https://github.com/{app.repo}", "private": bool(repo and repo["private"]),
        "install": app.install["type"] if app.install and any(f["mirrored"] for ln in lines for f in ln["files"]) else None,
        "steam": bool(app.install and app.install.get("steam")),
    }
    page = {
        "id": app.id, "about": app.about, "screenshots": pictures.get("screenshots", []), "notes": app.notes, "history": history,
        "docs": [d for d in pictures.get("docs", [])],
    }
    return summary, page


def updates(entries: list[tuple[dict[str, Any], dict[str, Any]]], limit: int = 200) -> list[dict[str, Any]]:
    """Every release of every app, newest first. Test builds only count for apps that have nothing else."""
    found = []
    for summary, page in entries:
        stable = {h["line"] for h in page["history"] if not h["test"]}
        found += [
            {"app": summary["id"], "version": h["version"], "line": h["line"], "date": h["date"], "test": h["test"], "headline": h["headline"]}
            for h in page["history"] if not (h["test"] and h["line"] in stable)
        ]
    return sorted(found, key=lambda u: u["date"], reverse=True)[:limit]


# Suggestions


def _platform(name: str) -> tuple[str, str] | None:
    lower = name.lower()
    for pattern, platform, label in (
        (r"\.(sig|sha256|json|txt|pem|asc)$|sums$|\.app\.tar\.gz$", "", ""), (r"\.dmg$|macos|darwin", "macos", "Mac"),
        (r"\.exe$|\.msi$|windows|win32|win64", "windows", "Windows"), (r"\.apk$", "androidtv", "Android TV"), (r"\.wgt$", "tizen", "Samsung TV"),
        (r"\.appimage$|\.deb$|\.rpm$|linux", "linux", "Linux"),
    ):
        if re.search(pattern, lower):
            return (platform, label) if platform else None
    return None


def draft(repo: dict[str, Any], tag: str | None, assets: list[dict[str, Any]], version: str) -> str:
    """A manifest to start from. It is only ever shown: a person adds the file."""
    name = repo["name"].split("/")[-1]
    tagline = re.sub(r"\s+", " ", repo["description"]).strip() or "One line about it"
    lines = [f"name: {_quoted(name.replace('-', ' '))}", f"tagline: {_quoted(tagline)}", "category: utilities", f"repo: {repo['name']}", "updates: manual"]
    if tag is None:
        return "\n".join([*lines, "status: in-development", "lines: []"]) + "\n"
    lines += ["lines:", f"  - tag: {tag}"]
    files = [(a["name"], p) for a in assets if (p := _platform(a["name"]))]
    if files:
        lines.append("    files:")
        lines += [f"      - {{ name: {_quoted(n.replace(version, '{version}'))}, platform: {p}, label: {label} }}" for n, (p, label) in files]
    return "\n".join(lines) + "\n"


def _quoted(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def suggestions(
    apps: list[App], raws: dict[str, list[dict[str, Any]]], repos: dict[str, dict[str, Any]], ignored: Ignored, dismissed: set[str], owner: str,
) -> list[dict[str, Any]]:
    """New repos on the profile, and new version lines in repos the store already uses."""
    used = {r.lower() for app in apps for r in app.repos}
    out = []
    for key, repo in sorted(repos.items()):
        name = key.split("/")[-1]
        skip = not repo["listed"] or repo["private"] or repo["fork"] or repo["archived"] or key in used or ignored.repo(name)
        if skip or name in {"mote", owner.lower()} or f"repo:{key}" in dismissed:
            continue
        found = _lines(raws.get(key, []))
        tag = next(iter(found), None)
        assets, version = (found[tag]["assets"], found[tag]["version"]) if tag else ([], "")
        out.append({
            "key": f"repo:{key}", "title": repo["name"].split("/")[-1], "text": repo["description"], "url": repo["url"],
            "released": tag is not None, "draft": draft(repo, tag, assets, version),
        })
    for key in sorted(used):
        claimed = {line.tag for app in apps for line in app.lines if line.repo.lower() == key}
        for tag, found_line in _lines([r for r in raws.get(key, []) if not ignored.tag(key, r["tag"])]).items():
            if tag in claimed or f"tag:{key}:{tag}" in dismissed or key not in repos:
                continue
            out.append({
                "key": f"tag:{key}:{tag}", "title": tag.replace("{version}", "").rstrip("-v").replace("-", " ") or repos[key]["name"],
                "text": f"A new version line in {repos[key]['name'].split('/')[-1]}", "url": found_line["url"], "released": True,
                "draft": draft(repos[key], tag, found_line["assets"], found_line["version"]),
            })
    return out


def _lines(raws: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Tag patterns in use, with the newest release of each."""
    found: dict[str, dict[str, Any]] = {}
    for raw in sorted(raws, key=lambda r: r["at"], reverse=True):
        match = re.search(r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?$", raw["tag"])
        if not match or raw.get("gone"):
            continue
        tag = raw["tag"][:match.start()].replace("{", "").replace("}", "") + "{version}"
        found.setdefault(tag, {**raw, "version": match[0]})
    return found

