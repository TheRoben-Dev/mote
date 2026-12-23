import type { ComponentChildren, JSX } from "preact";
import { useEffect, useLayoutEffect, useRef, useState } from "preact/hooks";
import { encodePath, get } from "../core/api";
import { count, edition } from "../core/format";
import { setMote } from "../core/mote";
import { A, cameBack, entry, jump, native, navigate, useAddress } from "../core/router";
import { useCatalogue, useLoad } from "../core/store";
import type { Article, Doc, Preview, Section } from "../core/types";
import { explain, useTitle } from "../core/ui";

export function ArticlePage({ library, path }: { library: string; path: string }): JSX.Element {
  const { value, error, reload } = useLoad<Article>(`/api/library/${encodeURIComponent(library)}/article/${encodePath(path)}`);
  useTitle(value?.title ?? path.replaceAll("_", " "));
  if (error && !value) return <Failed title={path.replaceAll("_", " ")} error={error} retry={reload} />;
  if (!value) return <Loading title={path.replaceAll("_", " ")} />;
  return (
    <Reader title={value.title} html={value.html} toc={value.toc} references={value.references}>
      <p class="mono source">
        From {value.source}, <a href={value.license.url} target="_blank" rel="noopener">{value.license.name}</a>.{value.edition && ` Edition of ${edition(value.edition)}.`}{" "}
        <a href={value.live} target="_blank" rel="noopener">Live article<span class="say">, opens in a new tab</span></a>
      </p>
    </Reader>
  );
}

export function DocPage({ app, path }: { app: string; path: string }): JSX.Element {
  const url = useAddress(), shop = useCatalogue(), at = url.searchParams.get("at");
  const { value, error, reload } = useLoad<Doc>(`/api/docs/${encodeURIComponent(app)}/${encodePath(path)}`);
  useTitle(value?.title ?? path);
  useEffect(() => { const s = at && value?.toc.find((t) => t.title === at); if (s && !cameBack()) jump(`#${s.id}`); }, [value, at]);
  if (error && !value) return <Failed title={path} error={error} retry={reload} />;
  if (!value) return <Loading title="" />;
  return (
    <Reader title={value.title} html={value.html} toc={value.toc} references="">
      <p class="mono source">From my own repo, as of the last sync. <A to={`/app/${value.app}`}>{shop?.apps.find((a) => a.id === value.app)?.name ?? value.app}</A></p>
    </Reader>
  );
}

function BackLink(): JSX.Element {
  const search = entry().search, query = search ? new URL(search.url, location.href).searchParams.get("q") : null;
  if (!search) return <A class="more" to="/">Home</A>;
  // Really goes back, so the same result and the same place on the page return.
  return <A class="more" to={search.url} onClickCapture={(e) => { if (!native(e)) { e.preventDefault(); e.stopPropagation(); history.go(-entry().search!.steps); } }}>Back to results for “{query}”</A>;
}
const Loading = ({ title }: { title: string }): JSX.Element => (
  <><div class="artbar"><BackLink /></div><div class="art"><div /><article class="prose"><h1>{title}</h1><div class="lines" role="status"><span class="say">Loading</span><i /><i /><i /></div></article></div></>
);
function Failed({ title, error, retry }: { title: string; error: string; retry: () => void }): JSX.Element {
  useEffect(() => { if (error !== "no_article" && error !== "not_found") { setMote("offline"); return () => setMote("idle"); } return undefined; }, [error]);
  return (
    <><div class="artbar"><BackLink /></div><section class="empty"><h1 class="h1">{title}</h1><p class="sub">{explain(error)}</p>
      {error === "no_article" ? <A class="btn" to={`/search?q=${encodeURIComponent(title)}`}>Search for it</A> : <button class="btn" type="button" onClick={retry}>Try again</button>}</section></>
  );
}

