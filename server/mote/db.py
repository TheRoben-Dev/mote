"""What Mote has to remember, in SQLite: releases, what is mirrored, failed downloads, dismissed suggestions
and who is signed in.

Remembering releases matters. If GitHub loses one, its mirrored files still have a name, a date and notes here.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

# Append only. Never edit an entry that has shipped.
MIGRATIONS: list[str] = [
    """
    CREATE TABLE http (url TEXT PRIMARY KEY, etag TEXT NOT NULL, at INTEGER NOT NULL) WITHOUT ROWID;
    CREATE TABLE repos (repo TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
    CREATE TABLE releases (
      repo TEXT NOT NULL, id INTEGER NOT NULL, tag TEXT NOT NULL, value TEXT NOT NULL, gone INTEGER NOT NULL DEFAULT 0,
      PRIMARY KEY (repo, id)
    ) WITHOUT ROWID;
    CREATE TABLE mirror (
      app TEXT NOT NULL, version TEXT NOT NULL, name TEXT NOT NULL, size INTEGER NOT NULL, sha256 TEXT NOT NULL,
      proof TEXT, at INTEGER NOT NULL, PRIMARY KEY (app, version, name)
    ) WITHOUT ROWID;
    CREATE TABLE attempts (key TEXT PRIMARY KEY, count INTEGER NOT NULL, next INTEGER NOT NULL, error TEXT NOT NULL) WITHOUT ROWID;
    CREATE TABLE dismissed (key TEXT PRIMARY KEY) WITHOUT ROWID;
    """,
    """
    CREATE TABLE sessions (
      token TEXT PRIMARY KEY, person TEXT NOT NULL, name TEXT NOT NULL, admin INTEGER NOT NULL, expires INTEGER NOT NULL
    ) WITHOUT ROWID
    """,
]
SCHEMA = len(MIGRATIONS)


class SchemaError(RuntimeError):
    pass


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=15, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=FULL")
    return con


@contextmanager
def transaction(con: sqlite3.Connection) -> Iterator[None]:
    con.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        con.execute("ROLLBACK")
        raise
    con.execute("COMMIT")


def schema_version(con: sqlite3.Connection) -> int:
    return int(con.execute("PRAGMA user_version").fetchone()[0])


def migrate(path: Path) -> tuple[int, int]:
    con = connect(path)
    try:
        before = schema_version(con)
        if before > SCHEMA:
            raise SchemaError(f"database schema {before} is newer than this version supports ({SCHEMA})")
        for number in range(before, SCHEMA):
            with transaction(con):
                for statement in MIGRATIONS[number].split(";"):
                    if statement.strip():
                        con.execute(statement)
                con.execute(f"PRAGMA user_version = {number + 1}")
        return before, SCHEMA
    finally:
        con.close()


class Store:
    def __init__(self, path: Path):
        self.path = path
        with self.session() as con:
            found = schema_version(con)
        if found != SCHEMA:
            raise SchemaError(f"database schema is {found}, expected {SCHEMA}: run `mote migrate`")

    @contextmanager
    def session(self) -> Iterator[sqlite3.Connection]:
        con = connect(self.path)
        try:
            yield con
        finally:
            con.close()

    def check(self) -> None:
        with self.session() as con:
            con.execute("SELECT count(*) FROM releases").fetchone()

    # GitHub

    def etag(self, url: str) -> tuple[str, int] | None:
        with self.session() as con:
            row = con.execute("SELECT etag, at FROM http WHERE url = ?", (url,)).fetchone()
            return (row["etag"], row["at"]) if row else None

    def save_etag(self, url: str, etag: str | None, at: int) -> None:
        with self.session() as con:
            if etag:
                con.execute("INSERT OR REPLACE INTO http VALUES (?, ?, ?)", (url, etag, at))
            else:
                con.execute("DELETE FROM http WHERE url = ?", (url,))

    def repos(self) -> dict[str, dict[str, Any]]:
        with self.session() as con:
            return {r["repo"]: json.loads(r["value"]) for r in con.execute("SELECT * FROM repos")}

    def save_repo(self, repo: str, value: dict[str, Any]) -> None:
        with self.session() as con:
            con.execute("INSERT OR REPLACE INTO repos VALUES (?, ?)", (repo.lower(), json.dumps(value)))

    def forget_repos(self, keep: Iterable[str]) -> None:
        with self.session() as con, transaction(con):
            for repo in {r["repo"] for r in con.execute("SELECT repo FROM repos")} - {k.lower() for k in keep}:
                con.execute("DELETE FROM repos WHERE repo = ?", (repo,))

    def releases(self, repo: str) -> list[dict[str, Any]]:
        with self.session() as con:
            rows = con.execute("SELECT value, gone FROM releases WHERE repo = ?", (repo.lower(),))
            return [{**json.loads(r["value"]), "gone": bool(r["gone"])} for r in rows]

    def save_releases(self, repo: str, found: list[dict[str, Any]], url: str, etag: str | None, at: int) -> None:
        """Replaces what is known about a repo. Releases that are no longer on GitHub are kept and marked."""
        repo = repo.lower()
        with self.session() as con, transaction(con):
            con.execute("UPDATE releases SET gone = 1 WHERE repo = ?", (repo,))
            con.executemany(
                "INSERT OR REPLACE INTO releases (repo, id, tag, value, gone) VALUES (?, ?, ?, ?, 0)",
                [(repo, r["id"], r["tag"], json.dumps(r)) for r in found],
            )
            if etag:
                con.execute("INSERT OR REPLACE INTO http VALUES (?, ?, ?)", (url, etag, at))

    # Mirror

    def mirrored(self) -> dict[tuple[str, str, str], dict[str, Any]]:
        with self.session() as con:
            return {(r["app"], r["version"], r["name"]): dict(r) for r in con.execute("SELECT * FROM mirror")}

    def mirrored_file(self, app: str, version: str, name: str) -> dict[str, Any] | None:
        with self.session() as con:
            row = con.execute("SELECT * FROM mirror WHERE app = ? AND version = ? AND name = ?", (app, version, name)).fetchone()
            return dict(row) if row else None

    def save_mirrored(self, app: str, version: str, name: str, size: int, sha256: str, proof: str | None, at: int) -> None:
        with self.session() as con:
            con.execute("INSERT OR REPLACE INTO mirror VALUES (?, ?, ?, ?, ?, ?, ?)", (app, version, name, size, sha256, proof, at))

    def forget_mirrored(self, app: str, version: str, name: str) -> None:
        with self.session() as con:
            con.execute("DELETE FROM mirror WHERE app = ? AND version = ? AND name = ?", (app, version, name))

    # Failed downloads wait longer each time.

    def attempts(self) -> dict[str, dict[str, Any]]:
        with self.session() as con:
            return {r["key"]: dict(r) for r in con.execute("SELECT * FROM attempts")}

    def failed(self, key: str, error: str, now: int) -> None:
        with self.session() as con, transaction(con):
            row = con.execute("SELECT count FROM attempts WHERE key = ?", (key,)).fetchone()
            count = (row["count"] if row else 0) + 1
            wait = min(24 * 3600, 300 * 2 ** min(count - 1, 10))
            con.execute("INSERT OR REPLACE INTO attempts VALUES (?, ?, ?, ?)", (key, count, now + wait, error[:300]))

    def succeeded(self, key: str) -> None:
        with self.session() as con:
            con.execute("DELETE FROM attempts WHERE key = ?", (key,))

    # Suggestions

    def dismissed(self) -> set[str]:
        with self.session() as con:
            return {r["key"] for r in con.execute("SELECT key FROM dismissed")}

    def dismiss(self, key: str) -> None:
        with self.session() as con:
            con.execute("INSERT OR IGNORE INTO dismissed VALUES (?)", (key,))

    # Who is signed in. Only a digest of each cookie is kept, so a copy of the database lets nobody in.

    def save_session(self, token: str, person: str, name: str, admin: bool, expires: int) -> None:
        with self.session() as con:
            con.execute("INSERT INTO sessions VALUES (?, ?, ?, ?, ?)", (token, person, name, admin, expires))

    def find_session(self, token: str, now: int) -> dict[str, Any] | None:
        with self.session() as con:
            row = con.execute("SELECT * FROM sessions WHERE token = ? AND expires > ?", (token, now)).fetchone()
            return dict(row) if row else None

    def drop_session(self, token: str) -> None:
        """Signs one browser out, and clears the ones that ran out."""
        with self.session() as con:
            con.execute("DELETE FROM sessions WHERE token = ? OR expires < unixepoch()", (token,))
