# ruff: noqa: E501
"""Makes a small Wikipedia: a ZIM file whose pages have the markup of real ones, with everything the reader has to handle.

    python testing/library.py OUT.zim [--edition 2026-06] [--articles 12] [--no-index]
"""

from __future__ import annotations

import argparse
from pathlib import Path

from libzim.writer import Creator, Hint, Item, StringProvider  # type: ignore[import-not-found]

SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="8ex" height="2.6ex" viewBox="0 0 80 26"><path d="M4 20 L20 4 L36 20 M44 8 H76 M44 16 H76" stroke="#000" fill="none"/></svg>'


def cite(n: int) -> str:
    return f'<sup class="mw-ref reference" id="cite_ref-{n}"><a href="#cite_note-{n}"><span class="mw-reflink-text">[{n}]</span></a></sup>'


def references(*texts: str) -> str:
    rows = "".join(
        f'<li id="cite_note-{n}"><span class="mw-cite-backlink"><a href="#cite_ref-{n}">↑</a></span> <span class="mw-reference-text">{t}</span></li>'
        for n, t in enumerate(texts, 1)
    )
    return f'<h2 id="References">References</h2><div class="reflist"><div class="mw-references-wrap"><ol class="mw-references references">{rows}</ol></div></div>'


def page(title: str, body: str) -> str:
    return (
        f'<!DOCTYPE html><html class="client-js"><head><meta charset="UTF-8"><title>{title}</title><link href="./-/s/style.css" rel="stylesheet">'
        f'<script src="./-/j/js_modules/startup.js"></script></head><body class="mediawiki mw-hide-empty-elt"><div id="content" class="mw-body">'
        f'<h1 id="firstHeading"><span class="mw-page-title-main">{title}</span></h1><div id="mw-content-text"><div class="mw-parser-output">'
        f'<style data-mw-deduplicate="TemplateStyles:r1">.mw-parser-output .hatnote{{font-style:italic}}</style>{body}</div></div></div></body></html>'
    )


GLACIER = f"""
<div role="note" class="hatnote navigation-not-searchable">This article is about the geological formation. For other uses, see <a href="Glacier_(disambiguation)">Glacier (disambiguation)</a>.</div>
<table class="infobox vcard"><caption>Glacier</caption><tr><th scope="row">Share of land</th><td>About 10%</td></tr><tr><th scope="row">Fresh water held</th><td>69%{cite(1)}</td></tr></table>
<p class="mw-empty-elt"></p>
<p>A <b>glacier</b> (<span class="rt-commentedText"><span class="IPA">/ˈɡlæsiər/</span></span>; <small>US:</small> <span class="IPA">/ˈɡleɪʃər/</span>) is a persistent body of dense <a href="Ice" title="Ice">ice</a> that is constantly moving downhill under its own weight.{cite(1)} It forms where the accumulation of <a href="Snow">snow</a> exceeds its <a href="Ablation">ablation</a> over many years, often centuries. Glaciers slowly deform and flow under stresses induced by their weight, creating <a href="Crevasse">crevasses</a> and other distinguishing features.{cite(2)}</p>
<p>On Earth, 99% of glacial ice is contained within vast <a href="Ice_sheet">ice sheets</a> in the <a href="Polar_region">polar regions</a>, but glaciers may be found in mountain ranges on every continent other than the Australian mainland.<sup class="noprint Inline-Template">[<i><a href="Wikipedia:Citation_needed">citation needed</a></i>]</sup></p>
<div class="toc" id="toc"><h2 id="mw-toc-heading">Contents</h2></div>
<section data-mw-section-id="1"><h2 id="Etymology_and_related_terms">Etymology and related terms</h2>
<p>The word <i>glacier</i> is a <a href="Loanword">loanword</a> from French and goes back to the Vulgar Latin <i lang="la">glaciārium</i>, derived from the Late Latin <i lang="la">glacia</i>, meaning "ice".{cite(3)}</p></section>
<section data-mw-section-id="2"><h2 id="Types">Types</h2><figure class="mw-halign-right" typeof="mw:File/Thumb"><figcaption>Mouth of the Schlatenkees glacier</figcaption></figure>
<section data-mw-section-id="3"><h3 id="By_size">Classification by size, shape and behavior</h3>
<div class="hatnote">Further information: <a href="Glacier_morphology">Glacier morphology</a></div>
<p>Glaciers are categorized by their morphology, thermal characteristics, and behavior. <i>Alpine glaciers</i> form on the crests and slopes of mountains.</p>
<ul><li><a href="Alpine_glacier">Alpine glaciers</a> are bounded by valley walls.</li><li>Continental glaciers cover more than 50,000&nbsp;km<sup>2</sup>.</li></ul>
<table class="wikitable sortable"><caption>Largest glaciers outside the polar regions</caption><thead><tr><th>Glacier</th><th>Country</th><th>Length</th><th>Area</th></tr></thead><tbody>
<tr><td><a href="Fedchenko_Glacier">Fedchenko</a></td><td>Tajikistan</td><td>77 km</td><td>700 km<sup>2</sup></td></tr><tr><td>Siachen</td><td>Disputed</td><td>76 km</td><td>930 km<sup>2</sup></td></tr><tr><td>Biafo</td><td>Pakistan</td><td>67 km</td><td>572 km<sup>2</sup></td></tr></tbody></table></section>
<section data-mw-section-id="4"><h3 id="By_thermal_state">Classification by thermal state</h3><p>Glaciers can also be classified by the thermal state of their ice. In a temperate glacier, the ice is at its melting point throughout the year.</p></section></section>
<section data-mw-section-id="5"><h2 id="Motion">Motion</h2>
<p>The speed of a glacier follows from <span class="mwe-math-element"><span class="mwe-math-mathml-inline" style="display: none;"><math alttext="{{\\displaystyle \\Sigma =k\\tau ^{{n}}}}"><mi>x</mi></math></span><img src="./_assets_/ab12.svg" class="mwe-math-fallback-image-inline" aria-hidden="true" style="vertical-align: -0.338ex; width:8.5ex; height:2.3ex;" alt="{{\\displaystyle \\Sigma =k\\tau ^{{n}}}}"></span>, where <i>n</i> is about 3. See <a href="https://example.org/flow" class="external text">Glen's flow law</a> and <a href="Ice#Physical_properties">the properties of ice</a>. <script>document.title = "pwned"</script><img src="https://evil.example/x.png" onerror="alert(1)"><a href="javascript:alert(1)">bad link</a></p>
<blockquote><p>The glacier was God's great plough set at work ages ago to grind, furrow, and knead over the surface of the earth.</p></blockquote></section>
<section data-mw-section-id="6"><h2 id="Gallery">Gallery</h2><ul class="gallery"><li>Three pictures that aren't here</li></ul></section>
<section data-mw-section-id="7"><h2 id="See_also">See also</h2><ul><li><a href="Ice_age">Ice age</a></li><li><a href="Ice:_A_Memoir">Ice: A Memoir</a></li><li><a href="File:Glacier.jpg">File:Glacier.jpg</a></li></ul></section>
{references('<cite>Post, Austin (2000). <a href="https://example.org/ice"><i>Glacier ice</i></a>. University of Washington Press.</cite>', "“Glaciers”. <i>National Snow and Ice Data Center</i>.", "Simpson, D.P. (1979). <i>Cassell's Latin Dictionary</i>.")}
<div class="navbox" role="navigation"><table><tr><td>Navigation that should be gone</td></tr></table></div>
"""

