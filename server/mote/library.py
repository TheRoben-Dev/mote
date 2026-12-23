"""The library: asks kiwix-serve, and turns its answers into Mote's own. The browser never talks to kiwix-serve.

Kiwix may be off, missing, restarting or slow. Every call has a deadline and fails with a code the page has words for.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections import OrderedDict
from datetime import datetime
from html import unescape
from typing import Any
from urllib.parse import quote, unquote, urlsplit

import httpx
from lxml import etree

from . import article
from .config import Config
from .files import read_json
from .manifest import Library, load_libraries

log = logging.getLogger("mote.library")
SUGGEST_SECONDS, SEARCH_SECONDS, ARTICLE_SECONDS = 2.0, 15.0, 10.0
EXCERPT_SECONDS = 0.8  # After this, results go out with the excerpts Kiwix made.
MARK, END = "\x02", "\x03"
MAX_ARTICLE = 20_000_000


class LibraryError(Exception):
    def __init__(self, code: str, status: int, to: str | None = None):
        super().__init__(code)
        self.code, self.status, self.to = code, status, to


def words_of(text: str) -> list[str]:
    return [w for w in re.findall(r"\w+", text.casefold()) if len(w) > 1 or w.isdigit()] or re.findall(r"\w+", text.casefold())


def same(a: str, b: str) -> bool:
    return re.sub(r"[\W_]+", " ", a.casefold()).strip() == re.sub(r"[\W_]+", " ", b.casefold()).strip()


def mark(text: str, words: list[str]) -> str:
    """Puts marks around the words that were searched for. The page turns them into elements, so no markup is sent."""
    if not words:
        return text
    pattern = "|".join(re.escape(w[:-1] if len(w) > 4 and w.endswith("s") else w) for w in sorted(set(words), key=len, reverse=True))
    return re.sub(rf"\b(?:{pattern})\w{{0,3}}", lambda m: f"{MARK}{m[0]}{END}", text, flags=re.I)


def tidy_snippet(raw: str) -> str:
    """Kiwix's own excerpt, when there was no time to make a better one."""
    text = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", raw))).strip(". ")
    text = re.sub(r"\[\s*(\d+|[a-z]|citation needed)\s*\]", "", text)
    start = re.search(r"(?<=[.!?] )[A-Z]", text[:120])
    return (text[start.start():] if start else "…" + text) + "…"


