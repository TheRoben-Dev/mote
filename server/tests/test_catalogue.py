"""Every row of the catalogue against GitHub's recorded answers, traps included."""

from __future__ import annotations

import json
from typing import Any

import pytest
from github import FakeGitHub

from mote.catalogue import pick, releases_of
from mote.files import read_json
from mote.manifest import ManifestError, load_apps, parse_app
from mote.versions import Version, version_in

EXPECTED: dict[str, tuple[str | None, bool, list[str]]] = {
    "nightgrid": ("1.29.1", False, [
        "Nightgrid_1.29.1_aarch64.dmg", "Nightgrid_1.29.1_x64-setup.exe", "nightgrid-portable-x64.zip", "Nightgrid_1.29.1_amd64.AppImage",
        "Nightgrid_1.29.1_amd64.deb", "Nightgrid-1.29.1-1.x86_64.rpm"]),
    "nightgrid-node": ("0.45.0", False, [
        *(f"nightgrid-node-v0.45.0-{a}-linux" for a in ("x86_64", "aarch64", "armv7", "armv6", "i686")), "nightgrid-node-v0.45.0-x86_64-windows.exe",
        *(f"nightgrid-hub-v0.45.0-{a}-linux" for a in ("x86_64", "aarch64", "armv7", "armv6", "i686"))]),
    "lightcone": ("0.14.0-test.104", True, ["Lightcone-macos-universal.zip", "Lightcone-windows-x86_64.zip", "Lightcone-linux-x86_64.tar.gz"]),
    "lightcone-server": ("0.1.0-test.7", True, []),
    "lightcone-tv": ("0.1.0-test.1", True, ["lightcone-tizen-0.1.0-test.1.wgt"]),
    "savefile": ("0.56.1", False, [
        "Savefile-v0.56.1-macos-apple-silicon.zip", "Savefile-v0.56.1-macos-intel.zip", "Savefile-v0.56.1-windows-x64-setup.exe",
        "Savefile-v0.56.1-windows-x64.zip", "Savefile-v0.56.1-linux-x64.tar.gz"]),
    "savefile-pocket": ("0.1.0-test.20", True, ["SavefilePocket-linux-x86_64.tar.gz"]),
    "luma-modman": ("0.28.0", False, ["Luma-linux-x86_64.tar.gz", "Luma-windows-x86_64.zip"]),
    "deckwrench": ("0.14.0", False, ["DeckWrench-linux-x86_64.tar.gz", "DeckWrench-windows-x86_64.zip", "DeckWrench-decky.zip"]),
    "scanline": ("0.15.0", False, ["Scanline-linux-x86_64.tar.gz"]),
    "screening": ("1.1.3", False, ["Screening-1.1.3.dmg"]),
    "filkollen": ("0.3.0", True, ["Filkollen-0.3.0.dmg"]),
    "shim": ("0.2.20", False, ["Shim_0.2.20_aarch64.dmg", "shim-0.2.20-linux-x86_64.tar.gz", "Shim_0.2.20_amd64.AppImage"]),
    "dynamic-isle": ("0.1.0", False, ["DynamicIsle-0.1.0.dmg"]),
    "trailnet": ("0.9.0", False, []),
    "photon-orchestrator": (None, False, []),
    "library-hub": ("0.3.3", False, ["Library-Hub.zip"]),
    "handheld-library": ("0.6.2", False, ["Handheld-Library.zip"]),
    "vex-performance": ("0.3.1", False, ["Vex-Performance.zip"]),
    "proton-picker": ("0.2.1", False, ["Proton-Picker.zip"]),
    "itch-library": ("0.2.9", False, ["Itch-Library.zip"]),
    "amazon-library": ("0.1.6", False, ["Amazon-Library.zip"]),
    "gog-library": ("0.1.5", False, ["GOG-Library.zip"]),
    "epic-library": ("0.1.8", False, ["Epic-Library.zip"]),
    "grid-art": ("0.4.2", False, ["Grid-Art.zip"]),
    "nightgrid-sounds": ("0.2.1", False, ["Nightgrid-Sounds.zip"]),
    "nightgrid-movies": ("0.2.3", False, ["Nightgrid-Movies.zip"]),
    "storage-sweep": ("0.1.1", False, ["Storage-Sweep.zip"]),
    "spotify-panel": ("0.2.0", False, ["Spotify-Panel.zip"]),
    "nightgrid-control": ("0.1.1", False, ["Nightgrid-Control.zip"]),
    "ally-tweaks": ("0.2.2", False, ["Ally-Tweaks.zip"]),
    "nightgrid-theme": ("0.6.4", False, ["Nightgrid.zip"]),
    "lowpoly-theme": ("0.2.1", False, ["Lowpoly.zip"]),
    "dossier-theme": ("0.1.1", False, ["Dossier.zip"]),
    "ryoku-theme": ("0.1.0", False, ["Ryoku.zip"]),
}


