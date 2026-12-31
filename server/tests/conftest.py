from __future__ import annotations

import importlib.util
import sys
from collections.abc import Callable
from importlib.machinery import SourceFileLoader
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "testing"), str(ROOT / "server")]

from github import FakeGitHub  # noqa: E402

from mote.config import Config  # noqa: E402
from mote.db import Store, migrate  # noqa: E402
from mote.github import GitHub  # noqa: E402
from mote.sync import Sync  # noqa: E402

NOW = 1798050000.0  # 23 December 2026, when the answers were recorded.


class Bench:
    """A whole server's worth of state in a temporary folder, with a pretend GitHub."""

    def __init__(self, root: Path, fake: FakeGitHub, monkeypatch: pytest.MonkeyPatch, **env: str):
        for name, value in {"MOTE_STATE": str(root), "MOTE_KEEP_FREE_GB": "0", **env}.items():
            monkeypatch.setenv(name, value)
        self.now = NOW
        self.fake = fake
        self.config = Config.load()
        self.config.mirror.mkdir()
        migrate(self.config.db)
        self.store = Store(self.config.db)
        self.restart()

    def restart(self) -> None:
        self.github = GitHub(self.config, self.store, self.fake.client(), lambda: self.now)
        self.sync = Sync(self.config, self.store, self.github, lambda: self.now)


@pytest.fixture
def bench(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[..., Bench]:
    def make(fake: FakeGitHub | None = None, **env: str) -> Bench:
        return Bench(tmp_path, fake or FakeGitHub(), monkeypatch, **env)
    return make


@pytest.fixture
def ctl() -> Any:
    spec = importlib.util.spec_from_loader("motectl", SourceFileLoader("motectl", str(ROOT / "deploy/motectl")))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
