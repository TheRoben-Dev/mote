"""How `motectl probe` finds the icons of websites, with a real web server on this computer."""

from __future__ import annotations

import configparser
import http.server
import importlib.util
import json
import threading
from collections.abc import Iterator
from importlib.machinery import SourceFileLoader
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]

PNG, SVG, ICO = b"\x89PNG\r\n\x1a\nx", b"<?xml version='1.0'?><!-- x --><svg xmlns='x'/>", b"\0\0\1\0x"


@pytest.fixture
def ctl() -> Any:
    spec = importlib.util.spec_from_loader("motectl", SourceFileLoader("motectl", str(ROOT / "deploy/motectl")))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def site() -> Iterator[tuple[str, dict[str, tuple[int, bytes]], list[str]]]:
    pages: dict[str, tuple[int, bytes]] = {}
    asked: list[str] = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            asked.append(self.path)
            code, body = pages.get(self.path, (404, b"nothing here"))
            self.send_response(code)
            if code == 302:
                self.send_header("Location", body.decode())
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_: Any) -> None:
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", pages, asked
    server.shutdown()


def section(**values: str) -> configparser.SectionProxy:
    parser = configparser.ConfigParser(interpolation=None)
    parser["x"] = values
    return parser["x"]


def test_finds_the_icon_a_browser_would(ctl: Any, site: Any, tmp_path: Path) -> None:
    address, pages, _ = site
    pages["/"] = (302, b"/web/")
    pages["/web/"] = (401, b"<link rel='shortcut icon' href='small.png' sizes='16x16'><link rel=apple-touch-icon href=big.png><link rel=icon href='/x.svg'>")
    pages["/web/big.png"], pages["/x.svg"], pages["/favicon.ico"] = (200, PNG), (200, b"<!doctype html><p>start page"), (200, ICO)
    assert ctl.find_icon(section(open=address)) == ("png", PNG), "a login page, a redirect, and a start page in place of the best icon"
    pages["/x.svg"] = (200, SVG)
    assert ctl.find_icon(section(open=address)) == ("svg", SVG)
    pages["/web/"] = (200, b"no links")
    assert ctl.find_icon(section(open=address)) == ("ico", ICO)
    assert ctl.find_icon(section(open="http://127.0.0.1:1/", check=f"{address}/health")) == ("ico", ICO), "the check's address answers"
    pages["/web/"] = (200, b"<link rel=icon href='data:image/svg+xml,%3Csvg xmlns=%22x%22/%3E'>")
    assert ctl.find_icon(section(open=address)) == ("svg", b'<svg xmlns="x"/>')
    (tmp_path / "own.png").write_bytes(PNG)
    assert ctl.find_icon(section(open=address, icon=str(tmp_path / "own.png"))) == ("png", PNG)
    (tmp_path / "secret").write_text("sekret")
    assert ctl.find_icon(section(open=address, icon=str(tmp_path / "secret"))) is None, "only a picture is ever published"


def test_never_leaves_the_website(ctl: Any, site: Any) -> None:
    address, pages, asked = site
    other = address.replace("127.0.0.1", "localhost")
    pages["/"] = (200, f"<link rel=icon href='{other}/theirs.png'><link rel=icon href='file:///etc/passwd'>".encode())
    pages["/theirs.png"], pages["/favicon.ico"] = (200, PNG), (302, f"{other}/theirs.png".encode())
    assert ctl.find_icon(section(open=address)) is None
    assert "/theirs.png" not in asked


def test_keeps_icons_and_does_not_ask_every_minute(ctl: Any, site: Any, tmp_path: Path) -> None:
    address, pages, asked = site
    ctl.STATUS = tmp_path
    pages["/favicon.ico"] = (200, ICO)
    ctl.collect_icons({"a": section(open=address), "b": section(open="http://127.0.0.1:1/")})
    saved = json.loads((tmp_path / "icons.json").read_text())
    assert (tmp_path / "icons" / saved["a"]["file"]).read_bytes() == ICO and saved["b"]["file"] is None
    count = len(asked)
    ctl.collect_icons({"a": section(open=address), "b": section(open="http://127.0.0.1:1/")})
    assert len(asked) == count
    pages["/new.png"] = (200, PNG)
    ctl.collect_icons({"a": section(open=address, icon=f"{address}/new.png")})
    assert [f.suffix for f in (tmp_path / "icons").iterdir()] == [".png"], "a changed services.ini counts at once, and old files go"
