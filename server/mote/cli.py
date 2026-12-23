"""mote serve | worker | librarian | migrate | sync | publish | check"""

from __future__ import annotations

import argparse
import logging
import os
import sys

import httpx

from .config import Config
from .db import Store, migrate
from .github import GitHub
from .manifest import load_apps, load_libraries
from .sync import Sync


def main() -> int:
    parser = argparse.ArgumentParser(prog="mote")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="run the web app")
    commands.add_parser("worker", help="follow GitHub and fill the mirror")
    commands.add_parser("librarian", help="look after the library files")
    commands.add_parser("migrate", help="create or update the database")
    commands.add_parser("sync", help="read GitHub and update the mirror once")
    commands.add_parser("publish", help="build the catalogue again from what is known")
    commands.add_parser("check", help="check every manifest")
    command = parser.parse_args().command
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    config = Config.load()

    if command == "check":
        apps, problems = load_apps(config.catalogue, config.etc)
        for problem in problems:
            print(problem, file=sys.stderr)
        print(f"{len(apps)} apps and {len(load_libraries(config.catalogue, config.etc))} libraries are fine, {len(problems)} are not")
        return 1 if problems else 0
    if command == "serve":
        import uvicorn

        uvicorn.run(
            "mote.app:create_app", factory=True, host=os.environ.get("MOTE_HOST", "127.0.0.1"), port=int(os.environ.get("MOTE_PORT", "8430")),
            log_level="info", access_log=False, server_header=False, timeout_graceful_shutdown=10,
        )
        return 0
    from . import worker

    if command == "worker":
        worker.sync_forever(config)
        return 0
    if command == "librarian":
        return worker.keep_library(config)
    if command == "migrate":
        before, after = migrate(config.db)
        print(f"database: version {before} to {after}")
        return 0
    store = Store(config.db)
    with httpx.Client(headers={"User-Agent": config.user_agent}, follow_redirects=True, timeout=30) as client:
        sync = Sync(config, store, GitHub(config, store, client))
        if command == "publish":
            sync.publish()
            return 0
        return 0 if sync.run() else 1


if __name__ == "__main__":
    sys.exit(main())