class Libraries:
    def __init__(self, config: Config, client: httpx.AsyncClient | None = None):
        self.config = config
        self.client = client or httpx.AsyncClient(base_url=config.kiwix or "http://kiwix.invalid", limits=httpx.Limits(max_connections=24))
        self.pages: OrderedDict[tuple[str, str], tuple[str, bytes]] = OrderedDict()

    @property
    def shelf(self) -> list[Library]:
        """Libraries that have a file to serve. Without one, nothing about them shows up in the interface."""
        if not self.config.kiwix:
            return []
        active = self.active()
        return [lib for lib in load_libraries(self.config.catalogue, self.config.etc) if active.get(lib.id, {}).get("file")]

    def active(self) -> dict[str, dict[str, Any]]:
        found: dict[str, dict[str, Any]] = read_json(self.config.data / "library.json", {})
        return found

    def _find(self, name: str) -> tuple[Library, str, dict[str, Any]]:
        for lib in self.shelf:
            if lib.id == name:
                entry = self.active()[name]
                return lib, entry["file"].removesuffix(".zim"), entry
        raise LibraryError("no_library", 404)

    async def _get(self, path: str, params: dict[str, Any] | None, seconds: float) -> httpx.Response:
        """One retry, because kiwix-serve restarts in a second or two when an edition changes."""
        deadline = time.monotonic() + seconds
        while True:
            left = deadline - time.monotonic()
            try:
                async with asyncio.timeout(max(left, 0.05)):
                    return await self.client.get(path, params=params, timeout=max(left, 0.05), follow_redirects=False)
            except (TimeoutError, httpx.TimeoutException):
                raise LibraryError("library_slow", 504) from None
            except httpx.HTTPError:
                if deadline - time.monotonic() < 0.6:
                    raise LibraryError("library_offline", 503) from None
                if isinstance(self.client._transport, httpx.MockTransport):
                    raise LibraryError("library_offline", 503) from None
                await asyncio.sleep(0.5)
                deadline = min(deadline, time.monotonic() + 1.5)

    async def close(self) -> None:
        await self.client.aclose()

    # Titles

    async def _titles(self, book: str, text: str, count: int) -> list[dict[str, str]]:
        response = await self._get("/suggest", {"content": book, "term": text, "count": count}, SUGGEST_SECONDS)
        if response.status_code != 200:
            raise LibraryError("library_offline", 503)
        try:
            items = response.json()
            return [{"title": unescape(i["value"]), "path": i["path"]} for i in items if i.get("kind") == "path"]
        except (ValueError, KeyError, TypeError, AttributeError):
            log.error("kiwix-serve's /suggest has changed its answer")
            raise LibraryError("library_changed", 502) from None

    async def suggest(self, text: str, count: int = 7) -> list[dict[str, str]]:
        out = []
        for lib in self.shelf:
            _, book, _ = self._find(lib.id)
            # Asked once and used twice: on the full Wikipedia, the first letters of a word can take Kiwix a second.
            asked = asyncio.create_task(self._titles(book, text, 10))
            titles, exact = await asyncio.gather(asked, self._exact(book, text, asked))
            found = titles[:count]
            if exact and not any(t["path"] == exact[0] or same(t["title"], text) for t in found):
                title, _ = await asyncio.to_thread(article.parse, exact[1])
                found = [{"title": title or exact[0].replace("_", " "), "path": exact[0]}, *found[:count - 1]]
            # An exact title first, then shorter ones. Kiwix sorts by its own idea of a match.
            found.sort(key=lambda t: (not same(t["title"], text), not (exact and t["path"] == exact[0]), not t["title"].casefold().startswith(text.casefold())))
            out += [{**t, "library": lib.id, "name": lib.name} for t in found]
        return out

    # Full text

    async def search(self, name: str, text: str, offset: int, limit: int) -> dict[str, Any]:
        lib, book, _ = self._find(name)
        words = words_of(text)
        query = {"content": book, "pattern": text, "format": "xml", "start": offset + 1, "pageLength": limit}
        started = time.monotonic()
        if offset:
            response, best = await self._get("/search", query, SEARCH_SECONDS), None
        else:
            response, best = await asyncio.gather(self._get("/search", query, SEARCH_SECONDS), self._best(lib, book, text))
        if response.status_code == 400:
            # What Kiwix answers when a file has no full-text index.
            raise LibraryError("library_no_index", 501)
        if response.status_code != 200:
            raise LibraryError("library_offline", 503)
        try:
            tree = etree.fromstring(response.content, etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False))
            total = int((tree.findtext(".//{*}totalResults") or "0").replace(",", ""))  # Kiwix writes 12,345.
        except (etree.XMLSyntaxError, ValueError):
            log.error("kiwix-serve's /search has changed its answer")
            raise LibraryError("library_changed", 502) from None
        found = []
        for item in tree.iter("item"):
            path = unquote(urlsplit(item.findtext("link") or "").path).partition(f"/content/{book}/")[2]
            if path:
                raw = "".join(str(t) for t in item.xpath("description//text()"))
                found.append({"title": item.findtext("title") or path, "path": path, "snippet": raw})
        excerpts = await self._excerpts(book, [f["path"] for f in found], words)
        results = [
            {"library": lib.id, "title": f["title"], "path": f["path"], "excerpt": mark(excerpts.get(f["path"]) or tidy_snippet(f["snippet"]), words)}
            for f in found
        ]
        close = await self.near(lib, book, text) if not total and not offset else []
        return {"total": total, "results": results, "best": best, "close": close, "ms": round((time.monotonic() - started) * 1000)}

    async def _best(self, lib: Library, book: str, text: str) -> dict[str, Any] | None:
        """The article whose title is what was typed, with its opening lines."""
        found = await self._exact(book, text)
        if found is None:
            return None
        path, content = found
        page = await asyncio.to_thread(article.preview, content)
        opening = page["paragraphs"][0] if page["paragraphs"] else ""
        return {"library": lib.id, "title": page["title"] or path.replace("_", " "), "path": path, "lead": opening}

    async def _exact(self, book: str, text: str, asked: asyncio.Task[list[dict[str, str]]] | None = None) -> tuple[str, bytes] | None:
        """Asks for the article by name. Kiwix's suggestions can leave the exact title out when many others contain the same word."""
        words = " ".join(text.split())
        small = {"a", "an", "and", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with"}
        titled = " ".join(w if w in small and i else w[:1].upper() + w[1:] for i, w in enumerate(words.split(" ")))
        for name in dict.fromkeys((words[:1].upper() + words[1:], titled, words[:1].upper() + words[1:].lower())):
            try:
                return await self._page(book, name.replace(" ", "_"))
            except LibraryError as error:
                if error.status != 404:
                    return None
        try:
            for title in await (asked or self._titles(book, text, 10)):
                if same(title["title"], text):
                    return await self._page(book, title["path"])
        except LibraryError:
            pass
        return None

    async def _excerpts(self, book: str, paths: list[str], words: list[str]) -> dict[str, str]:
        """Reads the articles themselves, because Kiwix's excerpts run through tables and stop in the middle of sentences."""
        gate = asyncio.Semaphore(6)

        async def one(path: str) -> tuple[str, str]:
            async with gate:
                _, content = await self._page(book, path)
                return path, await asyncio.to_thread(lambda: article.excerpt(article.parse(content)[1], words))

        tasks = [asyncio.create_task(one(p)) for p in paths]
        if not tasks:
            return {}
        done, late = await asyncio.wait(tasks, timeout=EXCERPT_SECONDS)
        for task in late:
            task.cancel()
        return dict(t.result() for t in done if not t.cancelled() and t.exception() is None)

    async def near(self, lib: Library, book: str, text: str) -> list[dict[str, str]]:
        """Titles close to a query that found nothing: fewer words, then the start of the longest one."""
        words = text.split()
        tries = [" ".join(words[:n]) for n in range(len(words) - 1, 0, -1)]
        longest = max(words, key=len, default="")
        tries += [longest[:n] for n in range(len(longest) - 1, 2, -1)]
        for attempt in tries[:8]:
            try:
                if titles := await self._titles(book, attempt, 5):
                    return [{**t, "library": lib.id} for t in titles]
            except LibraryError:
                return []
        return []

    # Articles

    async def _page(self, book: str, path: str) -> tuple[str, bytes]:
        """An article's file and its real path, following redirects such as "CO2" to "Carbon dioxide"."""
        key = (book, path)
        if key in self.pages:
            self.pages.move_to_end(key)
            return self.pages[key]
        current = path
        for _ in range(5):
            response = await self._get(f"/raw/{book}/content/{quote(current)}", None, ARTICLE_SECONDS)
            if response.status_code in (301, 302, 303, 307, 308):
                target = unquote(urlsplit(response.headers.get("location", "")).path)
                current = target.partition(f"/{book}/")[2].removeprefix("content/")
                if current:
                    continue
            if response.status_code == 404 or not current:
                raise LibraryError("no_article", 404)
            if response.status_code != 200 or len(response.content) > MAX_ARTICLE:
                raise LibraryError("library_offline", 503)
            if "html" not in response.headers.get("content-type", ""):
                raise LibraryError("no_article", 404)
            self.pages[key] = current, response.content
            while len(self.pages) > 60:
                self.pages.popitem(last=False)
            return self.pages[key]
        raise LibraryError("no_article", 404)

    async def article(self, name: str, path: str, short: bool = False) -> dict[str, Any]:
        lib, book, entry = self._find(name)
        real, content = await self._page(book, path)
        common = {
            "library": lib.id, "path": real, "edition": entry.get("edition"), "source": lib.name, "license": lib.license,
            "live": lib.live.replace("{path}", quote(real)),
        }
        if short:
            return {**common, **await asyncio.to_thread(article.preview, content)}
        page = await asyncio.to_thread(article.rebuild, content, real, f"/read/{lib.id}", f"/api/library/{lib.id}/file")
        return {**common, **page}

    async def picture(self, name: str, path: str) -> tuple[str, bytes]:
        _, book, _ = self._find(name)
        response = await self._get(f"/raw/{book}/content/{quote(path)}", None, ARTICLE_SECONDS)
        kind = response.headers.get("content-type", "").split(";")[0]
        if response.status_code != 200 or kind not in {"image/svg+xml", "image/png", "image/webp"}:
            raise LibraryError("not_found", 404)
        return kind, response.content

    # Status

    def folder(self) -> dict[str, Any]:
        """Where the files are, and how full that disk is. The librarian measures it, because this program can't see the folder."""
        found = read_json(self.config.data / "shelf.json", {})
        at = found.get("at")
        recent = isinstance(at, str) and time.time() - datetime.fromisoformat(at).timestamp() < 180
        return {
            "folder": read_json(self.config.status / "folders.json", {}).get("library"), "available": bool(recent and found.get("available")),
            "disk": found.get("disk") if recent else None, "limit": self.config.library_limit, "keepFree": self.config.keep_free,
        }

    async def status(self) -> list[dict[str, Any]]:
        """For Settings and /health. A library is never a reason to call Mote unhealthy."""
        out = []
        active, folder = self.active(), self.folder()
        for lib in load_libraries(self.config.catalogue, self.config.etc):
            entry = active.get(lib.id, {})
            state = "off" if not self.config.kiwix else "missing" if folder["available"] else "no_folder"
            if self.config.kiwix and entry.get("file"):
                try:
                    response = await self._get("/catalog/v2/root.xml", None, 1.5)
                    state = "ready" if response.status_code == 200 else "offline"
                except LibraryError as error:
                    state = "slow" if error.code == "library_slow" else "offline"
            out.append({
                "id": lib.id, "name": lib.name, "title": lib.title, "state": state, "edition": entry.get("edition"), "size": entry.get("size"),
                "download": entry.get("download"), "offer": entry.get("offer"), "problem": entry.get("problem"), "checkedAt": entry.get("checkedAt"),
                "wanted": bool(entry.get("wanted")),
            })
        return out
