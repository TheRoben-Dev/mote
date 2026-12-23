"""Guests, the admin, and answers from a login server that don't add up."""

from __future__ import annotations

import sqlite3
import time
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from login import FakeLogin
from starlette.testclient import TestClient

from mote.app import create_app
from mote.config import Config

WRITE = {"X-Mote": "1"}
LOGIN = "https://login.test"
ADMIN_ONLY = [
    ("GET", "/api/settings"), ("POST", "/api/sync"), ("POST", "/api/suggestions/dismiss"), ("POST", "/api/store/auto"),
    ("POST", "/api/store/check"), ("POST", "/api/store/update"), ("POST", "/api/library/wikipedia-en/download"),
]


@pytest.fixture
def shop(bench: Any) -> Any:
    b = bench(MOTE_LOGIN=LOGIN, MOTE_ADDRESS="https://mote.test")
    b.sync.read_github()
    b.sync.publish()
    return b


def web(b: Any, fake: FakeLogin) -> TestClient:
    return TestClient(create_app(b.config, fake.client()), base_url="https://mote.test", follow_redirects=False)


def sign_in(c: TestClient, fake: FakeLogin, page: str = "/settings") -> Any:
    """What a browser does: to the login server, and back."""
    asked = c.get("/login", params={"next": page})
    assert asked.status_code == 302 and asked.headers["location"].startswith(f"{LOGIN}/authorization?")
    _, back = fake.answer(asked.headers["location"], {}, "")
    return c.get(str(back))


def test_a_guest_has_everyday_use_and_nothing_else(shop: Any) -> None:
    c = web(shop, FakeLogin(LOGIN))
    for path in ("/api/catalogue", "/api/apps/lightcone", "/api/updates", "/api/services", "/api/suggest?q=a", "/api/search/docs?q=a", "/health"):
        assert c.get(path).status_code == 200, path
    for method, path in ADMIN_ONLY:
        found = c.request(method, path, headers=WRITE)
        assert (found.status_code, found.json()["error"]) == (401, "sign_in"), path
    assert not list(shop.config.control.glob("*"))


def test_the_admin_signs_in_and_out(shop: Any) -> None:
    fake = FakeLogin(LOGIN)
    c = web(shop, fake)
    done = sign_in(c, fake)
    assert done.status_code == 303 and done.headers["location"] == "/settings"
    cookie = next(v for v in done.headers.get_list("set-cookie") if v.startswith("__Host-mote="))
    assert all(part in cookie for part in ("HttpOnly", "Secure", "SameSite=lax", "Path=/")) and "Domain" not in cookie
    assert c.get("/api/settings").json()["user"] == "Roben"
    assert c.post("/api/sync", headers=WRITE).status_code == 202
    assert c.post("/api/sync").status_code == 403  # Signed in or not, another site can't write.
    token = c.cookies["__Host-mote"]
    assert token.encode() not in b"".join(p.read_bytes() for p in shop.config.db.parent.iterdir())
    assert c.post("/api/logout", headers=WRITE).status_code == 200
    c.cookies.set("__Host-mote", token)
    assert c.get("/api/settings").status_code == 401


def test_someone_who_is_not_an_admin(shop: Any) -> None:
    fake = FakeLogin(LOGIN)
    c = web(shop, fake)
    for groups in ([], None, "admins", ["family"]):
        fake.groups = groups  # type: ignore[assignment]
        sign_in(c, fake)
        for method, path in ADMIN_ONLY:
            assert c.request(method, path, headers=WRITE).json()["error"] == "admins_only", path


def test_a_session_runs_out(shop: Any) -> None:
    fake = FakeLogin(LOGIN)
    c = web(shop, fake)
    sign_in(c, fake)
    with sqlite3.connect(shop.config.db) as con:
        con.execute("UPDATE sessions SET expires = ?", (int(time.time()) - 1,))
    assert c.get("/api/settings").status_code == 401


@pytest.mark.parametrize("claims", [
    {"aud": "other"}, {"aud": None}, {"iss": "https://evil.test"}, {"exp": 1}, {"exp": None}, {"nonce": "old"}, {"sub": "someone-else"}, {"sub": None},
])
def test_an_id_token_that_does_not_add_up(shop: Any, claims: dict[str, Any]) -> None:
    fake = FakeLogin(LOGIN)
    fake.claims = claims
    c = web(shop, fake)
    assert sign_in(c, fake).headers["location"] == "/settings?signin=failed"
    assert c.get("/api/settings").status_code == 401


def test_an_answer_only_works_once_and_in_its_own_browser(shop: Any) -> None:
    fake = FakeLogin(LOGIN)
    mine, other = web(shop, fake), web(shop, fake)
    asked = mine.get("/login").headers["location"]
    assert parse_qs(urlsplit(asked).query)["code_challenge_method"] == ["S256"]
    _, back = fake.answer(asked, {}, "")
    other.get("/login")
    for c in (other, web(shop, fake)):
        assert c.get(str(back)).headers["location"] == "/settings?signin=failed"
    assert mine.get("/login/callback?error=access_denied&state=x").headers["location"] == "/settings?signin=failed"
    assert mine.get(str(back)).headers["location"] == "/"
    assert mine.get(str(back)).headers["location"] == "/settings?signin=failed"


@pytest.mark.parametrize("page", ["//evil.test", "https://evil.test", "/\\evil.test", "/a//evil.test", "/x\r\nSet-Cookie: a=b", ""])
def test_signing_in_only_leads_back_to_mote(shop: Any, page: str) -> None:
    fake = FakeLogin(LOGIN)
    assert sign_in(web(shop, fake), fake, page).headers["location"] == "/"


def test_when_the_login_server_is_down(shop: Any) -> None:
    fake = FakeLogin(LOGIN)
    fake.down = True
    c = web(shop, fake)
    assert c.get("/login").headers["location"] == "/settings?signin=unreachable"
    assert c.get("/api/catalogue").status_code == 200 and c.get("/api/settings").status_code == 401
    fake.down, fake.issuer = False, "https://evil.test"
    assert c.get("/login").headers["location"] == "/settings?signin=unreachable"
    fake.issuer = LOGIN
    assert c.get("/login").status_code == 302


def test_without_a_login_server_nothing_changes(bench: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    b = bench()
    c = TestClient(create_app(b.config), base_url="http://mote.test", follow_redirects=False)
    assert c.get("/api/settings").json()["user"] is None
    assert c.get("/login").headers["location"] == "/settings" and c.get("/login/callback").status_code == 404
    monkeypatch.setenv("MOTE_LOGIN", LOGIN)
    with pytest.raises(ValueError, match="MOTE_ADDRESS"):
        Config.load()
