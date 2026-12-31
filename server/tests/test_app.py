"""The web server, with the recorded catalogue behind it."""

from __future__ import annotations

import hashlib
import subprocess
from typing import Any

import pytest
from starlette.testclient import TestClient

from mote import docs
from mote.app import create_app
from mote.files import write_bytes, write_json

WRITE = {"X-Mote": "1"}


def web(b: Any, **kwargs: Any) -> TestClient:
    return TestClient(create_app(b.config), base_url="http://mote.test", **kwargs)


@pytest.fixture
def shop(bench: Any) -> Any:
    b = bench()
    b.sync.read_github()
    b.sync.publish()
    return b


def mirrored(b: Any, app: str, version: str, name: str, content: bytes) -> str:
    path = b.config.mirror / app / version / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    b.store.save_mirrored(app, version, name, len(content), digest, "SHA256SUMS", int(b.now))
    return digest


def test_catalogue_and_app_page(shop: Any) -> None:
    c = web(shop)
    apps = {a["id"]: a for a in c.get("/api/catalogue").json()["apps"]}
    assert "lightcone" in apps and len(apps) == 35
    assert c.get("/api/apps/lightcone").json()["id"] == "lightcone"
    assert c.get("/api/apps/nope").status_code == 404
    assert c.get("/api/apps/..%2f..%2fsync").status_code == 404
    assert c.get("/api/updates").json()


def test_nothing_is_offered_before_it_is_mirrored(shop: Any) -> None:
    c = web(shop)
    page = c.get("/api/apps/scanline").json()
    release = next(h for h in page["history"] if h["files"])
    file = release["files"][0]
    assert file["url"] is None and file["github"].startswith("https://github.com/")
    assert c.get(f"/files/scanline/{release['version']}/{file['name']}").status_code == 404


def test_downloads_resume_and_carry_their_checksum(shop: Any) -> None:
    content = bytes(range(256)) * 40
    digest = mirrored(shop, "luma", "9.9.9", "luma-9.9.9.tar.gz", content)
    c = web(shop)
    url = "/files/luma/9.9.9/luma-9.9.9.tar.gz"
    whole = c.get(url)
    assert whole.content == content and whole.headers["content-type"] == "application/gzip"
    assert "attachment" in whole.headers["content-disposition"] and "luma-9.9.9.tar.gz" in whole.headers["content-disposition"]
    part = c.get(url, headers={"Range": "bytes=10000-"})
    assert part.status_code == 206 and part.content == content[10000:]
    assert c.get(url + ".sha256").text.split() == [digest, "luma-9.9.9.tar.gz"]
    for bad in ("/files/luma/9.9.9/..%2f..%2f..%2fdb%2fmote.sqlite3", "/files/luma/.partial/x", "/files/luma/9.9.9/other"):
        assert c.get(bad).status_code == 404
    (shop.config.mirror / "luma" / "9.9.9" / "luma-9.9.9.tar.gz").write_bytes(b"cut short")
    assert c.get(url).status_code == 404


