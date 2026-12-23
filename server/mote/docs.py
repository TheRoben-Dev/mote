"""My docs: the READMEs, changelogs and other documents of the apps, searchable with SQLite's FTS5."""

from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path
from typing import Any

from .article import fit, sentences
from .config import Config
from .files import read_json
from .manifest import load_apps
from .markup import plain, render, sections

MARK, END = "\x02", "\x03"


def index_path(config: Config) -> Path:
    return config.data / "docs.sqlite3"


def title_of(text: str, path: str, app: str) -> str:
    """Every document gets a name that makes sense outside its repo."""
    name = path.split("/")[-1].removesuffix(".md").replace("-", " ").replace("_", " ")
    known = {"README": "", "CHANGELOG": "changelog", "SECURITY": "security", "DEPLOY": "deployment"}
    if name in known:
        folder = path.split("/")[-2] if "/" in path else ""
        extra = known[name] or (folder if name == "README" and folder and folder != "docs" else "")
        found = re.search(r"^#\s+(.+)$", text, re.M) if name == "README" and folder else None
        if found:
            return plain(render(found[1]))
        return f"{app} {extra}".strip()
    return f"{app}: {name}"


def build(config: Config) -> int:
    """Writes a new index next to the old one, then replaces it. Searches that are running keep the old one."""
    apps = {a.id: a for a in load_apps(config.catalogue, config.etc)[0]}
    target = index_path(config)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(".docs.new.sqlite3")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    count = 0
    try:
        con.execute("PRAGMA journal_mode=OFF")
        con.execute("CREATE VIRTUAL TABLE docs USING fts5(title, heading, body, app UNINDEXED, path UNINDEXED, part UNINDEXED,"
                    " tokenize = \"unicode61 remove_diacritics 2\", prefix = '2 3')")
        for file in sorted((config.data / "docs").glob("*/*.json")):
            doc = read_json(file)
            if not doc or doc["app"] not in apps:
                continue
            title = title_of(doc["text"], doc["path"], apps[doc["app"]].name)
            for part, (heading, body) in enumerate(sections(doc["text"])):
                if part and len(body) < 30:
                    continue  # "See LICENSE." is no answer to anything.
                con.execute("INSERT INTO docs VALUES (?, ?, ?, ?, ?, ?)", (title, heading, body, doc["app"], doc["path"], part))
                count += 1
        con.commit()
    finally:
        con.close()
    os.replace(tmp, target)
    return count


def match_query(text: str) -> str:
    """What someone typed as an FTS5 query: every word has to be there, and the last one may be unfinished."""
    words = re.findall(r"\w+", text)
    return " ".join([*(f'"{w}"' for w in words[:-1]), f'"{words[-1]}" *']) if words else ""


def _open(config: Config) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{index_path(config)}?mode=ro", uri=True, timeout=2)
    con.row_factory = sqlite3.Row
    return con


def excerpt(body: str, words: list[str], limit: int = 260) -> str:
    """Whole sentences from the one that matches best, with marks around the words."""
    parts = sentences(re.sub(r"\s+", " ", body).strip())
    if not parts:
        return ""
    # Only the last word is matched by its start, the way the index was asked.
    pattern = re.compile("|".join([rf"\b{re.escape(w)}\b" for w in words[:-1]] + [rf"\b{re.escape(words[-1])}\w*"]), re.I)
    scores = [len({m.casefold() for m in pattern.findall(p)}) for p in parts]
    return pattern.sub(lambda m: f"{MARK}{m[0]}{END}", fit(parts[scores.index(max(scores)):], limit))


def search(config: Config, text: str, offset: int, limit: int) -> tuple[int, list[dict[str, Any]]]:
    query = match_query(text)
    if not query or not index_path(config).exists():
        return 0, []
    con = _open(config)
    try:
        # One result per document: its best section.
        rows = con.execute(
            "SELECT title, heading, app, path, part, body, bm25(docs, 8.0, 4.0, 1.0) AS score FROM docs WHERE docs MATCH ? ORDER BY score LIMIT 2000",
            (query,),
        ).fetchall()
    finally:
        con.close()
    best: dict[tuple[str, str], sqlite3.Row] = {}
    for row in rows:
        best.setdefault((row["app"], row["path"]), row)
    found, words = list(best.values()), re.findall(r"\w+", text.casefold())
    return len(found), [
        {"title": r["title"], "heading": r["heading"], "app": r["app"], "path": r["path"], "part": r["part"], "excerpt": excerpt(r["body"], words)}
        for r in found[offset:offset + limit]
    ]


def page(config: Config, app: str, path: str) -> dict[str, Any] | None:
    file = config.data / "docs" / app / f"{path.replace('/', '__')}.json"
    doc = read_json(file)
    apps = {a.id: a for a in load_apps(config.catalogue, config.etc)[0]}
    if not doc or doc.get("path") != path or app not in apps:
        return None
    html = render(doc["text"], doc["base"])
    toc: list[dict[str, Any]] = []

    def anchor(match: re.Match[str]) -> str:
        toc.append({"id": f"s{len(toc)}", "title": plain(match[2]), "level": int(match[1])})
        return f'<h{match[1]} id="{toc[-1]["id"]}">{match[2]}</h{match[1]}>'

    html = re.sub(r"<h([2-4])>(.*?)</h\1>", anchor, html, flags=re.S)
    return {"title": title_of(doc["text"], path, apps[app].name), "html": html, "toc": toc, "app": app, "source": doc["base"]}
