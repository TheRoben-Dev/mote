"""Signing in at a login server of your own, with OpenID Connect. Without one, or signed out, someone is a guest.

Mote keeps no passwords. The browser goes to the login server and comes back with a code, and this server trades the code for who it was.
The code is useless without the secret that this browser's cookie holds (PKCE), so Mote needs no password of its own there either.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import re
import secrets
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx
from starlette.requests import Request
from starlette.responses import RedirectResponse, Response

from .config import Config
from .db import Store

log = logging.getLogger("mote.signin")
ADMINS = "admins"  # The group on the login server whose members run Mote.
SESSION = 7 * 24 * 3600  # After this, the login server is asked again. If it still knows the browser, nobody has to type anything.
ATTEMPT = 600
PAGE = re.compile(r"/(?:[A-Za-z0-9_-]+/?)*")


class SignInError(Exception):
    """The login server refused, or gave an answer that doesn't add up."""


@dataclass(frozen=True)
class User:
    name: str
    admin: bool


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _claims(token: str) -> dict[str, Any]:
    try:
        part = token.split(".")[1]
        value = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (IndexError, ValueError):
        raise SignInError("the ID token can't be read") from None
    if not isinstance(value, dict):
        raise SignInError("the ID token can't be read")
    return value


class SignIn:
    def __init__(self, config: Config, store: Store, client: httpx.AsyncClient | None = None):
        self.issuer, self.address, self.store = config.login, config.address, store
        self.on = bool(self.issuer)
        self.secure = self.address.startswith("https://")
        # The __Host- prefix keeps other sites under the same domain from setting these cookies.
        self.cookie = "__Host-mote" if self.secure else "mote"
        self.attempt = f"{self.cookie}-signin"
        self.client = client or httpx.AsyncClient(timeout=10, headers={"User-Agent": config.user_agent})
        self._server: dict[str, Any] | None = None

    async def close(self) -> None:
        await self.client.aclose()

    async def _ask(self, method: str, url: str, **more: Any) -> dict[str, Any]:
        try:
            answer = await self.client.request(method, url, **more)
            value = answer.json()
        except (httpx.HTTPError, httpx.InvalidURL, ValueError) as error:
            raise SignInError(f"{url} gave no usable answer: {type(error).__name__}") from error
        if answer.status_code != 200 or not isinstance(value, dict):
            raise SignInError(f"{url} answered {answer.status_code}")
        return value

    async def server(self) -> dict[str, Any]:
        if self._server is None:
            found = await self._ask("GET", f"{self.issuer}/.well-known/openid-configuration")
            if found.get("issuer") != self.issuer:
                raise SignInError(f"it calls itself {found.get('issuer')}, and not {self.issuer}")
            for name in ("authorization_endpoint", "token_endpoint", "userinfo_endpoint"):
                # The answers are trusted because of the connection they came over, so that has to be as safe as the login server's own.
                if not str(found.get(name, "")).startswith("https://" if self.issuer.startswith("https://") else "http"):
                    raise SignInError(f"it has no usable {name}")
            self._server = found
        return self._server

    @property
    def back(self) -> str:
        return f"{self.address}/login/callback"

    def _set(self, response: Response, name: str, value: str, seconds: int) -> None:
        response.set_cookie(name, value, max_age=seconds, path="/", secure=self.secure, httponly=True, samesite="lax")

    def _forget(self, response: Response, name: str) -> None:
        response.delete_cookie(name, path="/", secure=self.secure, httponly=True, samesite="lax")

    async def begin(self, page: str) -> Response:
        """Sends the browser to the login server, and leaves a note in it to compare the answer with."""
        server = await self.server()
        note = {"state": secrets.token_urlsafe(24), "nonce": secrets.token_urlsafe(24), "proof": secrets.token_urlsafe(48),
                "page": page if PAGE.fullmatch(page) else "/"}
        challenge = base64.urlsafe_b64encode(hashlib.sha256(note["proof"].encode()).digest()).rstrip(b"=").decode()
        query = urlencode({
            "response_type": "code", "client_id": "mote", "redirect_uri": self.back, "scope": "openid profile groups",
            "state": note["state"], "nonce": note["nonce"], "code_challenge": challenge, "code_challenge_method": "S256",
        })
        response = RedirectResponse(f"{server['authorization_endpoint']}?{query}", 302, {"Cache-Control": "no-store"})
        self._set(response, self.attempt, base64.urlsafe_b64encode(json.dumps(note).encode()).decode(), ATTEMPT)
        return response

    async def finish(self, request: Request) -> Response:
        """The browser is back. Finds out who it is, and starts a session."""
        try:
            note = json.loads(base64.urlsafe_b64decode(request.cookies.get(self.attempt, "")))
            state, nonce, proof, page = (str(note[k]) for k in ("state", "nonce", "proof", "page"))
        except (ValueError, KeyError, TypeError):
            raise SignInError("this browser didn't start a sign-in, or it took too long") from None
        q = request.query_params
        if not secrets.compare_digest(q.get("state", "").encode(), state.encode()):
            raise SignInError("the answer belongs to another sign-in")
        if "code" not in q:
            raise SignInError(f"the login server said {q.get('error', 'nothing')[:60]!r}")
        server = await self.server()
        tokens = await self._ask("POST", server["token_endpoint"], data={
            "grant_type": "authorization_code", "code": q["code"], "redirect_uri": self.back, "client_id": "mote", "code_verifier": proof,
        })
        # Straight from the login server over a checked connection, so OpenID Connect Core 3.1.3.7 lets the signature go unchecked.
        claims = _claims(str(tokens.get("id_token", "")))
        audience = claims.get("aud")
        expires = claims.get("exp")
        if claims.get("iss") != self.issuer or "mote" not in (audience if isinstance(audience, list) else [audience]):
            raise SignInError("the ID token is meant for someone else")
        if not isinstance(expires, int | float) or expires < time.time() - 60 or claims.get("nonce") != nonce or not claims.get("sub"):
            raise SignInError("the ID token is old, or belongs to another sign-in")
        person = await self._ask("GET", server["userinfo_endpoint"], headers={"Authorization": f"Bearer {tokens.get('access_token')}"})
        if person.get("sub") != claims["sub"]:
            raise SignInError("the login server named two different people")
        groups = person.get("groups")
        name = str(person.get("name") or person.get("preferred_username") or claims["sub"])[:80]
        token = secrets.token_urlsafe(32)
        self.store.save_session(_digest(token), str(claims["sub"]), name, isinstance(groups, list) and ADMINS in groups, int(time.time()) + SESSION)
        response = RedirectResponse(page if PAGE.fullmatch(page) else "/", 303, {"Cache-Control": "no-store"})
        self._set(response, self.cookie, token, SESSION)
        self._forget(response, self.attempt)
        return response

    def user(self, request: Request) -> User | None:
        token = request.cookies.get(self.cookie)
        row = self.store.find_session(_digest(token), int(time.time())) if self.on and token else None
        return User(row["name"], bool(row["admin"])) if row else None

    def end(self, request: Request, response: Response) -> None:
        if token := request.cookies.get(self.cookie):
            self.store.drop_session(_digest(token))
        self._forget(response, self.cookie)
