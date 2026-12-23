"""Icons, screenshots and documents from the repos, kept on this server and made small enough for a phone."""

from __future__ import annotations

import hashlib
import io
import logging
from typing import Any

from PIL import Image, UnidentifiedImageError

from .config import Config
from .db import Store
from .files import read_json, write_bytes, write_json
from .github import GitHub, GitHubError, RateLimited
from .manifest import App

log = logging.getLogger("mote.pictures")
Image.MAX_IMAGE_PIXELS = 60_000_000
ICON = 256
SHOT, THUMB = 1920, 800


def _webp(image: Image.Image, width: int, quality: int) -> tuple[bytes, tuple[int, int]]:
    if image.width > width:
        image = image.resize((width, round(image.height * width / image.width)), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB").save(out, "WEBP", quality=quality, method=4)
    return out.getvalue(), image.size


class Pictures:
    def __init__(self, config: Config, store: Store, github: GitHub):
        self.config = config
        self.store = store
        self.github = github
        self.folder = config.data / "pictures"
        self.docs = config.data / "docs"
        self.index = config.data / "pictures.json"

    def _save(self, content: bytes) -> str:
        name = f"{hashlib.sha256(content).hexdigest()[:20]}.webp"
        if not (self.folder / name).exists():
            write_bytes(self.folder / name, content)
        return f"/pictures/{name}"

    def _icon(self, raw: bytes) -> str:
        with Image.open(io.BytesIO(raw)) as image:
            return self._save(_webp(image, ICON, 92)[0])

    def _shot(self, raw: bytes, alt: str) -> dict[str, Any]:
        with Image.open(io.BytesIO(raw)) as image:
            full, size = _webp(image, SHOT, 86)
            return {"src": self._save(full), "thumb": self._save(_webp(image, THUMB, 82)[0]), "width": size[0], "height": size[1], "alt": alt}

    def sync(self, apps: list[App]) -> list[str]:
        """Reads files again only when their repo was pushed to, or the manifest asks for others."""
        known: dict[str, Any] = read_json(self.index, {})
        repos = self.store.repos()
        problems = []
        out: dict[str, Any] = {}
        for app in apps:
            before = known.get(app.id, {})
            repo = repos.get(app.repo.lower())
            asked = [app.icon, [list(s) for s in app.screenshots], list(app.docs)]
            if repo is None or (before.get("pushed") == repo["pushed"] and before.get("asked") == asked):
                out[app.id] = before
                continue
            new: dict[str, Any] = {"pushed": repo["pushed"], "asked": asked, "icon": None, "screenshots": [], "docs": []}
            try:
                if app.icon:
                    new["icon"] = self._icon(raw) if (raw := self.github.file(repo, app.icon)) else before.get("icon")
                    if raw is None:
                        problems.append(f"{app.id}: {app.icon} isn't in the repo")
                for path, alt in app.screenshots:
                    if raw := self.github.file(repo, path):
                        new["screenshots"].append(self._shot(raw, alt))
                    else:
                        problems.append(f"{app.id}: {path} isn't in the repo")
                for path in app.docs:
                    if raw := self.github.file(repo, path):
                        write_json(self.docs / app.id / f"{path.replace('/', '__')}.json", {
                            "app": app.id, "path": path, "text": raw.decode("utf-8", "replace"),
                            "base": f"{repo['url']}/blob/{repo['branch']}/{path}",
                        })
                        new["docs"].append(path)
                    else:
                        problems.append(f"{app.id}: {path} isn't in the repo")
            except RateLimited:
                out[app.id] = before
                problems.append(f"{app.id}: pictures and documents wait for GitHub's rate limit")
                continue
            except (GitHubError, UnidentifiedImageError, Image.DecompressionBombError, OSError) as error:
                log.warning("%s: %s", app.id, error)
                problems.append(f"{app.id}: pictures and documents could not be read ({type(error).__name__})")
                out[app.id] = before
                continue
            out[app.id] = new
        write_json(self.index, out)
        self._clean(out)
        return problems

    def _clean(self, index: dict[str, Any]) -> None:
        used = {e["icon"].split("/")[-1] for e in index.values() if e.get("icon")}
        used |= {s[k].split("/")[-1] for e in index.values() for s in e.get("screenshots", []) for k in ("src", "thumb")}
        for path in self.folder.glob("*.webp") if self.folder.is_dir() else []:
            if path.name not in used:
                path.unlink(missing_ok=True)
        wanted = {f"{app}/{doc.replace('/', '__')}.json" for app, e in index.items() for doc in e.get("docs", [])}
        for path in self.docs.glob("*/*.json"):
            if f"{path.parent.name}/{path.name}" not in wanted:
                path.unlink(missing_ok=True)