function Reader({ title, html, toc, references, children }: { title: string; html: string; toc: Section[]; references: string; children: ComponentChildren }): JSX.Element {
  const body = useRef<HTMLElement>(null), [finding, find] = useState(false), at = useSection(body, toc);
  const click = (e: MouseEvent): void => {
    const link = (e.target as Element).closest<HTMLAnchorElement>("a[href]");
    if (!link || native(e)) return;
    const href = link.getAttribute("href")!;
    if (!/^(#|\/(read|docs|app)\/)/.test(href)) return;
    e.preventDefault();
    if (!href.startsWith("#") || document.getElementById(decodeURIComponent(href.slice(1)))) navigate(href);
  };
  const entries = [{ id: "main", title: "Introduction", level: 2 }, ...toc, ...(references ? [{ id: "references", title: "References", level: 2 }] : [])];
  return (
    <>
      <div class="artbar"><BackLink />{finding ? <Find body={body} close={() => find(false)} /> : <button class="btn" type="button" id="find" onClick={() => find(true)}>Find in article</button>}</div>
      {toc.length > 1 && <details class="toc small"><summary>Contents</summary><ul onClick={(e) => (e.currentTarget.parentElement as HTMLDetailsElement).removeAttribute("open")}>{entries.map((s) => <li key={s.id} class={`l${s.level}`}><A to={`#${encodeURIComponent(s.id)}`}>{s.title}</A></li>)}</ul></details>}
      <div class="art">
        <nav class="toc" aria-label="Contents">{toc.length > 1 && <ul>{entries.map((s) => <li key={s.id} class={`l${s.level}`}><A to={`#${encodeURIComponent(s.id)}`} aria-current={at === s.id ? "true" : undefined}>{s.title}</A></li>)}</ul>}</nav>
        <article class="prose" ref={body} onClick={click}>
          <h1>{title}</h1>
          <div class="text" dangerouslySetInnerHTML={{ __html: html }} />
          {references && <details id="references" class="refs"><summary><h2 class="h3">References</h2></summary><div dangerouslySetInnerHTML={{ __html: references }} /></details>}
          {children}
        </article>
        <Hover body={body} />
      </div>
    </>
  );
}

/** The section being read: the last heading above the upper third of the window. */
function useSection(body: { current: HTMLElement | null }, toc: Section[]): string {
  const [at, set] = useState("main");
  useEffect(() => {
    const heads = [...toc.map((t) => t.id), "references"].map((id) => document.getElementById(id)).filter((h): h is HTMLElement => h !== null && !!body.current?.contains(h));
    let waiting = false;
    const look = (): void => {
      waiting = false;
      let now = "main";
      for (const h of heads) { if (h.getBoundingClientRect().top > innerHeight / 3) break; now = h.id; }
      if (heads.length && scrollY + innerHeight >= document.documentElement.scrollHeight - 2 && scrollY > 0) now = heads.at(-1)!.id;
      set(now);
    };
    const scrolled = (): void => { if (!waiting) { waiting = true; requestAnimationFrame(look); } };
    look();
    addEventListener("scroll", scrolled, { passive: true });
    return () => removeEventListener("scroll", scrolled);
  }, [toc]);
  useEffect(() => { document.querySelector(".art > .toc a[aria-current]")?.scrollIntoView({ block: "nearest", behavior: "instant" }); }, [at]);
  return at;
}

/** Marks every match without changing the article, and steps through them. */
function Find({ body, close }: { body: { current: HTMLElement | null }; close: () => void }): JSX.Element {
  const [text, set] = useState(""), [ranges, found] = useState<Range[]>([]), [at, go] = useState(0), input = useRef<HTMLInputElement>(null);
  useEffect(() => { input.current?.focus(); return () => { CSS.highlights?.delete("find"); CSS.highlights?.delete("find-now"); document.getElementById("find")?.focus(); }; }, []);
  useLayoutEffect(() => {
    const wanted = text.trim().toLowerCase(), hits: Range[] = [];
    if (wanted && body.current) {
      const walk = document.createTreeWalker(body.current, NodeFilter.SHOW_TEXT);
      // Text is joined first, because a match can run across a link or a bold word.
      const nodes: { node: Node; from: number }[] = [];
      let all = "";
      for (let n = walk.nextNode(); n; n = walk.nextNode()) { nodes.push({ node: n, from: all.length }); all += n.nodeValue ?? ""; }
      const low = all.toLowerCase();
      if (low.length === all.length) {
        const spot = (i: number): [Node, number] => { let a = 0, b = nodes.length - 1; while (a < b) { const m = (a + b + 1) >> 1; if (nodes[m]!.from <= i) a = m; else b = m - 1; } return [nodes[a]!.node, i - nodes[a]!.from]; };
        for (let i = low.indexOf(wanted); i >= 0 && hits.length < 2000; i = low.indexOf(wanted, i + wanted.length)) {
          const r = new Range(), [end, last] = spot(i + wanted.length - 1);
          r.setStart(...spot(i));
          r.setEnd(end, last + 1);
          hits.push(r);
        }
      }
    }
    found(hits);
    const first = hits.findIndex((r) => r.getBoundingClientRect().top >= 0);
    go(Math.max(0, first));
    if (typeof Highlight !== "undefined") CSS.highlights.set("find", new Highlight(...hits));
  }, [text]);
  useEffect(() => {
    const now = ranges[at];
    if (!now) { CSS.highlights?.delete("find-now"); return; }
    now.startContainer.parentElement?.closest("details")?.setAttribute("open", "");
    if (typeof Highlight !== "undefined") CSS.highlights.set("find-now", new Highlight(now));
    const box = now.getBoundingClientRect();
    if (box.top < 90 || box.bottom > innerHeight - 40) scrollTo({ top: scrollY + box.top - innerHeight / 3, behavior: "instant" });
  }, [ranges, at]);
  const step = (by: number): void => { if (ranges.length) go((at + by + ranges.length) % ranges.length); };
  return (
    <div class="find" role="group" aria-label="Find in article" onKeyDown={(e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); } }}>
      <input ref={input} type="text" aria-label="Find in article" value={text} onInput={(e) => set(e.currentTarget.value)} autoComplete="off" spellcheck={false}
        onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); step(e.shiftKey ? -1 : 1); } else if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); step(e.key === "ArrowDown" ? 1 : -1); } }} />
      <span class="mono" role="status">{text.trim() ? (ranges.length ? `${count(at + 1)} of ${count(ranges.length)}` : "None") : ""}</span>
      <button class="btn" type="button" aria-label="Previous match" onClick={() => step(-1)}>Up</button><button class="btn" type="button" aria-label="Next match" onClick={() => step(1)}>Down</button><button class="btn" type="button" onClick={close}>Close</button>
    </div>
  );
}

