"""A small GitHub client: conditional requests, rate limits and nothing else."""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import quote

import httpx

from .config import Config
from .db import Store

PAGE = 100
MAX_PAGES = 20
FULL_EVERY = 24 * 3600


class GitHubError(Exception):
    pass


class RateLimited(GitHubError):
    pass


def slim(release: dict[str, Any]) -> dict[str, Any]:
    """The part of a release that Mote uses."""
    return {
        "id": release["id"], "tag": release["tag_name"], "name": release.get("name") or "", "pre": bool(release["prerelease"]),
        "at": release.get("published_at") or release.get("created_at"), "url": release["html_url"], "body": release.get("body") or "",
        "assets": [
            {
                "id": a["id"], "name": a["name"], "size": a["size"], "url": a["browser_download_url"], "api": a["url"],
                "digest": (a.get("digest") or "").removeprefix("sha256:") or None,
            }
            for a in release["assets"] if a.get("state", "uploaded") == "uploaded"
        ],
    }


class GitHub:
    def __init__(self, config: Config, store: Store, client: httpx.Client | None = None, clock: Callable[[], float] = time.time):
        self.config = config
        self.store = store
        self.client = client or httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": config.user_agent})
        self.clock = clock
        self.blocked_until = 0.0
        self.remaining: int | None = None

    def headers(self, url: str) -> dict[str, str]:
        """The token goes to GitHub's API only. httpx drops it when a redirect leaves that host."""
        token = self.config.token()
        return {"Authorization": f"Bearer {token}"} if token and url.startswith(self.config.github) else {}

    def _get(self, path: str, etag: str | None = None, accept: str = "application/vnd.github+json") -> httpx.Response:
        # Only the API has the limit. Files of public repos come from other addresses.
        if self.clock() < self.blocked_until and (path.startswith(self.config.github) or not path.startswith("http")):
            raise RateLimited(f"GitHub's limit is used up until {time.strftime('%H:%M UTC', time.gmtime(self.blocked_until))}")
        url = path if path.startswith("http") else self.config.github + path
        headers = {"Accept": accept, "X-GitHub-Api-Version": "2022-11-28", **self.headers(url)}
        if etag:
            headers["If-None-Match"] = etag
        try:
            response = self.client.get(url, headers=headers)
        except httpx.HTTPError as error:
            raise GitHubError(f"could not reach GitHub ({type(error).__name__})") from None
        left = response.headers.get("x-ratelimit-remaining")
        if left and left.isdigit():
            self.remaining = int(left)
        if response.status_code in (403, 429) and (left == "0" or response.headers.get("retry-after")):
            wait = response.headers.get("retry-after", "")
            reset = response.headers.get("x-ratelimit-reset", "")
            until = self.clock() + int(wait) if wait.isdigit() else float(reset) if reset.isdigit() else self.clock() + 900
            self.blocked_until = min(until, self.clock() + 2 * 3600)
            raise RateLimited("GitHub's rate limit is reached")
        if response.status_code not in (200, 304):
            raise GitHubError(f"GitHub answered {response.status_code}")
        return response

    def _pages(self, path: str, etag: str | None) -> tuple[list[dict[str, Any]], str | None] | None:
        """Every page of a list, or None if the first page hasn't changed. New entries always change the first page."""
        found: list[dict[str, Any]] = []
        join = "&" if "?" in path else "?"
        first = None
        for page in range(1, MAX_PAGES + 1):
            response = self._get(f"{path}{join}per_page={PAGE}" + (f"&page={page}" if page > 1 else ""), etag if page == 1 else None)
            if response.status_code == 304:
                return None
            first = first or response.headers.get("etag")
            items = response.json()
            if not isinstance(items, list):
                raise GitHubError("GitHub sent an unexpected answer")
            found += items
            if len(items) < PAGE:
                break
        return found, first

    def sync_releases(self, repo: str) -> bool:
        """True if something changed. Once a day everything is read again, to notice edits to older releases."""
        path = f"/repos/{repo}/releases"
        known = self.store.etag(path)
        now = int(self.clock())
        etag = known[0] if known and now - known[1] < FULL_EVERY else None
        result = self._pages(path, etag)
        if result is None:
            return False
        releases = [slim(r) for r in result[0] if not r.get("draft")]
        self.store.save_releases(repo, releases, path, result[1], now)
        return True

    def sync_repos(self, owner: str, needed: set[str]) -> None:
        """Public repos on the profile, and any others the manifests name. Those can be private, and need the token."""
        path = f"/users/{owner}/repos"
        known = self.store.etag(path)
        result = self._pages(path, known[0] if known else None)
        if result is not None:
            for repo in result[0]:
                if not repo.get("private"):
                    self.store.save_repo(repo["full_name"], self._repo(repo, listed=True))
            self.store.save_etag(path, result[1], int(self.clock()))
        listed = {name for name, value in self.store.repos().items() if value["listed"]}
        for name in sorted({n.lower() for n in needed} - listed):
            path = f"/repos/{name}"
            known = self.store.etag(path)
            try:
                response = self._get(path, known[0] if known else None)
            except RateLimited:
                raise
            except GitHubError:
                continue  # Its releases will say what's wrong.
            if response.status_code == 200:
                self.store.save_repo(name, self._repo(response.json(), listed=False))
                self.store.save_etag(path, response.headers.get("etag"), int(self.clock()))

    @staticmethod
    def _repo(repo: dict[str, Any], listed: bool) -> dict[str, Any]:
        return {
            "name": repo["full_name"], "branch": repo["default_branch"], "description": repo.get("description") or "",
            "archived": bool(repo.get("archived")), "fork": bool(repo.get("fork")), "pushed": repo.get("pushed_at") or "",
            "private": bool(repo.get("private")), "url": repo["html_url"], "listed": listed,
        }

    def file(self, repo: dict[str, Any], path: str) -> bytes | None:
        """A file from the default branch, or None if it isn't there. Public files don't count against the API limit."""
        where = "/".join(quote(p) for p in path.split("/"))
        if repo["private"]:
            url, accept = f"/repos/{repo['name']}/contents/{where}?ref={quote(repo['branch'])}", "application/vnd.github.raw+json"
        else:
            url, accept = f"{self.config.raw}/{repo['name']}/{quote(repo['branch'])}/{where}", "*/*"
        try:
            return self._get(url, accept=accept).content
        except GitHubError as error:
            if re.search(r"\b404\b", str(error)):
                return None
            raise