@pytest.fixture
def synced(bench: Any) -> Any:
    b = bench()
    assert b.sync.read_github() == {}
    b.sync.publish()
    b.apps = {a["id"]: a for a in read_json(b.config.data / "catalogue.json")["apps"]}
    return b


def test_every_row_resolves_to_the_right_version_and_files(synced: Any) -> None:
    assert set(synced.apps) == set(EXPECTED)
    for name, (version, test, files) in EXPECTED.items():
        app = synced.apps[name]
        assert (app["version"], app["test"]) == (version, test), name
        offered = [f["name"] for line in app["lines"] for f in line["files"]]
        assert offered == files, name


def test_two_lines_in_one_repo_keep_their_own_versions(synced: Any) -> None:
    mac, linux = synced.apps["screening"]["lines"]
    assert mac["version"] == "1.1.3"
    assert linux == {"label": "Linux", "version": None, "date": None, "test": False, "files": [], "headline": ""}, "linux-v1.1.2 has no files"
    samsung, android = synced.apps["lightcone-tv"]["lines"]
    assert samsung["version"] == "0.1.0-test.1" and android["version"] is None


def test_published_digests_reach_the_catalogue(synced: Any) -> None:
    for app in synced.apps.values():
        for line in app["lines"]:
            for file in line["files"]:
                assert file["proof"] == "GitHub's digest" and len(file["sha256"]) == 64
                assert not file["mirrored"] and file["url"] is None and file["github"].startswith("https://github.com/")


def test_only_the_repo_with_the_files_is_used_for_savefile(synced: Any) -> None:
    assert all("/Cnema-releases/" in f["github"] for f in synced.apps["savefile"]["lines"][0]["files"])
    assert all("/Cnema/" in f["github"] for f in synced.apps["savefile-pocket"]["lines"][0]["files"])


def test_nothing_is_suggested_when_everything_is_known(synced: Any) -> None:
    assert read_json(synced.config.data / "suggestions.json") == []


def test_new_repos_and_new_lines_are_only_suggested(synced: Any) -> None:
    fake: FakeGitHub = synced.fake
    fake.add_repo("TheRoben-Dev/Nightlight", description='A lamp: "warm"')
    fake.add_release("TheRoben-Dev/Nightlight", "v0.2.0", {"Nightlight-0.2.0.dmg": b"x", "SHA256SUMS": b"x"})
    fake.add_repo("TheRoben-Dev/Fork", fork=True)
    fake.add_repo("TheRoben-Dev/Old", archived=True)
    fake.add_release("TheRoben-Dev/Decky-Library", "cloud-saves-v0.1.0", {"Cloud-Saves.zip": b"x"}, at="2026-12-24T00:00:00Z")
    synced.sync.read_github()
    synced.sync.publish()
    found = {s["key"]: s for s in read_json(synced.config.data / "suggestions.json")}
    assert set(found) == {"repo:theroben-dev/nightlight", "tag:theroben-dev/decky-library:cloud-saves-v{version}"}
    import yaml
    app = parse_app("nightlight", yaml.safe_load(found["repo:theroben-dev/nightlight"]["draft"]))
    assert app.tagline == 'A lamp: "warm"' and [f.name for f in app.lines[0].files] == ["Nightlight-{version}.dmg"]
    assert "nightlight" not in {a["id"] for a in read_json(synced.config.data / "catalogue.json")["apps"]}
    synced.store.dismiss("repo:theroben-dev/nightlight")
    synced.sync.publish()
    assert len(read_json(synced.config.data / "suggestions.json")) == 1


