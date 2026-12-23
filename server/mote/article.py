"""Takes a Wikipedia page apart and builds a clean one: only its text, tables, formulas and references, with none of its markup kept.

Everything in it is untrusted. The page is rebuilt from a short list of elements, then sanitized once more at the end.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any
from urllib.parse import quote, unquote, urljoin, urlsplit

import nh3
from lxml import html
from lxml.html import HtmlElement

DROP = (
    "script", "style", "link", "meta", "noscript", "template", "iframe", "object", "embed", "form", "input", "button", "select", "textarea",
    "audio", "video", "map", "nav", "svg", "canvas",
)
DROP_CLASSES = {
    "navbox", "navbox-styles", "metadata", "mw-editsection", "noprint", "sistersitebox", "ambox", "mbox-small", "mw-empty-elt", "vertical-navbox",
    "sidebar", "portalbox", "portal-bar", "authority-control", "catlinks", "mw-jump-link", "Z3988", "sortkey", "toc", "stub", "gallery",
    "mw-indicators", "printfooter", "error", "shortdescription", "nomobile", "zim-footer", "geo-nondefault", "mw-kartographer-container",
}
DROP_IDS = {"coordinates", "toc", "catlinks", "siteSub", "contentSub", "mw-toc-heading"}
TAGS = {
    "p", "br", "hr", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "dl", "dt", "dd", "b", "strong", "i", "em", "s", "u", "small", "sub", "sup",
    "code", "pre", "kbd", "var", "samp", "blockquote", "cite", "q", "abbr", "table", "caption", "thead", "tbody", "tfoot", "tr", "th", "td", "a",
    "span", "div", "img", "figure", "figcaption", "details", "summary", "time", "bdi", "wbr", "ruby", "rt", "rp", "ins", "del",
}
KEEP_CLASSES = {"note", "facts", "data", "ref", "ext", "scroll", "quote", "formula", "block"}
APPENDIX = {"References", "See also", "External links", "Notes", "Further reading"}
OUTSIDE = re.compile(r"//|[a-zA-Z]+://|(mailto|tel|sms|geo|news|magnet|urn|data|blob|about|javascript|vbscript):")
STYLE = re.compile(r"(width|height|vertical-align)\s*:\s*(-?\d{1,3}(?:\.\d{1,4})?ex)")


def _classes(el: HtmlElement) -> set[str]:
    return set((el.get("class") or "").split())


def _drop(el: HtmlElement) -> None:
    if el.getparent() is not None:
        el.drop_tree()


def _text(el: HtmlElement) -> str:
    return re.sub(r"\s+", " ", el.text_content()).strip()


def local_path(base: str, href: str) -> str | None:
    """The path of another page in the same library, or None for anything else."""
    if OUTSIDE.match(href):
        return None
    # "Alien: Covenant" is a title, but would be read as an address without the "./".
    relative = href if href.startswith(("/", "#", "?", ".")) else f"./{href}"
    joined = urlsplit(urljoin(f"http://x/{quote(base)}", relative)).path
    return unquote(joined.lstrip("/")) or None


def parse(content: bytes) -> tuple[str, HtmlElement]:
    """The title, and the part of the page that holds the article."""
    tree = html.document_fromstring(content, parser=html.HTMLParser(encoding="utf-8", remove_comments=True, remove_pis=True))
    heading = tree.xpath("//*[contains(@class, 'mw-page-title-main')] | //h1")
    title = _text(heading[0]) if heading else (tree.findtext(".//title") or "").strip()
    found = tree.xpath("//*[@id='mw-content-text'] | //*[contains(concat(' ', @class, ' '), ' mw-parser-output ')] | //*[@id='content'] | //body")
    order = {"mw-content-text": 0, "content": 2}
    body = min(found, key=lambda el: 3 if el.tag == "body" else order.get(el.get("id") or "", 1)) if found else tree
    for el in list(body.iter()):
        if not isinstance(el.tag, str):
            continue
        if el.tag in DROP or el.tag == "h1" or _classes(el) & DROP_CLASSES or el.get("id") in DROP_IDS:
            _drop(el)
    # The file's own footer. The reader shows the source and the license itself.
    for el in body.xpath(".//div[starts-with(normalize-space(.), 'This article is issued from')]"):
        _drop(el)
    return title, body


def _paragraphs(body: HtmlElement) -> Iterable[HtmlElement]:
    for p in body.iter("p"):
        if not any(a.tag in {"table", "blockquote", "li", "figure"} or "hatnote" in _classes(a) for a in p.iterancestors()):
            yield p


def _plain(p: HtmlElement) -> str:
    """A paragraph as someone would read it aloud: no reference marks, no pronunciation leftovers."""
    copy = html.fromstring(html.tostring(p, encoding="unicode", with_tail=False))
    for el in list(copy.iter("sup", "span")):
        if _classes(el) & {"reference", "noexcerpt", "Inline-Template", "IPA", "rt-commentedText", "ext-phonos"} or el.get("typeof") == "mw:Extension/ref":
            _drop(el)
    text = _text(copy)
    text = re.sub(r"\[\s*(\d+|[a-z]|note \d+|citation needed|update)\s*\]", "", text)
    text = re.sub(r"\(\s*[;,]?\s*\)|\(\s*[;,]\s*", lambda m: "(" if m[0].rstrip()[-1] != ")" else "", text)
    text = re.sub(r"\b[A-Z]\w+(?: [a-z]+)? pronunciation:\s*(?=[,;)])[,;]?\s*", "", text)
    text = re.sub(r"\s*\((?:\s*(?:US|UK|also|or|[A-Z][a-z]+)\s*:?\s*[;,]?)*:\s*[;,]?\s*\)", "", text)
    return re.sub(r"\s+([,.;:)])", r"\1", re.sub(r"\s+", " ", text)).strip()


def sentences(text: str) -> list[str]:
    """Split where a sentence ends, not after an initial or a common abbreviation."""
    parts = re.split(r"(?<=[.!?])(?<!\b[A-Z]\.)(?<!\b(?:Dr|Mr|St|vs|ca|cf|no|No)\.)(?<!\b(?:Mrs|e\.g|i\.e|etc)\.)\s+(?=[\"“(]?[A-Z0-9])", text)
    return [p for p in parts if p]


def lead(body: HtmlElement, limit: int = 320) -> str:
    """The opening of the article, cut after a whole sentence."""
    for p in _paragraphs(body):
        text = _plain(p)
        if len(text) > 40:
            return fit(sentences(text), limit)
    return ""


def fit(parts: list[str], limit: int) -> str:
    out = parts[0]
    for part in parts[1:]:
        if len(out) + len(part) + 1 > limit:
            break
        out += " " + part
    return out if len(out) <= limit * 1.4 else out[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def excerpt(body: HtmlElement, words: list[str], limit: int = 280) -> str:
    """Whole sentences around the best match, or the opening if the words are only in tables."""
    stems = [re.compile(rf"\b{re.escape(w[:-1] if len(w) > 4 and w.endswith('s') else w)}", re.I) for w in words]
    best: tuple[float, str] = (0, "")
    for number, p in enumerate(_paragraphs(body)):
        if number > 80:
            break
        text = _plain(p)
        if len(text) < 40 or not any(s.search(text) for s in stems):
            continue
        parts = sentences(text)
        for i, part in enumerate(parts):
            hits = sum(bool(s.search(part)) for s in stems)
            score = hits - number * 0.01 - i * 0.002
            if hits and score > best[0]:
                best = (score, fit(parts[i:], limit))
    return best[1] or lead(body, limit)


def _references(body: HtmlElement) -> str:
    """All numbered references, moved out of the text."""
    kept = []
    for ol in body.xpath(".//ol[contains(concat(' ', @class, ' '), ' references ')]"):
        for li in ol.iterchildren("li"):
            for back in li.xpath(".//*[contains(@class, 'mw-cite-backlink')]"):
                _drop(back)
            kept.append(html.tostring(li, encoding="unicode", with_tail=False))
        holder = ol.getparent()
        _drop(ol)
        if holder is not None and _classes(holder) & {"reflist", "mw-references-wrap", "references-small"} and not _text(holder):
            _drop(holder)
    return f"<ol>{''.join(kept)}</ol>" if kept else ""


def _images(body: HtmlElement, base: str, file_root: str) -> None:
    """Formulas are pictures with a text version. All other pictures are missing from a text edition, so their frames go too."""
    for img in list(body.iter("img")):
        path, alt = local_path(base, img.get("src") or ""), img.get("alt") or ""
        formula = "mwe-math" in (img.get("class") or "") or bool(img.xpath("ancestor::*[contains(@class, 'mwe-math-element')]"))
        size = "; ".join(f"{k}: {v}" for k, v in STYLE.findall(img.get("style") or ""))
        img.attrib.clear()
        if not path or not formula:
            _drop(img)
            continue
        img.set("src", f"{file_root}/{quote(path)}")
        img.set("alt", alt)
        img.set("class", "formula")
        if size:
            img.set("style", size)
    for math in list(body.iter("math")):
        element = math.xpath("ancestor::*[contains(@class, 'mwe-math-element')]")
        if not element or not element[0].xpath(".//img"):
            text = html.Element("code")
            text.text = math.get("alttext") or _text(math)
            math.addprevious(text)
        _drop(math)
    for figure in list(body.xpath(".//figure | .//*[contains(concat(' ', @class, ' '), ' thumb ')]")):
        if not figure.xpath(".//img"):
            _drop(figure)


def _links(root: HtmlElement, base: str, page_root: str) -> None:
    for a in list(root.iter("a")):
        href = a.get("href") or ""
        a.attrib.clear()
        if href.startswith("#"):
            a.set("href", href)
        elif re.match(r"(https?:)?//", href):
            a.set("href", f"https:{href}" if href.startswith("//") else href)
            a.set("class", "ext")
        elif path := local_path(base, href):
            fragment = urlsplit(href).fragment
            if re.match(r"(File|Image|Media):", path):
                _drop(a)
                continue
            if re.match(r"(Special|Template|Category|Help|Wikipedia|Portal):", path):
                a.drop_tag()
                continue
            a.set("href", f"{page_root}/{quote(path)}" + (f"#{quote(unquote(fragment))}" if fragment else ""))
        else:
            a.drop_tag()


def _stacks(root: HtmlElement) -> None:
    """Formulas such as SF₆ put a raised and a lowered part on two lines of their own. In running text they belong on one."""
    for br in list(root.iter("br")):
        parent = br.getparent()
        if parent is not None and parent.tag == "span" and {"sup", "sub"} <= {c.tag for c in parent}:
            br.drop_tag()
    for el in list(root.iter("sup", "sub")):
        if not _text(el) and not el.xpath(".//img"):
            _drop(el)


def _tidy(root: HtmlElement) -> None:
    """Gives the few things that need their own look one of our names, and takes every other class, style and event away."""
    for el in list(root.iter()):
        if not isinstance(el.tag, str) or (el.tag in {"a", "img"} and el.get("class") in {"ext", "formula"}):
            continue
        names, keep = _classes(el), {k: v for k, v in el.attrib.items() if k in {"href", "src", "colspan", "rowspan", "scope", "start", "id", "title"}}
        if el.tag != "abbr":
            keep.pop("title", None)
        if names & {"hatnote", "rellink", "dablink"}:
            keep["class"] = "note"
        elif el.tag == "table":
            keep["class"] = "facts" if any(n.startswith("infobox") for n in names) else "data"
        elif el.tag == "sup" and names & {"reference", "mw-ref"}:
            keep["class"] = "ref"
        elif el.tag == "div" and names & {"quotebox", "poem"}:
            keep["class"] = "quote"
        el.attrib.clear()
        el.attrib.update(keep)
        if el.tag == "details":
            el.tag = "div"
        elif el.tag == "summary":
            el.drop_tag()
    for table in list(root.iter("table")):
        if len(table.xpath(".//tr")) == 0:
            _drop(table)
        elif not any(p.tag == "table" for p in table.iterancestors()) and table.get("class") == "data":
            wrap = html.Element("div")
            wrap.set("class", "scroll")
            wrap.set("tabindex", "0")
            table.addprevious(wrap)
            wrap.tail, table.tail = table.tail, None
            wrap.append(table)


def _headings(root: HtmlElement) -> list[dict[str, Any]]:
    toc = []
    headings = [h for h in root.iter("h2", "h3", "h4", "h5", "h6")]
    for number, h in enumerate(headings):
        title = _text(h)
        if not title:
            _drop(h)
            continue
        inner = h.xpath(".//*[@id]")
        name = h.get("id") or (inner[0].get("id") if inner else "") or f"section-{number}"
        for child in list(h.iterdescendants()):
            child.attrib.pop("id", None)
        h.attrib.clear()
        h.set("id", name)
        if h.tag in {"h2", "h3"}:
            toc.append({"id": name, "title": title, "level": int(h.tag[1])})
    return toc


def _empty_sections(root: HtmlElement) -> None:
    """Headings with nothing under them, such as "References" once those have moved, or a gallery without its pictures."""
    everything = [el for el in root.iter() if isinstance(el.tag, str)]
    order = {el: n for n, el in enumerate(everything)}
    headings = [el for el in everything if re.fullmatch(r"h[2-6]", str(el.tag))]
    for h, after in reversed(list(zip(headings, [*headings[1:], None], strict=False))):
        level = int(str(h.tag)[1])
        later = [x for x in headings if order[x] > order[h] and x.getparent() is not None]
        nested = bool(later) and int(str(later[0].tag)[1]) > level
        end = order[after] if after is not None else len(everything)
        inside = set(h.iterdescendants())
        content = any(
            el not in inside and ((el.text or "").strip() or (el.tail or "").strip() or el.tag == "img")
            for el in everything[order[h] + 1:end] if el.getparent() is not None
        ) or bool((h.tail or "").strip())
        if not content and not nested:
            _drop(h)


def _clean(markup: str) -> str:
    def attribute(tag: str, name: str, value: str) -> str | None:
        if name == "class":
            return value if value in KEEP_CLASSES else None
        if name == "href" and not value.startswith(("/", "#", "https://", "http://")):
            return None
        if name == "src" and not value.startswith("/api/library/"):
            return None
        return value

    return nh3.clean(
        markup, tags=TAGS, attribute_filter=attribute, link_rel="noopener noreferrer", url_schemes={"http", "https"},
        attributes={
            "*": {"id", "class"}, "a": {"href"}, "img": {"src", "alt", "style"}, "td": {"colspan", "rowspan"}, "th": {"colspan", "rowspan", "scope"},
            "ol": {"start"}, "abbr": {"title"}, "div": {"tabindex"},
        },
        filter_style_properties={"width", "height", "vertical-align"},
    ).strip()


def rebuild(content: bytes, path: str, page_root: str, file_root: str) -> dict[str, Any]:
    title, body = parse(content)
    opening = lead(body)
    _images(body, path, file_root)
    references = _references(body)
    _empty_sections(body)
    toc = _headings(body)
    _links(body, path, page_root)
    _stacks(body)
    _tidy(body)
    markup = "".join([body.text or "", *(html.tostring(el, encoding="unicode") for el in body.iterchildren())])
    refs = ""
    if references:
        block = html.fragment_fromstring(references)
        _links(block, path, page_root)
        _tidy(block)
        refs = _clean(html.tostring(block, encoding="unicode"))
    clean = _clean(markup)
    for _ in range(2):  # Twice, because emptying one can leave its parent empty.
        clean = re.sub(r"<(p|div|span|li|ul|dl|dd)>\s*</\1>", "", clean)
    return {"title": title, "lead": opening, "html": clean, "toc": toc, "references": refs}


def preview(content: bytes) -> dict[str, Any]:
    title, body = parse(content)
    paragraphs = []
    for p in _paragraphs(body):
        text = _plain(p)
        if len(text) > 40:
            paragraphs.append(fit(sentences(text), 700))
        if len(paragraphs) == 2:
            break
    toc = [t["title"] for t in _headings(body) if t["level"] == 2 and t["title"] not in APPENDIX]
    return {"title": title, "paragraphs": paragraphs, "sections": toc[:8]}
