"""Version numbers and the tag patterns that hold them."""

from __future__ import annotations

import re
from functools import cache, total_ordering

NUMBER = r"\d+\.\d+\.\d+(?:-[0-9A-Za-z]+(?:\.[0-9A-Za-z]+)*)?"


@total_ordering
class Version:
    """Semantic version order: 0.14.0-test.9 < 0.14.0-test.104 < 0.14.0."""

    def __init__(self, text: str):
        if not re.fullmatch(NUMBER, text):
            raise ValueError(f"{text!r} is not a version")
        self.text = text
        core, _, pre = text.partition("-")
        self.core = tuple(map(int, core.split(".")))
        self.pre = tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split(".")) if pre else ()

    @property
    def key(self) -> tuple[tuple[int, ...], bool, tuple[tuple[int, int, str], ...]]:
        return self.core, not self.pre, self.pre

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Version) and self.key == other.key

    def __lt__(self, other: Version) -> bool:
        return self.key < other.key

    def __hash__(self) -> int:
        return hash(self.key)

    def __str__(self) -> str:
        return self.text


@cache
def _tag_pattern(tag: str) -> re.Pattern[str]:
    before, _, after = tag.partition("{version}")
    return re.compile(f"{re.escape(before)}({NUMBER}){re.escape(after)}")


def version_in(tag: str, pattern: str) -> Version | None:
    """The version in a tag, if the whole tag has this product's form. `v{version}` never matches `server-v1.0.0` or `vex-v1.0.0`."""
    found = _tag_pattern(pattern).fullmatch(tag)
    return Version(found[1]) if found else None