def test_the_updates_feed_is_in_order_and_skips_test_builds_of_stable_apps(synced: Any) -> None:
    feed = read_json(synced.config.data / "updates.json")
    assert [u["date"] for u in feed] == sorted((u["date"] for u in feed), reverse=True)
    assert feed[0]["app"] == "trailnet" and feed[0]["version"] == "0.9.0"
    assert all(u["headline"] for u in feed[:12]), [u for u in feed[:12] if not u["headline"]]
    assert not [u for u in feed if u["app"] == "nightgrid" and u["test"]]


# GitHub itself


def test_unchanged_repos_cost_one_conditional_request_each(synced: Any) -> None:
    synced.fake.log.clear()
    synced.sync.read_github()
    assert {status for _, status in synced.fake.log} == {304}
    # Twice an hour has to stay inside GitHub's 60 requests an hour without a token.
    assert len(synced.fake.log) * 2 < 60, len(synced.fake.log)


def test_long_lists_are_read_to_the_end(synced: Any) -> None:
    assert len(synced.store.releases("theroben-dev/nightgrid")) > 100


def test_the_rate_limit_stops_everything_and_keeps_what_was_known(synced: Any) -> None:
    synced.fake.limit = 3
    synced.now += 100_000  # Late enough to read everything again.
    failed = synced.sync.read_github()
    assert "github" in failed
    before = len(synced.fake.log)
    synced.sync.read_github()
    assert len(synced.fake.log) == before, "asked again while blocked"
    synced.sync.publish()
    assert {a["id"]: a["version"] for a in read_json(synced.config.data / "catalogue.json")["apps"]} == {k: v[0] for k, v in EXPECTED.items()}


def test_github_being_down_keeps_the_catalogue(synced: Any) -> None:
    synced.fake.down = True
    assert synced.sync.read_github()
    synced.sync.publish()
    assert read_json(synced.config.data / "catalogue.json")["apps"][0]["version"]


def test_a_release_deleted_from_github_disappears_unless_it_is_mirrored(synced: Any) -> None:
    fake: FakeGitHub = synced.fake
    fake.releases["filkollen"] = [r for r in fake.releases["filkollen"] if r["tag_name"] != "v0.3.0"]
    synced.now += 100_000
    synced.sync.read_github()
    synced.sync.publish()
    versions = {a["id"]: a["version"] for a in read_json(synced.config.data / "catalogue.json")["apps"]}
    assert versions["filkollen"] != "0.3.0"
    synced.store.save_mirrored("filkollen", "0.3.0", "Filkollen-0.3.0.dmg", 1, "0" * 64, None, 1)
    synced.sync.publish()
    app = next(a for a in read_json(synced.config.data / "catalogue.json")["apps"] if a["id"] == "filkollen")
    file = app["lines"][0]["files"][0]
    assert app["version"] == "0.3.0" and file["url"] and file["github"] is None


def test_a_private_repo_needs_the_token_and_is_never_suggested(bench: Any) -> None:
    fake = FakeGitHub(recorded=False)
    fake.add_repo("TheRoben-Dev/Secret", private=True)
    fake.add_release("TheRoben-Dev/Secret", "v1.0.0", {"Secret-1.0.0.dmg": b"hello"})
    fake.token = "abc"
    b = bench(fake)
    own = b.config.etc / "apps"
    own.mkdir(parents=True)
    (own / "secret.yaml").write_text(json.dumps({
        "name": "Secret", "tagline": "Hidden", "category": "utilities", "repo": "TheRoben-Dev/Secret",
        "lines": [{"tag": "v{version}", "files": [{"name": "Secret-{version}.dmg", "platform": "macos", "label": "Mac"}]}],
    }))
    assert "theroben-dev/secret" in b.sync.read_github()
    (b.config.etc / "private").mkdir()
    (b.config.etc / "private" / "github-token").write_text("abc\n")
    assert "theroben-dev/secret" not in b.sync.read_github()
    b.sync.publish()
    app = next(a for a in read_json(b.config.data / "catalogue.json")["apps"] if a["id"] == "secret")
    assert app["version"] == "1.0.0" and app["private"]
    assert "Secret" not in json.dumps(read_json(b.config.data / "suggestions.json"))