def test_writes_need_the_header_and_the_same_site(shop: Any) -> None:
    c = web(shop)
    assert c.post("/api/sync").status_code == 403
    assert c.post("/api/sync", headers={**WRITE, "Origin": "https://evil.test"}).status_code == 403
    assert c.post("/api/sync", headers={**WRITE, "Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert not (shop.config.control / "sync").exists()
    assert c.post("/api/sync", headers={**WRITE, "Origin": "http://mote.test"}).status_code == 202
    assert (shop.config.control / "sync").exists()
    assert c.post("/api/store/auto", headers=WRITE, content=b"x" * 30_000).status_code == 413
    assert c.post("/api/store/auto", headers=WRITE, json={"enabled": "yes"}).status_code == 400
    assert c.post("/api/store/auto", headers=WRITE, json={"enabled": False}).status_code == 200
    assert c.get("/api/settings").json()["store"]["auto"] is False
    assert c.post("/api/store/reboot", headers=WRITE).status_code == 404


def test_security_headers_are_on_everything(shop: Any) -> None:
    c = web(shop)
    for path in ("/api/catalogue", "/nope", "/health", "/api/apps/nope"):
        found = c.get(path).headers
        assert "script-src" not in found["content-security-policy"] and "default-src 'self'" in found["content-security-policy"]
        assert found["x-frame-options"] == "DENY" and found["x-content-type-options"] == "nosniff"


def test_health(shop: Any) -> None:
    c = web(shop)
    value = c.get("/health")
    assert value.status_code == 200
    assert {"version", "lastSync", "failed", "library", "mirror"} <= set(value.json())
    shop.config.mirror.rename(shop.config.mirror.with_name("gone"))
    value = c.get("/health")
    assert value.status_code == 200 and value.json()["status"] == "degraded" and "mirror: its folder is missing" in value.json()["problems"]
    shop.config.db.write_bytes(b"not a database")
    assert c.get("/health").status_code == 503


def test_docs_search_is_clean_and_safe(shop: Any) -> None:
    write_json(shop.config.data / "docs" / "lightcone" / "README.md.json", {
        "app": "lightcone", "path": "README.md", "text": "# Lightcone\n\nPlays <script>alert(1)</script> films with subtitles and *chapters*.",
    })
    docs.build(shop.config)
    c = web(shop)
    for awkward in ('"', "a AND", "NEAR(", "*", "subtitles OR", "'; drop table"):
        assert c.get("/api/search/docs", params={"q": awkward}).status_code == 200
    assert c.get("/api/search/docs", params={"q": ""}).status_code in (200, 400)


def test_install_scripts_name_this_store(shop: Any) -> None:
    c = web(shop)
    missing = c.get("/install/lightcone")
    assert subprocess.run(["bash", "-n"], input=missing.content).returncode == 0
    assert c.get("/install/trailnet-nope").status_code == 404
    bad = c.get("/install/lightcone", headers={"Host": "x$(touch /tmp/pwned)"})
    assert b"touch" not in bad.content


def test_settings_say_where_the_library_is(shop: Any) -> None:
    write_json(shop.config.status / "folders.json", {"mirror": "/home/me/mote/mirror", "library": "/mnt/big/wiki"})
    value = web(shop).get("/api/settings").json()
    assert value["library"]["folder"] == "/mnt/big/wiki" and value["mirror"]["folder"] == "/home/me/mote/mirror"
    assert value["library"]["available"] is False
    assert value["libraries"][0]["state"] == "off"


def test_services(shop: Any) -> None:
    write_bytes(shop.config.etc / "services.ini", b"[plex]\nname=Plex\nopen=https://plex.test\ncheck=http://127.0.0.1:1/\ngroup=other\n")
    found = web(shop).get("/api/services").json()
    text = str(found)
    assert "https://plex.test" in text and "unknown" in text and "127.0.0.1" not in text


def test_found_and_removed_websites(shop: Any) -> None:
    write_bytes(shop.config.etc / "services.ini", b"[a]\nname=Clips\nopen=https://a.test\ncheck=http://127.0.0.1:1/\n[b]\nopen=https://b.test\nhide=yes\n")
    write_json(shop.config.status / "detected.json", {"c.test": {"name": "C", "open": "https://c.test", "check": "http://127.0.0.1:2/", "container": "sekret"}})
    write_json(shop.config.status / "services.json", {"a": {"state": "down", "at": "2026-01-01T00:00:00Z", "gone": True}})
    answer = web(shop).get("/api/services")
    assert [s["name"] for s in answer.json()["services"]] == ["C"] and answer.json()["gone"] == ["Clips"]
    assert "127.0.0.1" not in answer.text and "sekret" not in answer.text


def test_a_website_icon_can_do_no_harm(shop: Any) -> None:
    write_bytes(shop.config.etc / "services.ini", b"[plex]\nopen=https://plex.test\n")
    name = "0" * 32 + ".svg"
    write_bytes(shop.config.status / "icons" / name, b"<svg xmlns='http://www.w3.org/2000/svg'><script>1</script></svg>")
    write_json(shop.config.status / "icons.json", {"plex": {"file": name}})
    with web(shop) as client:
        icon = client.get("/api/services").json()["services"][0]["icon"]
        found = client.get(icon)
        assert found.headers["content-type"] == "image/svg+xml" and "sandbox" in found.headers["content-security-policy"]
        assert client.get("/site-icons/icons.json").status_code == 404


def test_the_short_address_fits_the_device(shop: Any) -> None:
    def name(agent: str, query: str = "") -> str:
        with web(shop) as client:
            return client.get(f"/d/nightgrid{query}", headers={"user-agent": agent}, follow_redirects=False).headers["location"].rsplit("/", 1)[1]

    assert name("Mozilla/5.0 (Windows NT 10.0; Win64; x64)").endswith(".exe")
    assert name("Mozilla/5.0 (X11; Linux x86_64)").endswith((".AppImage", ".deb", ".rpm"))
    assert name("Mozilla/5.0 (X11; Linux x86_64)", "?for=macos").endswith(".dmg")
