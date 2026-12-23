"""Search and articles, against a real kiwix-serve with a small library. MOTE_KIWIX_SERVE can name another program, or a wrapper."""

from __future__ import annotations

import hashlib
import os
import shutil
import socket
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
import pytest
from starlette.testclient import TestClient

from mote import library
from mote.app import create_app
from mote.files import read_json, write_json
from mote.shelf import MARKER, Shelf

KIWIX = os.environ.get("MOTE_KIWIX_SERVE") or shutil.which("kiwix-serve")
pytestmark = pytest.mark.skipif(not KIWIX, reason="needs kiwix-serve")
SOURCE = "https://download.kiwix.org/zim/wikipedia/"


def name_of(edition: str) -> str:
    return f"wikipedia_en_all_nopic_{edition}.zim"


@pytest.fixture(scope="session")
def zims(tmp_path_factory: pytest.TempPathFactory) -> dict[str, bytes]:
    from library import make  # type: ignore[attr-defined]

    folder = tmp_path_factory.mktemp("zims")
    made = {e: make(folder / name_of(e), e).read_bytes() for e in ("2026-05", "2026-06")}
    made["no index"] = make(folder / "plain.zim", "2026-07", index=False).read_bytes()
    return made


class Kiwix:
    def __init__(self, folder: Path):
        self.folder = folder
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        self.process: subprocess.Popen[bytes] | None = None

    def start(self) -> None:
        self.process = subprocess.Popen(
            [str(KIWIX), "--port", str(self.port), "--address", "127.0.0.1", "--monitorLibrary", "--library", str(self.folder / "library.xml")],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            try:
                httpx.get(self.url + "/catalog/v2/root.xml")
                return
            except httpx.HTTPError:
                time.sleep(0.05)
        raise AssertionError("kiwix-serve didn't start")

    def stop(self) -> None:
        if self.process:
            self.process.kill()
            self.process.wait()
            self.process = None


class Source:
    """download.kiwix.org, with files that can be cut off or altered."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.sums: dict[str, str] = {}
        self.cut: int | None = None
        self.ranges: list[str | None] = []

    def add(self, edition: str, content: bytes) -> None:
        self.files[name_of(edition)] = content
        self.sums[name_of(edition)] = hashlib.sha256(content).hexdigest()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        name = request.url.path.split("/")[-1]
        if not name:
            rows = "".join(f'<a href="{n}">{n}</a><a href="{n}.sha256">{n}.sha256</a>' for n in self.files)
            return httpx.Response(200, text=rows + '<a href="wikipedia_en_all_maxi_2027-01.zim">other</a>')
        if name.endswith(".sha256"):
            return httpx.Response(200, text=f"{self.sums[name[:-7]]}  {name[:-7]}\n")
        content = self.files.get(name)
        if content is None:
            return httpx.Response(404)
        if request.method == "HEAD":
            return httpx.Response(200, headers={"content-length": str(len(content))})
        wanted = request.headers.get("range")
        self.ranges.append(wanted)
        start = int(wanted[6:-1]) if wanted else 0
        headers = {"content-length": str(len(content) - start)} | ({"content-range": f"bytes {start}-{len(content) - 1}/{len(content)}"} if wanted else {})
        end, self.cut = self.cut or len(content), None

        def body() -> Iterator[bytes]:
            for at in range(start, end, 4096):
                yield content[at:min(at + 4096, end)]
            if end < len(content):
                raise httpx.ReadError("gone")
        return httpx.Response(206 if wanted else 200, headers=headers, content=body())


class Both(httpx.BaseTransport):
    """The source is made up, kiwix-serve is real."""

    def __init__(self, source: Source):
        self.source, self.real = httpx.MockTransport(source), httpx.HTTPTransport()

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        return (self.source if request.url.host == "download.kiwix.org" else self.real).handle_request(request)


class Room:
    def __init__(self, bench: Any, tmp_path: Path, zims: dict[str, bytes], **env: str):
        self.zims, self.source = zims, Source()
        self.root = tmp_path / "library"
        self.root.mkdir()
        (self.root / MARKER).touch()
        self.kiwix = Kiwix(self.root)
        self.b = bench(None, MOTE_KIWIX=self.kiwix.url, **env)
        self.shelf = Shelf(self.b.config, httpx.Client(transport=Both(self.source)), lambda: self.b.now, patience=8)
        self.source.add("2026-05", zims["2026-05"])

    def ask(self) -> None:
        self.b.config.control.mkdir(exist_ok=True)
        (self.b.config.control / "library-wikipedia-en").touch()

    @property
    def entry(self) -> dict[str, Any]:
        return self.shelf.state().get("wikipedia-en", {})

    def installed(self) -> Room:
        self.shelf.run()
        self.kiwix.start()
        self.ask()
        self.shelf.run()
        assert self.entry.get("file") == name_of("2026-05"), self.entry
        return self

    def web(self) -> TestClient:
        return TestClient(create_app(self.b.config), base_url="http://mote.test")


@pytest.fixture
def room(bench: Any, tmp_path: Path, zims: dict[str, bytes]) -> Iterator[Any]:
    made: list[Room] = []

    def make(**env: str) -> Room:
        made.append(Room(bench, tmp_path, zims, **env))
        return made[-1]
    yield make
    for r in made:
        r.kiwix.stop()


# Downloading and switching

def test_nothing_is_downloaded_before_it_is_asked_for(room: Any) -> None:
    r = room()
    r.shelf.run()
    r.shelf.run()
    assert r.source.ranges == [] and "file" not in r.entry
    assert r.entry["offer"]["edition"] == "2026-05" and r.entry["offer"]["size"] == len(r.zims["2026-05"])
    assert not list(r.root.glob("*.zim"))


def test_an_interrupted_download_continues(room: Any) -> None:
    r = room()
    r.shelf.run()
    r.kiwix.start()
    r.ask()
    r.source.cut = 40_960
    r.shelf.run()
    assert "interrupted" in r.entry["problem"] and "file" not in r.entry
    r.b.now += 400
    r.shelf.run()
    assert r.entry["file"] == name_of("2026-05") and "problem" not in r.entry
    assert r.source.ranges[0] is None and r.source.ranges[1].startswith("bytes=") and r.source.ranges[1] != "bytes=0-"


def test_an_altered_download_is_thrown_away(room: Any) -> None:
    r = room()
    r.kiwix.start() if (r.root / "library.xml").exists() else None
    good = r.source.files[name_of("2026-05")]
    r.source.files[name_of("2026-05")] = good[:-5] + b"12345"
    r.shelf.run()
    r.ask()
    r.shelf.run()
    assert "checksum" in r.entry["problem"] and not list(r.root.glob("*.zim")) and not list((r.root / ".partial").iterdir())


def test_a_new_edition_replaces_the_old_one_while_searches_go_on(room: Any) -> None:
    r = room().installed()
    r.source.add("2026-06", r.zims["2026-06"])
    r.shelf.run()
    assert r.entry["edition"] == "2026-05", "it looks once a month"
    r.b.now += 31 * 24 * 3600
    with r.web() as c:
        assert c.get("/api/search/wikipedia-en", params={"q": "glacier"}).json()["total"] > 5
        r.shelf.run()
        assert r.entry["edition"] == "2026-06"
        assert [p.name for p in r.root.glob("*.zim")] == [name_of("2026-06")]
        assert "2026-06" in c.get("/api/library/wikipedia-en/article/North_Cascades_glacier_1").json()["html"]


def test_an_edition_that_cannot_be_searched_never_replaces_a_working_one(room: Any) -> None:
    r = room().installed()
    r.source.add("2026-07", r.zims["no index"])
    r.b.now += 31 * 24 * 3600
    r.shelf.run()
    assert r.entry["edition"] == "2026-05" and "full-text index" in r.entry["problem"]
    with r.web() as c:
        assert c.get("/api/search/wikipedia-en", params={"q": "glacier"}).json()["total"] > 5


def test_without_room_for_both_the_old_one_stays(room: Any) -> None:
    r = room(MOTE_LIBRARY_LIMIT_GB="0.0001").installed()
    r.source.add("2026-06", r.zims["2026-06"])
    r.b.now += 31 * 24 * 3600
    r.shelf.run()
    assert r.entry["edition"] == "2026-05" and "while both editions are here" in r.entry["problem"]


def test_a_missing_disk_is_never_filled(room: Any) -> None:
    r = room().installed()
    r.root.rename(r.root.with_name("unplugged"))
    r.root.mkdir()
    r.ask()
    r.shelf.run()
    assert list(r.root.iterdir()) == []
    with r.web() as c:
        settings = c.get("/api/settings").json()
        assert settings["library"]["available"] is False and settings["libraries"][0]["state"] in {"no_folder", "ready"}
        assert c.get("/health").status_code == 200


# Searching

def test_search_results_are_whole_sentences(room: Any) -> None:
    with room().installed().web() as c:
        value = c.get("/api/search/wikipedia-en", params={"q": "glacier"}).json()
        assert value["best"]["title"] == "Glacier" and value["best"]["lead"].startswith("A glacier is a persistent body of dense ice")
        assert "[1]" not in value["best"]["lead"] and "/ˈ" not in value["best"]["lead"]
        assert len(value["results"]) == 10 and value["total"] > 10
        for result in value["results"]:
            assert library.MARK in result["excerpt"] and "<" not in result["excerpt"] and "[" not in result["excerpt"], result
            assert result["excerpt"].rstrip().endswith((".", "…"))
        more = c.get("/api/search/wikipedia-en", params={"q": "glacier", "offset": 10}).json()
        assert {r["path"] for r in more["results"]}.isdisjoint({r["path"] for r in value["results"]})


def test_more_than_a_thousand_results(room: Any, tmp_path: Path) -> None:
    """Kiwix writes 1,212, and only once there are that many. The full Wikipedia has them for almost every word."""
    from library import make  # type: ignore[attr-defined]

    r = room()
    r.source.add("2026-05", make(tmp_path / "large.zim", "2026-05", extra=1210).read_bytes())
    with r.installed().web() as c:
        for offset in (0, 1100):
            answer = c.get("/api/search/wikipedia-en", params={"q": "glacier", "offset": offset})
            assert answer.status_code == 200 and answer.json()["total"] > 1000 and len(answer.json()["results"]) == 10


def test_no_results_offer_close_titles(room: Any) -> None:
    with room().installed().web() as c:
        value = c.get("/api/search/wikipedia-en", params={"q": "glacierz"}).json()
        assert value["total"] == 0 and any(t["title"].startswith("Glacier") for t in value["close"])
        assert c.get("/api/search/wikipedia-en", params={"q": "qqqqqqxx"}).json()["close"] == []


def test_suggestions_and_awkward_titles(room: Any) -> None:
    with room().installed().web() as c:
        titles = c.get("/api/suggest", params={"q": "gla"}).json()["titles"]
        assert titles[0]["title"].startswith("Glacier") and titles[0]["library"] == "wikipedia-en"
        for query, title in (("ac/dc", "AC/DC"), ("what is life?", "What Is Life?")):
            best = c.get("/api/search/wikipedia-en", params={"q": query}).json()["best"]
            assert best["title"] == title
            assert c.get(f"/api/library/wikipedia-en/article/{quote(best['path'])}").json()["title"] == title


def test_typing_asks_kiwix_for_titles_once(room: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    asked = []
    real = library.Libraries._get

    async def counted(self: Any, path: str, *rest: Any) -> Any:
        asked.append(path)
        return await real(self, path, *rest)

    monkeypatch.setattr(library.Libraries, "_get", counted)
    with room().installed().web() as c:
        assert c.get("/api/suggest", params={"q": "gla"}).json()["titles"]
    assert asked.count("/suggest") == 1


# Articles

def test_an_article_is_rebuilt_without_anything_of_its_own(room: Any) -> None:
    with room().installed().web() as c:
        page = c.get("/api/library/wikipedia-en/article/Glacier").json()
        html = page["html"]
        for gone in (
            "<script", "onerror", "javascript:", "evil.example", "Navigation that", "infobox", "<style", "Contents", "Gallery", "Schlatenkees", "File:",
        ):
            assert gone not in html, gone
        assert [t["id"] for t in page["toc"]] == ["Etymology_and_related_terms", "Types", "By_size", "By_thermal_state", "Motion", "See_also"]
        assert '<h3 id="By_size">' in html and '<table class="facts">' in html and '<table class="data">' in html
        assert 'href="/read/wikipedia-en/Ice#Physical_properties"' in html
        assert 'href="/read/wikipedia-en/Ice%3A_A_Memoir"' in html
        assert 'class="ext"' in html and 'rel="noopener noreferrer"' in html
        assert 'class="ref"' in html and '<a href="#cite_note-1"' in html and 'id="cite_note-1"' in page["references"]
        assert page["live"] == "https://en.wikipedia.org/wiki/Glacier" and page["edition"] == "2026-05" and page["license"]["name"].startswith("CC BY-SA")
        source = html.split('src="')[1].split('"')[0]
        picture = c.get(source)
        assert picture.headers["content-type"] == "image/svg+xml" and "sandbox" in picture.headers["content-security-policy"]


def test_redirects_previews_and_missing_articles(room: Any) -> None:
    with room().installed().web() as c:
        assert c.get("/api/library/wikipedia-en/article/Glaciers").json()["path"] == "Glacier"
        short = c.get("/api/library/wikipedia-en/article/Glacier", params={"preview": 1}).json()
        assert len(short["paragraphs"]) == 2 and "Types" in short["sections"] and "html" not in short
        assert c.get("/api/library/wikipedia-en/article/No_such_thing").status_code == 404
        assert c.get("/api/library/wikipedia-en/file/Glacier").status_code == 404
        assert c.get("/api/library/klingon/article/Glacier").status_code == 404


# When it's off or slow

def test_mote_works_without_the_library(room: Any) -> None:
    r = room().installed()
    r.kiwix.stop()
    with r.web() as c:
        answer = c.get("/api/search/wikipedia-en", params={"q": "glacier"})
        assert answer.status_code == 503 and answer.json()["error"] == "library_offline"
        assert c.get("/api/search/docs", params={"q": "glacier"}).status_code == 200
        health = c.get("/health")
        assert health.status_code == 200 and health.json()["library"][0]["state"] == "offline"
        r.kiwix.start()
        assert c.get("/api/search/wikipedia-en", params={"q": "glacier"}).status_code == 200


def test_a_slow_library_gives_up_in_time(room: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    r = room().installed()
    r.kiwix.stop()
    monkeypatch.setattr(library, "SUGGEST_SECONDS", 0.3)
    with socket.socket() as deaf:
        deaf.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        deaf.bind(("127.0.0.1", r.kiwix.port))
        deaf.listen()
        with r.web() as c:
            started = time.monotonic()
            answer = c.get("/api/suggest", params={"q": "gla"})
            assert time.monotonic() - started < 1.5 and answer.json().get("problem") == "library_slow"


def test_state_survives_a_restart(room: Any) -> None:
    r = room().installed()
    assert read_json(r.b.config.data / "library.json")["wikipedia-en"]["edition"] == "2026-05"
    write_json(r.b.config.status / "folders.json", {"library": "/mnt/big"})
    with r.web() as c:
        assert c.get("/api/settings").json()["library"]["folder"] == "/mnt/big"
