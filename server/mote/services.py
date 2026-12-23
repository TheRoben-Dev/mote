"""Services from the server's own services.ini, with what the host's probe last found out about them.

A container can't reach what listens on the host's 127.0.0.1. So the checks run on the host (`motectl probe`), and only their
results come in here, as a file this side can read and not write.
"""

from __future__ import annotations

import configparser
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .config import Config
from .files import read_json

FRESH = 300


def load(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """The services someone may see: never the health-check address."""
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(path.read_text("utf-8"))
    except FileNotFoundError:
        return [], []
    except (configparser.Error, OSError, UnicodeDecodeError) as error:
        return [], [f"services.ini: {str(error).splitlines()[0]}"]
    found, problems = [], []
    for name in parser.sections():
        section = parser[name]
        address = section.get("open", "")
        if urlsplit(address).scheme not in {"http", "https"}:
            problems.append(f"services.ini: {name} needs an address to open")
            continue
        found.append({
            "id": name, "name": section.get("name", name), "open": address, "group": "mine" if section.get("group") == "mine" else "other",
            "text": section.get("text", ""), "checked": bool(section.get("check")), "app": section.get("app"),
        })
    return found, problems


def status(config: Config, now: float | None = None) -> tuple[list[dict[str, Any]], list[str]]:
    now = time.time() if now is None else now
    services, problems = load(config.etc / "services.ini")
    results, icons = read_json(config.status / "services.json", {}), read_json(config.status / "icons.json", {})
    for service in services:
        icon = (icons.get(service["id"]) or {}).get("file")
        result = results.get(service["id"]) or {}
        at = result.get("at")
        fresh = isinstance(at, str) and now - datetime.fromisoformat(at).timestamp() < FRESH
        why = result.get("why") if fresh else "The last check is too old" if at else "Never checked"
        if not service["checked"]:
            fresh, why = False, "No check is set up"
        service |= {
            "state": result.get("state", "unknown") if fresh else "unknown", "at": at, "since": result.get("since") if fresh else None,
            "why": why, "ms": result.get("ms") if fresh else None, "icon": f"/site-icons/{icon}" if icon else None,
        }
    return services, problems
