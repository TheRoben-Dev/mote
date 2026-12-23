"""Reads GitHub, then publishes the catalogue as files the web app can serve without touching the network."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

from . import catalogue, docs
from .config import Config
from .db import Store
from .files import now_iso, read_json, write_json
from .github import GitHub, GitHubError, RateLimited
from .manifest import CATEGORIES, PLATFORMS, App, load_apps, load_ignored
from .mirror import Mirror
from .pictures import Pictures

log = logging.getLogger("mote.sync")


class Sync:
    def __init__(self, config: Config, store: Store, github: GitHub, clock: Callable[[], float] = time.time):
        self.config = config
        self.store = store
        self.github = github
        self.clock = clock
        self.pictures = Pictures(config, store, github)
        self.mirror = Mirror(config, store, github, clock)

    def status(self) -> dict[str, Any]:
        state: dict[str, Any] = read_json(self.config.data / "sync.json", {})
        return state

    def raws(self, apps: list[App]) -> dict[str, list[dict[str, Any]]]:
        repos = {r.lower() for app in apps for r in app.repos} | {k for k, v in self.store.repos().items() if v["listed"]}
        return {repo: self.store.releases(repo) for repo in repos}

    def publish(self) -> None:
        """Works without a network. It runs after each change, and after an update of Mote itself."""
        apps, problems = load_apps(self.config.catalogue, self.config.etc)
        repos, mirrored, raws = self.store.repos(), self.store.mirrored(), self.raws(apps)
        pictures = read_json(self.pictures.index, {})
        entries = [catalogue.entry(app, raws, repos, pictures.get(app.id, {}), mirrored, self.clock()) for app in apps]
        for _, page in entries:
            write_json(self.config.data / "apps" / f"{page['id']}.json", page)
        for path in (self.config.data / "apps").glob("*.json"):
            if path.stem not in {a.id for a in apps}:
                path.unlink(missing_ok=True)
        write_json(self.config.data / "suggestions.json", catalogue.suggestions(
            apps, raws, repos, load_ignored(self.config.catalogue), self.store.dismissed(), self.config.owner,
        ))
        write_json(self.config.data / "updates.json", catalogue.updates(entries))
        state = self.status()
        write_json(self.config.data / "catalogue.json", {
            "apps": [summary for summary, _ in entries], "categories": CATEGORIES, "platforms": PLATFORMS,
            "syncedAt": state.get("syncedAt"), "manifestProblems": problems,
        })

    def read_github(self) -> dict[str, str]:
        """Returns what went wrong, by repo. A repo that fails keeps what was known about it."""
        apps, _ = load_apps(self.config.catalogue, self.config.etc)
        failed: dict[str, str] = {}
        needed = {r for app in apps for r in app.repos}
        try:
            self.github.sync_repos(self.config.owner, needed)
        except GitHubError as error:
            failed["profile"] = str(error)
        ignored = load_ignored(self.config.catalogue)
        extra = {
            v["name"] for k, v in self.store.repos().items()
            if v["listed"] and not v["fork"] and not v["archived"] and not ignored.repo(k)
        }
        for repo in sorted({r.lower() for r in needed | extra}):
            try:
                if self.github.sync_releases(repo):
                    log.info("%s has changed", repo)
            except RateLimited as error:
                failed["github"] = str(error)
                break
            except GitHubError as error:
                failed[repo] = str(error)
        return failed

    def run(self, stop: Callable[[], bool] = lambda: False) -> bool:
        apps, _ = load_apps(self.config.catalogue, self.config.etc)
        failed = self.read_github()
        problems = [f"{name}: {why}" for name, why in failed.items()]
        problems += self.pictures.sync(apps)
        known = {k.lower() for k in failed}
        state = {
            **self.status(), "checkedAt": now_iso(), "problems": problems, "remaining": self.github.remaining, "token": self.config.token() is not None,
            "failed": sorted(a.id for a in apps if known & {r.lower() for r in a.repos}),
        }
        if "github" not in failed and "profile" not in failed:
            state["syncedAt"] = state["checkedAt"]
        write_json(self.config.data / "sync.json", state)
        self.publish()
        docs.build(self.config)
        troubles = self.mirror.run(apps, self.raws(apps), self.publish, stop)
        write_json(self.config.data / "sync.json", {**self.status(), "mirrorProblems": troubles, "mirroredAt": now_iso()})
        self.publish()
        return not problems and not troubles
