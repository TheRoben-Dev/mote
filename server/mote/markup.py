"""Turns Markdown from the repos into safe HTML and plain text. All of it is treated as untrusted."""

from __future__ import annotations

import re
from html import unescape
from posixpath import normpath
from urllib.parse import urljoin, urlsplit

import nh3
from markdown_it import MarkdownIt

_md = MarkdownIt("commonmark", {"html": True, "linkify": False}).enable(["table", "strikethrough"])
TAGS = {
    "p", "br", "hr", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "strong", "b", "em", "i", "s", "del", "code", "pre", "kbd", "blockquote",
    "h1", "table", "thead", "tbody", "tr", "th", "td", "a", "sub", "sup", "details", "summary",
}


def _outline(html: str, top: int) -> str:
    """Headings start at `top` and never skip a level, whatever the author wrote."""
    above: list[int] = []

    def level(match: re.Match[str]) -> str:
        if not match[1]:
            here = int(match[2])
            while above and above[-1] >= here:
                above.pop()
            above.append(here)
        return f"<{match[1]}h{min(6, top + len(above) - 1)}"

    return re.sub(r"<(/?)h([1-6])\b", level, html)


def render(text: str, base: str | None = None, top: int = 2) -> str:
    """`base` is the folder on GitHub that relative links start from. Pictures are left out: the page may only load its own."""
    text = re.sub(r"^(>\s*)\[!(\w+)\]\s*$", lambda m: f"{m[1]}**{m[2].capitalize()}**\n{m[1]}", text, flags=re.M)
    html = _md.render(text)

    def link(tag: str, name: str, value: str) -> str | None:
        if name != "href":
            return value
        if value.startswith("#"):
            return None
        target = urljoin(base, value) if base else value
        parts = urlsplit(target)
        if parts.scheme not in {"http", "https"} or not parts.netloc:
            return None
        return parts._replace(path=normpath(parts.path) if ".." in parts.path else parts.path).geturl()

    clean = nh3.clean(
        html, tags=TAGS, attributes={"a": {"href"}, "th": {"align"}, "td": {"align"}, "ol": {"start"}},
        attribute_filter=link, link_rel="noopener noreferrer", url_schemes={"http", "https"}, set_tag_attribute_values={"a": {"target": "_blank"}},
        clean_content_tags={"script", "style"},
    )
    clean = re.sub(r"<a(?![^>]*href)[^>]*>(.*?)</a>", r"\1", clean, flags=re.S)
    clean = re.sub(r"<a [^>]*>\s*</a>", "", clean)
    clean = re.sub(r"<(p|li|h[1-6])>\s*</\1>\s*", "", clean)
    # Long lines scroll sideways, which has to work from the keyboard too.
    return _outline(clean, top).replace("<pre>", '<pre tabindex="0">').strip()


def plain(html: str) -> str:
    """Readable text, with a space where a block ended."""
    text = re.sub(r"</(p|li|h[1-6]|tr|td|th|pre|blockquote|summary)>|<br\s*/?>", " ", html)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", text))).strip()


def headline(body: str, limit: int = 90) -> str:
    """One short line about a release, from the first thing its notes say that isn't a heading."""
    html = render(body)
    for block in re.findall(r"<(?:li|p)>(.*?)(?:</li>|</p>|<ul>)", html, flags=re.S):
        bold = re.match(r"\s*(?:<p>)?\s*(?:New: |Fixed: )?<strong>(.*?)</strong>", block, flags=re.S)
        text = plain(bold[1] if bold and len(plain(bold[1])) > 12 else block)
        if len(text) < 6 or re.match(r"(sha-?256|full changelog|download|install|extract|test build)\b", text, re.I):
            continue
        if re.fullmatch(r"(steam ?deck|steamos|linux|mac(os)?|windows|rog ally|android( tv)?|samsung tv|and|[/,&:.\s])+", text, re.I):
            continue  # The name of a section, not news.
        text = re.sub(r"^(New|Fixed|Also): ", "", text)
        text = text[:1].upper() + text[1:]
        sentence = re.split(r"(?<=[.!?:])\s", text, maxsplit=1)[0].rstrip(".:")
        if len(sentence) <= limit:
            return sentence
        return sentence[:limit].rsplit(" ", 1)[0].rstrip(",;") + "…"
    return ""


def sections(text: str) -> list[tuple[str, str]]:
    """A document split at its headings, as (heading, plain text). Headings inside code blocks don't count."""
    out: list[tuple[str, list[str]]] = [("", [])]
    fenced = False
    for line in text.splitlines():
        if re.match(r"\s*(```|~~~)", line):
            fenced = not fenced
        found = None if fenced else re.match(r"#{1,4}\s+(.*?)\s*#*$", line)
        if found:
            out.append((plain(render(found[1])), []))
        else:
            out[-1][1].append(line)
    return [(title, body) for title, lines in out if (body := plain(render("\n".join(lines))))]
