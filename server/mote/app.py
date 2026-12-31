"""The web app: the catalogue, downloads, install scripts, services, search and settings. It never talks to GitHub itself."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import shutil
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from shlex import quote
from typing import Any

import httpx
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from starlette.routing import Route
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from . import docs, services
from .config import Config
from .db import Store
from .files import read_json, write_bytes, write_json
from .install import NotInstallable, script, store_address
from .library import Libraries, LibraryError
from .manifest import load_apps, load_libraries
from .signin import SignIn, SignInError

log = logging.getLogger("mote.app")
MAX_BODY = 20_000
IMMUTABLE = "public, max-age=31536000, immutable"
Handler = Callable[[Request], Awaitable[Response]]
TYPES = {
    ".dmg": "application/x-apple-diskimage", ".zip": "application/zip", ".exe": "application/vnd.microsoft.portable-executable",
    ".deb": "application/vnd.debian.binary-package", ".rpm": "application/x-rpm", ".appimage": "application/vnd.appimage",
    ".gz": "application/gzip", ".wgt": "application/widget", ".apk": "application/vnd.android.package-archive", ".sh": "text/x-shellscript",
}
ICONS = {".png": "image/png", ".jpg": "image/jpeg", ".gif": "image/gif", ".ico": "image/x-icon", ".webp": "image/webp", ".svg": "image/svg+xml"}
CSP = (
    b"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; "
    b"frame-ancestors 'none'; form-action 'self'"
)


class Guard:
    """Rejects cross-site writes and oversized bodies, and sets security headers.

    A write needs the X-Mote header. A cross-site page can't send it without a CORS preflight, and this server never answers one.
    Origin and Sec-Fetch-Site are checked too, when the browser sends them.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        if request.method not in {"GET", "HEAD"}:
            origin = request.headers.get("origin")
            same = origin is None or origin.split("://", 1)[-1] == request.headers.get("host")
            site = request.headers.get("sec-fetch-site", "same-origin")
            if request.headers.get("x-mote") != "1" or not same or site != "same-origin":
                await problem("cross_site", 403)(scope, receive, send)
                return
            size = request.headers.get("content-length", "0")
            if not size.isdigit() or int(size) > MAX_BODY or "transfer-encoding" in request.headers:
                await problem("too_large", 413)(scope, receive, send)
                return

        async def secured(message: Message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [
                    *message.get("headers", []), (b"x-content-type-options", b"nosniff"), (b"referrer-policy", b"no-referrer"),
                    (b"x-frame-options", b"DENY"), (b"content-security-policy", CSP),
                ]
            await send(message)

        await self.app(scope, receive, secured)


def problem(code: str, status: int, **extra: Any) -> JSONResponse:
    return JSONResponse({"error": code, **extra}, status, {"Cache-Control": "no-store"})


def fresh(value: Any, status: int = 200) -> JSONResponse:
    return JSONResponse(value, status, {"Cache-Control": "no-store"})


async def body(request: Request) -> dict[str, Any]:
    try:
        value = await request.json()
    except ValueError:
        raise HTTPException(400, "invalid_json") from None
    if not isinstance(value, dict):
        raise HTTPException(400, "invalid_json")
    return value


def read_text(path: Path) -> str:
    try:
        return path.read_text("utf-8")
    except OSError:
        return ""


def age_minutes(stamp: str | None) -> float:
    return (datetime.now(UTC) - datetime.fromisoformat(stamp)).total_seconds() / 60 if stamp else float("inf")


def disk(path: Path) -> dict[str, int] | None:
    """Free and total space of the disk that holds a folder, which may not be the system disk."""
    try:
        found = shutil.disk_usage(path)
    except OSError:
        return None
    return {"free": found.free, "total": found.total}


def create_app(config: Config | None = None, client: httpx.AsyncClient | None = None) -> Starlette:
    config = config or Config.load()
    store = Store(config.db)
    libraries = Libraries(config)
    signin = SignIn(config, store, client)
    data = config.data

    def published(name: str) -> Any:
        return read_json(data / name)

    def updater() -> dict[str, Any]:
        state: dict[str, Any] = read_json(config.status / "updater.json", {})
        return state

    async def state_file(request: Request, name: str, extra: dict[str, Any] | None = None) -> Response:
        """A published file, with an ETag so an unchanged one costs almost nothing."""
        value = await asyncio.to_thread(published, name)
        if value is None:
            return problem("not_ready", 503)
        answer = JSONResponse({**value, **extra} if extra else value)
        etag = f'"{hashlib.sha256(bytes(answer.body)).hexdigest()[:24]}"'
        headers = {"ETag": etag, "Cache-Control": "no-cache"}
        if request.headers.get("if-none-match") == etag:
            return Response(status_code=304, headers=headers)
        answer.headers.update(headers)
        return answer

    async def catalogue(request: Request) -> Response:
        listed = [{"id": lib.id, "name": lib.name} for lib in libraries.shelf]
        return await state_file(request, "catalogue.json", {"appVersion": config.version, "libraries": listed})

    async def app_page(request: Request) -> Response:
        name = request.path_params["app"]
        if not re.fullmatch(r"[a-z0-9-]+", name):
            return problem("not_found", 404)
        found = await state_file(request, f"apps/{name}.json")
        return problem("not_found", 404) if found.status_code == 503 else found

    async def updates(request: Request) -> Response:
        value = await asyncio.to_thread(published, "updates.json")
        return fresh({"updates": value or []})

    # Downloads

    def find(app: str, version: str, name: str) -> Path | None:
        """Only files the mirror has finished and checked. Names come from its own list, never from the address alone."""
        row = store.mirrored_file(app, version, name)
        if row is None:
            return None
        path = config.mirror / row["app"] / row["version"] / row["name"]
        try:
            return path if path.stat().st_size == row["size"] else None
        except OSError:
            return None

    async def download(request: Request) -> Response:
        p = request.path_params
        name = p["name"]
        if name.endswith(".sha256"):
            row = await asyncio.to_thread(store.mirrored_file, p["app"], p["version"], name.removesuffix(".sha256"))
            if row:
                return PlainTextResponse(f"{row['sha256']}  {row['name']}\n", headers={"Cache-Control": "no-cache"})
        path = await asyncio.to_thread(find, p["app"], p["version"], name)
        if path is None:
            return problem("not_mirrored", 404)
        kind = TYPES.get(Path(name).suffix.lower(), "application/octet-stream")
        return FileResponse(path, media_type=kind, filename=name, headers={"Cache-Control": "private, no-cache"})

    async def short(request: Request) -> Response:
        """An address short enough to type on a TV. It leads to the newest file."""
        value = await asyncio.to_thread(published, "catalogue.json") or {"apps": []}
        app = next((a for a in value["apps"] if a["id"] == request.path_params["app"]), None)
        wanted = request.query_params.get("for")
        files = [f for ln in (app["lines"] if app else []) for f in ln["files"] if not f["extra"] and wanted in (None, f["platform"])]
        # The device's own file first, where there is one. Android comes before Linux, because Android browsers name both.
        agent = request.headers.get("user-agent", "").lower()
        words = {"tizen": "tizen", "android": "androidtv", "windows": "windows", "mac os": "macos", "linux": "linux"}
        own = next((p for word, p in words.items() if word in agent), None)
        files.sort(key=lambda f: f["platform"] != own)
        if not files:
            return problem("not_found", 404)
        return RedirectResponse(files[0]["url"] or files[0]["github"], 302, {"Cache-Control": "no-store"})

    async def install(request: Request) -> Response:
        name = request.path_params["app"]

        def write() -> str:
            app = next((a for a in load_apps(config.catalogue, config.etc)[0] if a.id == name), None)
            value = published("catalogue.json") or {"apps": []}
            summary = next((a for a in value["apps"] if a["id"] == name), None)
            if app is None or summary is None:
                raise NotInstallable("there is no app with that name")
            versions = {ln["version"] for ln in summary["lines"]}
            support = {f: r["sha256"] for (a, v, f), r in store.mirrored().items() if a == name and v in versions}
            proto = request.headers.get("x-forwarded-proto", request.url.scheme)
            return script(app, summary, support, store_address(request.headers.get("host", ""), proto))

        try:
            text = await asyncio.to_thread(write)
        except NotInstallable as error:
            # curl -f stops on this. Without it, bash says why instead of running a web page.
            text = "echo " + quote(f"error: {error}") + " >&2; exit 1\n"
            return PlainTextResponse(text, 404, {"Cache-Control": "no-store"})
        return PlainTextResponse(text, headers={"Cache-Control": "no-store"}, media_type="text/x-shellscript")

    # Services

    async def service_list(_: Request) -> Response:
        found, problems, gone = await asyncio.to_thread(services.status, config)
        return fresh({"services": found, "problems": problems, "gone": gone})

    # Search

    async def suggest(request: Request) -> Response:
        text = request.query_params.get("q", "").strip()[:200]
        if not text:
            return fresh({"titles": []})
        try:
            return fresh({"titles": await libraries.suggest(text)})
        except LibraryError as error:
            return fresh({"titles": [], "problem": error.code})

    async def search(request: Request) -> Response:
        """One group of results at a time, so a slow library never holds up the documents."""
        q = request.query_params
        text, group = q.get("q", "").strip()[:200], request.path_params["group"]
        offset = int(q["offset"]) if q.get("offset", "").isdigit() else 0
        if not text or offset > 5000:
            return fresh({"total": 0, "results": []})
        if group == "docs":
            total, results = await asyncio.to_thread(docs.search, config, text, offset, 20)
            return fresh({"total": total, "results": results})
        try:
            return fresh(await libraries.search(group, text, offset, 10))
        except LibraryError as error:
            return problem(error.code, error.status)

    async def document(request: Request) -> Response:
        p = request.path_params
        found = await asyncio.to_thread(docs.page, config, p["app"], p["path"]) if re.fullmatch(r"[a-z0-9-]+", p["app"]) else None
        return problem("not_found", 404) if found is None else fresh(found)

    async def article(request: Request) -> Response:
        p = request.path_params
        try:
            short = request.query_params.get("preview") == "1"
            return JSONResponse(await libraries.article(p["library"], p["path"], short), headers={"Cache-Control": "private, max-age=3600"})
        except LibraryError as error:
            return problem(error.code, error.status, **({"to": error.to} if error.to else {}))

    async def library_file(request: Request) -> Response:
        """Formulas, the only pictures a text edition has."""
        p = request.path_params
        try:
            kind, content = await libraries.picture(p["library"], p["path"])
        except LibraryError as error:
            return problem(error.code, error.status)
        headers = {"Cache-Control": "private, max-age=604800", "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox"}
        return Response(content, media_type=kind, headers=headers)

    # Settings

    def used_by_mirror() -> dict[str, Any]:
        rows = store.mirrored().values()
        return {
            "folder": read_json(config.status / "folders.json", {}).get("mirror"), "used": sum(r["size"] for r in rows), "files": len(rows),
            "limit": config.mirror_limit, "versions": config.mirror_versions, "keepFree": config.keep_free, "disk": disk(config.mirror),
        }

    async def settings(request: Request) -> Response:
        user = await asyncio.to_thread(signin.user, request)

        def read() -> dict[str, Any]:
            auto = read_text(config.control / "auto-update") != "off"
            pending = [n for n in ("check", "update") if (config.control / f"request-{n}").exists()]
            value = published("catalogue.json") or {}
            return {
                "sync": {**(published("sync.json") or {}), "pending": (config.control / "sync").exists(), "minutes": config.sync_minutes,
                         "worker": age_minutes((published("worker.json") or {}).get("at")) < 5},
                "mirror": used_by_mirror(), "docker": read_json(config.status / "docker.json"),
                "store": {"installed": config.version, "auto": auto, "pending": pending, **updater()},
                "suggestions": published("suggestions.json") or [], "manifestProblems": value.get("manifestProblems", []),
                "token": bool((published("sync.json") or {}).get("token")),
            }
        value = await asyncio.to_thread(read)
        return fresh({**value, "libraries": await libraries.status(), "library": libraries.folder(), "user": user.name if user else None})

    async def sync_now(_: Request) -> Response:
        await asyncio.to_thread(write_bytes, config.control / "sync", b"")
        return fresh({}, 202)

    async def get_library(request: Request) -> Response:
        """The first download of a library, or another try. The librarian checks the space again before it starts."""
        name = request.path_params["library"]
        if name not in {lib.id for lib in load_libraries(config.catalogue, config.etc)} or not config.kiwix:
            return problem("no_library", 404)
        await asyncio.to_thread(write_bytes, config.control / f"library-{name}", b"")
        return fresh({}, 202)

    async def dismiss(request: Request) -> Response:
        key = (await body(request)).get("key")
        if not isinstance(key, str) or len(key) > 300:
            return problem("invalid_request", 400)

        def drop() -> None:
            store.dismiss(key)
            found = published("suggestions.json") or []

            write_json(data / "suggestions.json", [s for s in found if s["key"] != key])
        await asyncio.to_thread(drop)
        return fresh({})

    async def request_update(request: Request) -> Response:
        # The path picks one of two fixed names. Nothing from the browser reaches the host.
        action = {"check": "request-check", "update": "request-update"}.get(request.path_params["action"])
        if action is None:
            return problem("not_found", 404)
        await asyncio.to_thread(write_bytes, config.control / action, b"")
        return fresh({}, 202)

    async def set_auto(request: Request) -> Response:
        enabled = (await body(request)).get("enabled")
        if not isinstance(enabled, bool):
            return problem("invalid_request", 400)
        await asyncio.to_thread(write_bytes, config.control / "auto-update", b"on" if enabled else b"off")
        return fresh({"auto": enabled})

    # Signing in

    async def sign_in(request: Request) -> Response:
        if not signin.on:
            return RedirectResponse("/settings", 303)
        try:
            return await signin.begin(request.query_params.get("next", "/"))
        except SignInError as error:
            log.warning("sign-in: %s", error)
            return RedirectResponse("/settings?signin=unreachable", 303, {"Cache-Control": "no-store"})

    async def signed_in(request: Request) -> Response:
        if not signin.on:
            return problem("not_found", 404)
        try:
            return await signin.finish(request)
        except SignInError as error:
            log.warning("sign-in: %s", error)
            return RedirectResponse("/settings?signin=failed", 303, {"Cache-Control": "no-store"})

    async def sign_out(request: Request) -> Response:
        response = fresh({})
        await asyncio.to_thread(signin.end, request, response)
        return response

    def admin(handler: Handler) -> Handler:
        """Only for the person who runs Mote. Without a login server there are no accounts, and the tailnet alone decides."""
        async def checked(request: Request) -> Response:
            if signin.on:
                user = await asyncio.to_thread(signin.user, request)
                if user is None:
                    return problem("sign_in", 401)
                if not user.admin:
                    return problem("admins_only", 403, user=user.name)
            return await handler(request)
        return checked

    # Health, for Nightgrid and the updater

    async def health(_: Request) -> Response:
        def read() -> tuple[dict[str, Any], int]:
            problems, code = [], 200
            try:
                store.check()
            except Exception as error:
                problems.append(f"database: {type(error).__name__}")
                return {"status": "error", "version": config.version, "problems": problems}, 503
            sync = published("sync.json") or {}
            if sync.get("syncedAt") and age_minutes(sync["syncedAt"]) > max(360, 4 * config.sync_minutes):
                problems.append(f"sync: nothing new since {sync['syncedAt']}")
            problems += [f"sync: {p}" for p in sync.get("problems", [])] + [f"mirror: {p}" for p in sync.get("mirrorProblems", [])]
            mirror = used_by_mirror()
            if mirror["disk"] is None:
                problems.append("mirror: its folder is missing")
            if failure := updater().get("lastError"):
                problems.append(f"updates: {failure}")
            return {
                "status": "degraded" if problems else "ok", "version": config.version, "lastSync": sync.get("syncedAt"),
                "failed": sync.get("failed", []), "mirror": {k: mirror[k] for k in ("used", "limit", "files", "disk")},
                "lastUpdateCheck": updater().get("lastCheck"), "problems": problems,
            }, code
        value, code = await asyncio.to_thread(read)
        if code == 200:
            # A library that is off or slow is worth knowing, but Mote is healthy without it.
            value["library"] = [{k: s[k] for k in ("id", "state", "edition", "size")} for s in await libraries.status()]
        return fresh(value, code)

    # Files

    async def picture(request: Request) -> Response:
        name = request.path_params["name"]
        path = data / "pictures" / name
        if not re.fullmatch(r"[0-9a-f]{20}\.webp", name) or not path.is_file():
            return problem("not_found", 404)
        return FileResponse(path, media_type="image/webp", headers={"Cache-Control": IMMUTABLE})

    async def site_icon(request: Request) -> Response:
        """A website's own icon. The host fetched it, so it is treated as a file from a stranger."""
        name = request.path_params["name"]
        path = config.status / "icons" / name
        if not re.fullmatch(r"[0-9a-f]{32}\.(png|jpg|gif|ico|webp|svg)", name) or not path.is_file():
            return problem("not_found", 404)
        headers = {"Cache-Control": IMMUTABLE, "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox"}
        return FileResponse(path, media_type=ICONS[path.suffix], headers=headers)

    async def static(request: Request) -> Response:
        root = config.static.resolve()
        path = (root / request.path_params["path"]).resolve()
        if root in path.parents and path.is_file():
            kind = "application/manifest+json" if path.suffix == ".webmanifest" else None
            return FileResponse(path, media_type=kind, headers={"Cache-Control": IMMUTABLE if path.parent == root / "assets" else "no-cache"})
        if request.url.path.startswith(("/api/", "/assets/", "/files/")) or not (root / "index.html").is_file():
            return problem("not_found", 404)
        return FileResponse(root / "index.html", headers={"Cache-Control": "no-cache"})

    async def on_http_error(_: Request, error: Exception) -> Response:
        assert isinstance(error, HTTPException)
        return problem(error.detail if re.fullmatch(r"[a-z_]+", error.detail) else "http_error", error.status_code)

    @asynccontextmanager
    async def lifespan(_: Starlette) -> AsyncIterator[None]:
        yield
        await libraries.close()
        await signin.close()

    # What isn't marked as the admin's is open to guests.
    routes: list[tuple[str, Handler, str]] = [
        ("/health", health, "GET"),
        ("/api/catalogue", catalogue, "GET"),
        ("/api/apps/{app}", app_page, "GET"),
        ("/api/updates", updates, "GET"),
        ("/api/services", service_list, "GET"),
        ("/api/suggest", suggest, "GET"),
        ("/api/search/{group}", search, "GET"),
        ("/api/docs/{app}/{path:path}", document, "GET"),
        ("/api/library/{library}/article/{path:path}", article, "GET"),
        ("/api/library/{library}/download", admin(get_library), "POST"),
        ("/api/library/{library}/file/{path:path}", library_file, "GET"),
        ("/api/settings", admin(settings), "GET"),
        ("/api/sync", admin(sync_now), "POST"),
        ("/api/suggestions/dismiss", admin(dismiss), "POST"),
        ("/api/store/auto", admin(set_auto), "POST"),
        ("/api/store/{action}", admin(request_update), "POST"),
        ("/login", sign_in, "GET"),
        ("/login/callback", signed_in, "GET"),
        ("/api/logout", sign_out, "POST"),
        ("/files/{app}/{version}/{name}", download, "GET"),
        ("/install/{app}", install, "GET"),
        ("/d/{app}", short, "GET"),
        ("/pictures/{name}", picture, "GET"),
        ("/site-icons/{name}", site_icon, "GET"),
        ("/{path:path}", static, "GET"),
    ]
    return Starlette(
        routes=[Route(path, handler, methods=[method]) for path, handler, method in routes], middleware=[Middleware(Guard)],
        exception_handlers={HTTPException: on_http_error}, lifespan=lifespan,
    )