ICE = f"""<p><b>Ice</b> is <a href="Water">water</a> that is frozen into a solid state, typically forming at or below temperatures of 0&nbsp;°C. As a naturally occurring crystalline inorganic solid with an ordered structure, ice is considered to be a mineral.{cite(1)}</p>
<h2 id="Physical_properties">Physical properties</h2><p>Ice possesses a regular crystalline structure based on the molecule of water. A <a href="Glacier">glacier</a> is a large body of it.</p>{references("Mineralogical notes.")}"""

ARTICLES = {
    "Glacier": ("Glacier", GLACIER),
    "Ice": ("Ice", ICE),
    "Water": ("Water", "<p><b>Water</b> is an inorganic compound with the chemical formula H<sub>2</sub>O. It is a transparent, tasteless, odorless, and nearly colorless chemical substance.</p>"),
    "Fedchenko_Glacier": ("Fedchenko Glacier", "<p>The <b>Fedchenko Glacier</b> is a large glacier in the Pamir Mountains of Tajikistan. The glacier is long and narrow, currently extending for 77 kilometres.</p>"),
    "Ice_age": ("Ice age", "<p>An <b>ice age</b> is a long period of reduction in the temperature of Earth's surface, resulting in the presence or expansion of glaciers. Water is locked up in them.</p>"),
    "AC/DC": ("AC/DC", "<p><b>AC/DC</b> are an Australian rock band formed in Sydney in 1973. Their music is a mix of hard rock and blues rock.</p>"),
    "What_Is_Life?": ("What Is Life?", "<p><b>What Is Life?</b> is a 1944 science book written for the lay reader by the physicist Erwin Schrödinger.</p>"),
}


class Entry(Item):  # type: ignore[misc]
    def __init__(self, path: str, title: str, content: str, kind: str, front: bool):
        super().__init__()
        self.path, self.title, self.content, self.kind, self.front = path, title, content, kind, front

    def get_path(self) -> str:
        return self.path

    def get_title(self) -> str:
        return self.title

    def get_mimetype(self) -> str:
        return self.kind

    def get_contentprovider(self) -> StringProvider:
        return StringProvider(self.content)

    def get_hints(self) -> dict[Hint, bool]:
        return {Hint.FRONT_ARTICLE: self.front}


def make(target: Path, edition: str = "2026-06", extra: int = 12, index: bool = True) -> Path:
    target.unlink(missing_ok=True)
    creator = Creator(target)
    if index:
        creator.config_indexing(True, "eng")
    creator.set_mainpath("Glacier")
    with creator:
        for path, (title, body) in ARTICLES.items():
            creator.add_item(Entry(path, title, page(title, body), "text/html", True))
        for n in range(extra):
            text = f"<p>The <b>North Cascades glacier {n}</b> is one of the glaciers of edition {edition}. Its water feeds the Skagit River, and it has lost much of its ice.</p>"
            creator.add_item(Entry(f"North_Cascades_glacier_{n}", f"North Cascades glacier {n}", page(f"North Cascades glacier {n}", text), "text/html", True))
        creator.add_item(Entry("_assets_/ab12.svg", "", SVG, "image/svg+xml", False))
        creator.add_redirection("Glaciers", "Glaciers", "Glacier", {Hint.FRONT_ARTICLE: True})
        for name, value in {
            "Name": "wikipedia_en_all", "Title": "Wikipedia", "Language": "eng", "Creator": "Wikipedia", "Publisher": "openZIM", "Date": f"{edition}-15",
            "Description": "A small stand-in for Wikipedia", "Flavour": "nopic",
        }.items():
            creator.add_metadata(name, value)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--edition", default="2026-06")
    parser.add_argument("--articles", type=int, default=12)
    parser.add_argument("--no-index", action="store_true")
    given = parser.parse_args()
    make(given.out, given.edition, given.articles, not given.no_index)
