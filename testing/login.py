"""A stand-in for the login server, that lets everyone in as the same person. For tests, and for looking at Settings signed in."""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx


class FakeLogin:
    def __init__(self, issuer: str):
        self.issuer, self.groups, self.down = issuer, ["admins"], False
        self.claims: dict[str, Any] = {}  # Changes to the next ID token.
        self.codes: dict[str, dict[str, str]] = {}
        self.tokens: set[str] = set()

    def answer(self, url: str, form: dict[str, str], bearer: str) -> tuple[int, dict[str, Any] | str]:
        """A status with JSON, or with the address to go to."""
        found = urlsplit(url)
        q = {k: v[0] for k, v in parse_qs(found.query).items()}
        if self.down:
            return 502, {"error": "down"}
        if found.path == "/.well-known/openid-configuration":
            return 200, {"issuer": self.issuer, **{f"{k}_endpoint": f"{self.issuer}/{k}" for k in ("authorization", "token", "userinfo")}}
        if found.path == "/authorization":
            code = secrets.token_hex(8)
            self.codes[code] = q
            return 302, f"{q['redirect_uri']}?{urlencode({'code': code, 'state': q['state']})}"
        if found.path == "/token":
            asked = self.codes.pop(form.get("code", ""), None)
            proof = base64.urlsafe_b64encode(hashlib.sha256(form.get("code_verifier", "").encode()).digest()).rstrip(b"=").decode()
            if not asked or asked["code_challenge"] != proof or asked["redirect_uri"] != form.get("redirect_uri"):
                return 400, {"error": "invalid_grant"}
            token = secrets.token_hex(8)
            self.tokens.add(token)
            claims = {"iss": self.issuer, "aud": ["mote"], "sub": "1234", "exp": int(time.time()) + 600, "nonce": asked["nonce"], **self.claims}
            body = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
            return 200, {"access_token": token, "id_token": f"e30.{body}.x", "token_type": "bearer"}
        if found.path == "/userinfo" and bearer.removeprefix("Bearer ") in self.tokens:
            return 200, {"sub": "1234", "name": "Roben", "groups": self.groups}
        return 404, {"error": "not_found"}

    def client(self) -> httpx.AsyncClient:
        def handle(request: httpx.Request) -> httpx.Response:
            form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
            status, value = self.answer(str(request.url), form, request.headers.get("authorization", ""))
            return httpx.Response(status, json=value) if isinstance(value, dict) else httpx.Response(status, headers={"Location": value})
        return httpx.AsyncClient(transport=httpx.MockTransport(handle))

    def serve(self, port: int) -> None:
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                size = int(self.headers.get("Content-Length") or 0)
                form = {k: v[0] for k, v in parse_qs(self.rfile.read(size).decode()).items()}
                status, value = fake.answer(self.path, form, self.headers.get("Authorization", ""))
                body = json.dumps(value).encode() if isinstance(value, dict) else b""
                self.send_response(status)
                if isinstance(value, str):
                    self.send_header("Location", value)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_POST = do_GET

            def log_message(self, *_: object) -> None:
                pass

        threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever, daemon=True).start()
