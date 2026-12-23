#!/usr/bin/env python3
"""Reads and extends CHANGELOG.md for the release workflows.

changelog.py notes VERSION       prints that version's section, and fails if there is none
changelog.py add VERSION DATE    adds a section above the newest version, with its text from stdin
"""

import re
import sys
from pathlib import Path

FILE = Path(__file__).resolve().parents[1] / "CHANGELOG.md"


def notes(text: str, version: str) -> str:
    found = re.search(rf"^## {re.escape(version)}\b[^\n]*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not found or not found[1].strip():
        raise SystemExit(f"CHANGELOG.md has no notes for {version}. Add a '## {version} (date)' section first.")
    return found[1].strip()


def add(text: str, version: str, date: str, body: str) -> str:
    first = re.search(r"^## \d", text, re.M)
    at = first.start() if first else len(text)
    return f"{text[:at].rstrip()}\n\n## {version} ({date})\n\n{body.strip()}\n\n{text[at:]}".rstrip() + "\n"


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["notes", version]:
            print(notes(FILE.read_text(), version))
        case ["add", version, date]:
            FILE.write_text(add(FILE.read_text(), version, date, sys.stdin.read()))
        case _:
            raise SystemExit(__doc__)
