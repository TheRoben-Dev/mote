"""A stand-in for GitHub that serves what record.py saved, or releases a test makes up. No network is used."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

import httpx

RECORDED = Path(__file__).resolve().parent / "recorded"
API = "https://api.github.com"


class FakeGitHub:
    """An httpx transport. Everything a test may want to break is an attribute."""

    def __init__(self, recorded: bool = True):
        self.repos: list[dict[str, Any]] = json.loads((RECORDED / "repos.json").read_text()) if recorded else []
        self.releases: dict[str, list[dict[str, Any]]] = {}
        if recorded:
            for path in (RECORDED / "releases").glob("*.json"):
                self.releases[path.stem] = json.loads(path.read_text())
        self.recorded = recorded
        self.blobs: dict[str, bytes] = {}  # Asset contents by public address.
        self.files: dict[str, bytes] = {}  # repo/path
        self.down = False
        self.limit: int | None = None
        self.token: str | None = None
        self.log: list[tuple[str, int]] = []
        self.on_blob: Callable[[httpx.Request, bytes], httpx.Response] | None = None

    # Made-up content

    def add_repo(self, name: str, **changes: Any) -> None:
        self.repos.append({
            "full_name": name, "default_branch": "main", "description": "Made up", "archived": False, "fork": False,
            "pushed_at": "2026-12-01T00:00:00Z", "private": False, "html_url": f"https://github.com/{name}", **changes,
        })
        self.releases.setdefault(name.split("/")[1].lower(), [])

    def add_release(
        self, repo: str, tag: str, files: dict[str, bytes], at: str = "2026-12-01T00:00:00Z", pre: bool = False, body: str = "", digest: bool = True,
    ) -> dict[str, Any]:
        number = 1000 + sum(map(len, self.releases.values()))
        assets = []
        for n, (name, content) in enumerate(files.items()):
            url = f"https://github.com/{repo}/releases/download/{tag}/{name}"
            self.blobs[url] = content
            self.blobs[f"{API}/repos/{repo}/releases/assets/{number * 100 + n}"] = content
            assets.append({
                "id": number * 100 + n, "name": name, "size": len(content), "state": "uploaded", "browser_download_url": url,
                "url": f"{API}/repos/{repo}/releases/assets/{number * 100 + n}",
                "digest": f"sha256:{hashlib.sha256(content).hexdigest()}" if digest else None,
            })
        release = {
            "id": number, "tag_name": tag, "name": tag, "prerelease": pre, "draft": False, "published_at": at, "created_at": at,
            "html_url": f"https://github.com/{repo}/releases/tag/{tag}", "body": body, "assets": assets,
        }
        self.releases.setdefault(repo.split("/")[1].lower(), []).insert(0, release)
        return release

    # Answers

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self.answer), follow_redirects=True)

    def answer(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("blocked", request=request)
        response = self._answer(request)
        self.log.append((str(request.url), response.status_code))
        return response

    def _answer(self, request: httpx.Request) -> httpx.Response:
        url = urlsplit(str(request.url))
        parts = [unquote(p) for p in url.path.strip("/").split("/")]
        if str(request.url) in self.blobs:
            return self._blob(request, self.blobs[str(request.url)])
        if url.netloc == "raw.githubusercontent.com":
            return self._file("/".join([parts[1].lower(), *parts[3:]]))
        if url.netloc != "api.github.com":
            return httpx.Response(404)
        if self.limit is not None:
            if self.limit == 0:
                return httpx.Response(403, headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": "4102444800"})
            self.limit -= 1
        if parts[0] == "users":
            return self._list(request, [r for r in self.repos if not r["private"]], parse_qs(url.query))
        if parts[0] == "repos":
            repo = next((r for r in self.repos if r["full_name"].lower() == "/".join(parts[1:3]).lower()), None)
            allowed = repo and (not repo["private"] or (self.token and request.headers.get("authorization") == f"Bearer {self.token}"))
            if not repo or not allowed:
                return httpx.Response(404)
            if parts[3:] == ["releases"]:
                return self._list(request, self.releases.get(parts[2].lower(), []), parse_qs(url.query))
            if parts[3:4] == ["contents"]:
                return self._file("/".join([parts[2].lower(), *parts[4:]]))
            if not parts[3:]:
                return self._json(request, repo)
        return httpx.Response(404)

    def _json(self, request: httpx.Request, value: Any) -> httpx.Response:
        etag = f'W/"{hashlib.sha256(json.dumps(value).encode()).hexdigest()[:16]}"'
        headers = {"etag": etag, "x-ratelimit-remaining": str(50 if self.limit is None else self.limit)}
        if request.headers.get("if-none-match") == etag:
            return httpx.Response(304, headers=headers)
        return httpx.Response(200, headers=headers, json=value)

    def _list(self, request: httpx.Request, items: list[Any], query: dict[str, list[str]]) -> httpx.Response:
        page, size = int(query.get("page", ["1"])[0]), int(query.get("per_page", ["30"])[0])
        return self._json(request, items[(page - 1) * size:page * size])

    def _file(self, name: str) -> httpx.Response:
        if name in self.files:
            return httpx.Response(200, content=self.files[name])
        path = RECORDED / "files" / name
        return httpx.Response(200, content=path.read_bytes()) if self.recorded and path.is_file() else httpx.Response(404)

    def _blob(self, request: httpx.Request, content: bytes) -> httpx.Response:
        if self.on_blob:
            return self.on_blob(request, content)
        if wanted := request.headers.get("range"):
            start = int(wanted.removeprefix("bytes=").rstrip("-"))
            return httpx.Response(206, content=content[start:], headers={"content-range": f"bytes {start}-{len(content) - 1}/{len(content)}"})
        return httpx.Response(200, content=content)
