"""Paths and settings, all from the environment so containers and tests share one code path."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GB = 1_000_000_000


def _path(name: str, default: Path) -> Path:
    return Path(os.environ.get(name, str(default)))


def _number(name: str, default: float) -> float:
    return float(os.environ.get(name) or default)


@dataclass(frozen=True)
class Config:
    version: str
    db: Path
    data: Path
    control: Path
    status: Path
    etc: Path
    mirror: Path
    library: Path
    catalogue: Path
    static: Path
    changelog: Path
    owner: str
    github: str
    raw: str
    kiwix: str
    login: str
    address: str
    sync_minutes: float
    mirror_versions: int
    mirror_limit: int
    library_limit: int
    keep_free: int

    @staticmethod
    def load() -> Config:
        state = _path("MOTE_STATE", REPO / ".state")
        return Config(
            version=os.environ.get("MOTE_VERSION", "0.0.0-dev"),
            db=_path("MOTE_DB", state / "db" / "mote.sqlite3"),
            data=_path("MOTE_DATA", state / "data"),
            control=_path("MOTE_CONTROL", state / "control"),
            status=_path("MOTE_STATUS", state / "status"),
            etc=_path("MOTE_ETC", state / "etc"),
            mirror=_path("MOTE_MIRROR", state / "mirror"),
            library=_path("MOTE_LIBRARY", state / "library"),
            catalogue=_path("MOTE_CATALOGUE", REPO / "catalogue"),
            static=_path("MOTE_STATIC", REPO / "web" / "dist"),
            changelog=_path("MOTE_CHANGELOG", REPO / "CHANGELOG.md"),
            owner=os.environ.get("MOTE_OWNER", "TheRoben-Dev"),
            github=os.environ.get("MOTE_GITHUB_API", "https://api.github.com"),
            raw=os.environ.get("MOTE_GITHUB_RAW", "https://raw.githubusercontent.com"),
            kiwix=os.environ.get("MOTE_KIWIX", ""),
            login=os.environ.get("MOTE_LOGIN", "").rstrip("/"),
            address=os.environ.get("MOTE_ADDRESS", "").rstrip("/"),
            sync_minutes=_number("MOTE_SYNC_MINUTES", 30),
            mirror_versions=max(1, int(_number("MOTE_MIRROR_VERSIONS", 3))),
            mirror_limit=int(_number("MOTE_MIRROR_LIMIT_GB", 30) * GB),
            library_limit=int(_number("MOTE_LIBRARY_LIMIT_GB", 120) * GB),
            keep_free=int(_number("MOTE_KEEP_FREE_GB", 20) * GB),
        )

    def __post_init__(self) -> None:
        if self.login and not self.address:
            raise ValueError("MOTE_LOGIN also needs MOTE_ADDRESS, the address people open Mote at")

    @property
    def user_agent(self) -> str:
        return f"Mote/{self.version} (self-hosted)"

    def token(self) -> str | None:
        """Read each time, so adding or removing the file needs no restart. Only the worker's container can see it."""
        try:
            return (self.etc / "private" / "github-token").read_text("utf-8").strip() or None
        except OSError:
            return None
