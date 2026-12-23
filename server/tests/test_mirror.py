"""Downloads that are cut off, altered, too large or in the way, and a mirror that works without GitHub."""

from __future__ import annotations

import hashlib
import json
from typing import Any

import httpx
import pytest
from github import FakeGitHub

from mote.files import read_json
from mote.manifest import load_apps

MB = 1_000_000


def data(seed: str, size: int = 3 * MB) -> bytes:
    return (hashlib.sha256(seed.encode()).digest() * (size // 32 + 1))[:size]


class Shop:
    """One made-up app, `lamp`, with a Mac and a Linux file."""

    def __init__(self, bench: Any, **env: str):
        self.fake = FakeGitHub(recorded=False)
        self.fake.add_repo("a/lamp")
        self.b = bench(self.fake, **env)
        self.b.config.catalogue.joinpath("apps").mkdir(parents=True)
        (self.b.config.catalogue / "ignored.yaml").write_text("{}")
        self.app("lamp")

    def app(self, name: str) -> None:
        (self.b.config.catalogue / f"apps/{name}.yaml").write_text(json.dumps({
            "name": name, "tagline": "x", "category": "utilities", "repo": f"a/{name}", "lines": [{"tag": "v{version}", "files": [
                {"name": f"{name}.dmg", "platform": "macos", "label": "Mac"}, {"name": f"{name}.tar.gz", "platform": "linux", "label": "Linux"}]}],
        }))

    def release(self, version: str, app: str = "lamp", size: int = 3 * MB, **kw: Any) -> dict[str, bytes]:
        files = {f"{app}.dmg": data(f"{app}{version}mac", size), f"{app}.tar.gz": data(f"{app}{version}linux", size // 2)}
        self.fake.add_release(f"a/{app}", f"v{version}", {**files, **kw.pop("extra", {})}, **kw)
        return files

    def run(self) -> list[str]:
        self.b.sync.run()
        problems: list[str] = self.b.sync.status()["mirrorProblems"]
        return problems

    def files(self) -> set[str]:
        root = self.b.config.mirror
        return {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() and ".partial" not in p.parts}

    def offered(self) -> dict[str, dict[str, Any]]:
        apps = read_json(self.b.config.data / "catalogue.json")["apps"]
        return {f["name"]: f for a in apps for ln in a["lines"] for f in ln["files"]}


@pytest.fixture
def shop(bench: Any, tmp_path: Any) -> Any:
    def make(**env: str) -> Shop:
        return Shop(bench, MOTE_CATALOGUE=str(tmp_path / "catalogue"), **env)
    return make


def names(version: str, app: str = "lamp") -> set[str]:
    return {f"{app}/{version}/{app}.dmg", f"{app}/{version}/{app}.tar.gz"}


def test_the_newest_and_two_older_versions_are_kept(shop: Any) -> None:
    s = shop()
    for version in ("1.0.0", "1.1.0", "1.2.0"):
        s.release(version)
    assert s.run() == []
    assert s.files() == names("1.0.0") | names("1.1.0") | names("1.2.0")
    s.release("1.3.0")
    assert s.run() == []
    assert s.files() == names("1.1.0") | names("1.2.0") | names("1.3.0")
    page = read_json(s.b.config.data / "apps/lamp.json")
    here = {h["version"]: [f["url"] for f in h["files"]] for h in page["history"]}
    assert here["1.1.0"] == ["/files/lamp/1.1.0/lamp.dmg", "/files/lamp/1.1.0/lamp.tar.gz"], "older versions can be downloaded from the app page"
    assert here["1.0.0"] == [None, None]


def test_old_versions_stay_until_the_new_one_is_complete(shop: Any) -> None:
    s = shop(MOTE_MIRROR_VERSIONS="1")
    s.release("1.0.0")
    s.run()
    s.release("1.1.0")
    s.fake.on_blob = lambda request, content: httpx.Response(500)
    assert len(s.run()) == 2
    assert s.files() == names("1.0.0")


def test_an_interrupted_download_continues_where_it_stopped(shop: Any) -> None:
    s = shop()
    files = s.release("1.0.0")
    ranges: list[str | None] = []

    def cut(request: httpx.Request, content: bytes) -> httpx.Response:
        ranges.append(request.headers.get("range"))

        def body() -> Any:
            yield content[:MB]
            raise httpx.ReadError("cable pulled")
        return httpx.Response(200, content=body())

    s.fake.on_blob = cut
    problems = s.run()
    assert len(problems) == 2 and all("interrupted" in p for p in problems)
    assert s.files() == set() and all(not f["mirrored"] and f["url"] is None for f in s.offered().values())
    s.b.restart()
    s.b.now += 3600
    s.fake.on_blob = None
    s.fake.log.clear()
    assert s.run() == []
    assert (s.b.config.mirror / "lamp/1.0.0/lamp.dmg").read_bytes() == files["lamp.dmg"]
    assert {status for url, status in s.fake.log if "/releases/download/" in url} == {206}


def test_a_server_that_ignores_ranges_starts_over(shop: Any) -> None:
    s = shop()
    files = s.release("1.0.0")
    state = {"cut": True}

    def answer(request: httpx.Request, content: bytes) -> httpx.Response:
        return httpx.Response(200, content=content[:MB] if state["cut"] else content)
    s.fake.on_blob = answer
    assert all("stopped at" in p for p in s.run())
    state["cut"] = False
    s.b.now += 3600
    assert s.run() == []
    assert (s.b.config.mirror / "lamp/1.0.0/lamp.dmg").read_bytes() == files["lamp.dmg"]


def test_a_corrupted_download_is_never_published(shop: Any) -> None:
    s = shop()
    s.release("1.0.0")
    s.fake.on_blob = lambda request, content: httpx.Response(200, content=b"!" + content[1:])
    problems = s.run()
    assert len(problems) == 2 and all("doesn't match the checksum in GitHub's digest" in p for p in problems)
    assert s.files() == set() and not list((s.b.config.mirror / ".partial").iterdir())
    s.fake.log.clear()
    assert len(s.run()) == 2, "still reported while it waits"
    assert not [u for u, _ in s.fake.log if "/releases/download/" in u], "tried again too soon"
    s.fake.on_blob = None
    s.b.now += 3600
    assert s.run() == []


def test_a_download_larger_than_announced_is_stopped(shop: Any) -> None:
    s = shop()
    s.release("1.0.0")
    s.fake.on_blob = lambda request, content: httpx.Response(200, content=content + b"x")
    assert all("larger than GitHub said" in p for p in s.run())
    assert s.files() == set() and not list((s.b.config.mirror / ".partial").iterdir())


@pytest.mark.parametrize("kind", ["SHA256SUMS", ".sha256", "notes"])
def test_every_kind_of_checksum_is_used_and_a_wrong_one_stops_the_file(shop: Any, kind: str) -> None:
    s = shop()

    def publish(version: str, wrong: bool) -> None:
        files = {n: data(f"lamp{version}{p}", MB if p == "mac" else MB // 2) for n, p in (("lamp.dmg", "mac"), ("lamp.tar.gz", "linux"))}
        hashes = {n: "0" * 64 if wrong else hashlib.sha256(c).hexdigest() for n, c in files.items()}
        sums = "\n".join(f"{h}  {n}" for n, h in hashes.items())
        single = {f"{n}.sha256": f"{h}  {n}\n".encode() for n, h in hashes.items()}
        extra = {"SHA256SUMS": {"SHA256SUMS": sums.encode()}, ".sha256": single, "notes": {}}[kind]
        s.release(version, size=MB, digest=False, extra=extra, body=sums if kind == "notes" else "")

    publish("1.0.0", wrong=False)
    assert s.run() == []
    proof = {"SHA256SUMS": "SHA256SUMS", ".sha256": "lamp.dmg.sha256", "notes": "the release notes"}[kind]
    assert s.offered()["lamp.dmg"]["proof"] == proof
    publish("1.1.0", wrong=True)
    assert len(s.run()) == 2
    assert s.files() == names("1.0.0")


def test_without_a_checksum_one_is_calculated_and_said_so(shop: Any) -> None:
    s = shop()
    files = s.release("1.0.0", digest=False)
    assert s.run() == []
    file = s.offered()["lamp.dmg"]
    assert file["proof"] is None and file["sha256"] == hashlib.sha256(files["lamp.dmg"]).hexdigest()


def test_a_full_disk_stops_downloads_before_they_start(shop: Any) -> None:
    s = shop(MOTE_KEEP_FREE_GB="100000000")
    s.release("1.0.0")
    assert all("have to stay free" in p for p in s.run())
    assert not [u for u, _ in s.fake.log if "/releases/download/" in u]


def test_older_versions_make_way_but_never_the_only_copy(shop: Any) -> None:
    s = shop(MOTE_MIRROR_LIMIT_GB="0.010")  # Room for two versions of 4.5 MB.
    s.release("1.0.0")
    s.release("1.1.0")
    s.run()
    assert s.files() == names("1.0.0") | names("1.1.0")
    s.fake.add_repo("a/desk")
    s.app("desk")
    s.release("1.0.0", app="desk")
    assert s.run() == []
    assert s.files() >= names("1.1.0") | names("1.0.0", "desk") and "lamp/1.0.0/lamp.dmg" not in s.files()
    s.fake.add_repo("a/sofa")
    s.app("sofa")
    s.release("1.0.0", app="sofa")
    assert any(p.startswith("sofa/1.0.0/sofa.dmg: doesn't fit") for p in s.run())
    assert s.files() >= names("1.1.0") | names("1.0.0", "desk"), "the only copies are untouched"


def test_downloads_survive_github_and_deleted_releases(shop: Any) -> None:
    s = shop()
    s.release("1.0.0")
    s.run()
    s.fake.down = True
    s.b.now += 100_000
    s.run()
    assert s.offered()["lamp.dmg"]["url"] == "/files/lamp/1.0.0/lamp.dmg"
    s.fake.down = False
    s.fake.releases["lamp"] = []
    s.b.now += 100_000
    s.run()
    assert s.files() == names("1.0.0")
    assert s.offered()["lamp.dmg"]["url"] and s.offered()["lamp.dmg"]["github"] is None


def test_a_file_that_was_removed_by_hand_comes_back(shop: Any) -> None:
    s = shop()
    s.release("1.0.0")
    s.run()
    (s.b.config.mirror / "lamp/1.0.0/lamp.dmg").unlink()
    (s.b.config.mirror / "lamp/1.0.0/lamp.tar.gz").write_bytes(b"short")
    assert s.run() == []
    assert s.files() == names("1.0.0")
    assert (s.b.config.mirror / "lamp/1.0.0/lamp.tar.gz").stat().st_size == 1_500_000


def test_a_missing_folder_is_reported_and_never_made(shop: Any) -> None:
    s = shop()
    s.release("1.0.0")
    s.b.config.mirror.rmdir()
    assert "is missing" in s.run()[0]
    assert not s.b.config.mirror.exists()


def test_files_of_an_app_whose_manifest_is_gone_stay(shop: Any) -> None:
    s = shop()
    s.release("1.0.0")
    s.run()
    (s.b.config.catalogue / "apps/lamp.yaml").unlink()
    s.run()
    assert s.files() == names("1.0.0") and load_apps(s.b.config.catalogue)[0] == []


def test_a_used_up_api_limit_does_not_stop_the_mirror(shop: Any) -> None:
    """The first fill of a real mirror needs more checksum files than the 60 questions an hour that GitHub allows without a token."""
    s = shop()
    for version in ("1.0.0", "1.1.0", "1.2.0"):
        files = {f"lamp.{kind}": data(f"lamp{version}{kind}") for kind in ("dmg", "tar.gz")}
        sums = {"SHA256SUMS": "".join(f"{hashlib.sha256(content).hexdigest()}  {name}\n" for name, content in files.items()).encode()}
        s.fake.add_release("a/lamp", f"v{version}", {**files, **sums})
    s.b.sync.read_github()
    s.b.github.blocked_until = s.b.now + 3600
    s.fake.limit = 0
    assert s.run() == [] and len(s.files()) == 6
    assert {row["proof"] for row in s.b.store.mirrored().values()} == {"SHA256SUMS"}