type Card = { box: DOMRect; title: string | null; text: string } | null;
const seen = new Map<string, Preview>();
/** A short look at where a link leads, for a mouse or a keyboard. A phone goes straight there. */
function Hover({ body }: { body: { current: HTMLElement | null } }): JSX.Element | null {
  const [card, set] = useState<Card>(null), ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const root = body.current;
    if (!root) return;
    let timer: ReturnType<typeof setTimeout> | undefined, on: Element | null = null, stop = new AbortController();
    const leave = (): void => { clearTimeout(timer); stop.abort(); on = null; set(null); };
    const enter = (link: HTMLAnchorElement): void => {
      if (link === on) return;
      leave();
      on = link;
      const href = link.getAttribute("href") ?? "", box = link.getBoundingClientRect();
      if (href.startsWith("#cite")) {
        const note = document.getElementById(decodeURIComponent(href.slice(1)))?.textContent?.trim();
        if (note) timer = setTimeout(() => set({ box, title: null, text: note }), 150);
        return;
      }
      const match = /^\/read\/([^/]+)\/([^#]+)/.exec(href);
      if (!match) return;
      const address = `/api/library/${match[1]}/article/${match[2]}?preview=1`;
      stop = new AbortController();
      const { signal } = stop;
      timer = setTimeout(() => {
        const show = (p: Preview): void => { seen.set(address, p); if (on === link && p.paragraphs[0]) set({ box: link.getBoundingClientRect(), title: p.title, text: p.paragraphs[0] }); };
        const known = seen.get(address);
        if (known) show(known); else get<Preview>(address, signal).then(show, () => undefined);
      }, 280);
    };
    const link = (e: Event): HTMLAnchorElement | null => (e.target as Element).closest?.(".text a[href]") ?? null;
    const over = (e: PointerEvent): void => { if (e.pointerType !== "mouse") return; const l = link(e) as HTMLAnchorElement | null; if (l) enter(l); else if (on) leave(); };
    const focus = (e: Event): void => { const l = link(e); if (l?.matches(":focus-visible")) enter(l); };
    root.addEventListener("pointerover", over);
    root.addEventListener("pointerleave", leave);
    root.addEventListener("focusin", focus);
    root.addEventListener("focusout", leave);
    addEventListener("scroll", leave, { passive: true });
    return () => { leave(); root.removeEventListener("pointerover", over); root.removeEventListener("pointerleave", leave); root.removeEventListener("focusin", focus); root.removeEventListener("focusout", leave); removeEventListener("scroll", leave); };
  }, []);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!card || !el) return;
    const { width, height } = el.getBoundingClientRect(), below = card.box.bottom + 10;
    el.style.left = `${Math.max(12, Math.min(card.box.left, innerWidth - width - 12))}px`;
    el.style.top = `${below + height < innerHeight - 8 ? below : Math.max(8, card.box.top - height - 10)}px`;
    el.style.visibility = "visible";
  }, [card]);
  return card && <div class="peek" ref={ref} aria-hidden="true">{card.title && <h3 class="h3">{card.title}</h3>}<p>{card.text}</p></div>;
}