# Versions and picking


def test_versions_sort_by_number() -> None:
    order = ["0.9.0", "0.14.0-test.9", "0.14.0-test.104", "0.14.0", "0.14.1-alpha", "0.14.1"]
    assert [str(v) for v in sorted(map(Version, reversed(order)))] == order


@pytest.mark.parametrize("tag", ["server-v0.1.0", "vex-performance-v0.3.1", "components-latest", "test-4ed53c3", "v1.2", "v1.2.3 ", "xv1.2.3"])
def test_other_tags_never_match(tag: str) -> None:
    assert version_in(tag, "v{version}") is None


def _line(fake: FakeGitHub) -> Any:
    from mote.github import slim
    app = parse_app("x", {"name": "X", "tagline": "x", "category": "games", "repo": "a/x", "lines": [{"tag": "v{version}", "files": [
        {"name": "x.dmg", "platform": "macos", "label": "Mac"}, {"name": "x.exe", "platform": "windows", "label": "Windows"}]}]})
    return app.lines[0], releases_of(app.lines[0], [slim(r) for r in fake.releases["x"]])


def test_a_release_that_is_still_uploading_waits(bench: Any) -> None:
    fake = FakeGitHub(recorded=False)
    fake.add_repo("a/x")
    fake.add_release("a/x", "v1.0.0", {"x.dmg": b"1", "x.exe": b"1"}, at="2026-12-01T00:00:00Z")
    fake.add_release("a/x", "v1.1.0", {"x.dmg": b"1"}, at="2026-12-23T12:00:00Z")
    line, found = _line(fake)
    from datetime import datetime
    released = datetime.fromisoformat("2026-12-23T12:00:00Z").timestamp()
    assert str(pick(line, found, released + 60)[0].version) == "1.0.0"
    assert str(pick(line, found, released + 7200)[0].version) == "1.1.0", "after an hour it is taken as it is"


def test_stable_beats_newer_test_builds() -> None:
    fake = FakeGitHub(recorded=False)
    fake.add_repo("a/x")
    fake.add_release("a/x", "v1.0.0", {"x.dmg": b"1", "x.exe": b"1"})
    fake.add_release("a/x", "v1.1.0", {"x.dmg": b"1", "x.exe": b"1"}, pre=True)
    fake.add_release("a/x", "v2.0.0-test.1", {"x.dmg": b"1", "x.exe": b"1"})
    line, found = _line(fake)
    assert [str(r.version) for r in pick(line, found, 2e9, count=3)] == ["1.0.0"]


# Manifests


def test_all_shipped_manifests_are_valid() -> None:
    from mote.config import REPO
    apps, problems = load_apps(REPO / "catalogue", strict=True)
    assert not problems and len(apps) == len(EXPECTED)


@pytest.mark.parametrize(("change", "message"), [
    ({"category": "fun"}, "category"), ({"repo": "nope"}, "repo"), ({"typo": 1}, "unknown keys"), ({"icon": "../x.png"}, "icon"),
    ({"lines": [{"tag": "v1"}]}, "version"), ({"lines": None}, "lines"), ({"install": {"type": "magic"}}, "install type"),
])
def test_mistakes_in_a_manifest_are_named(change: dict[str, Any], message: str) -> None:
    good = {"name": "X", "tagline": "x", "category": "games", "repo": "a/x", "lines": []}
    with pytest.raises(ManifestError, match=message):
        parse_app("x", {**good, **change})


def test_a_broken_manifest_is_reported_and_the_rest_still_works(bench: Any) -> None:
    b = bench()
    (b.config.etc / "apps").mkdir(parents=True)
    (b.config.etc / "apps/bad.yaml").write_text("name: [")
    apps, problems = load_apps(b.config.catalogue, b.config.etc)
    assert len(apps) == len(EXPECTED) and len(problems) == 1 and problems[0].startswith("bad.yaml")
