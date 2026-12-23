import type { JSX } from "preact";
import { useEffect, useRef, useState } from "preact/hooks";
import { encodePath } from "../core/api";
import { count } from "../core/format";
import { address, findApps, findServices } from "../core/match";
import { Mote, setMote } from "../core/mote";
import { useDocs, useLibrary, type Search } from "../core/results";
import { A, navigate, useAddress } from "../core/router";
import { useCatalogue, useDevice, useLoad, useOffline, useServices } from "../core/store";
import type { App, DocHit, Hit, Preview, Service } from "../core/types";
import { Excerpt, Icon, MainButton, OpenLink, SiteIcon, Status, explain, meta, useTitle } from "../core/ui";

type Picked = { kind: "article"; library: string; path: string; title: string } | { kind: "doc"; hit: DocHit } | { kind: "app"; app: App } | null;
const read = (library: string, path: string): string => `/read/${library}/${encodePath(path)}`;
const docLink = (h: DocHit): string => `/docs/${h.app}/${encodePath(h.path)}${h.heading ? `?at=${encodeURIComponent(h.heading)}` : ""}`;

export function SearchPage(): JSX.Element | null {
  const url = useAddress(), shop = useCatalogue(), services = useServices(), on = useDevice(), offline = useOffline();
  const query = (url.searchParams.get("q") ?? "").trim(), filter = url.searchParams.get("in") ?? "all", pages = Math.max(1, Math.min(50, Number(url.searchParams.get("page")) || 1));
  useTitle(query ? `${query}, search` : "Search");
  const lib = shop?.libraries.find((l) => l.id === filter) ?? shop?.libraries[0] ?? null;
  const docs = useDocs(query, filter === "docs" ? pages : 1);
  const library = useLibrary(lib?.id ?? null, query, filter === "all" || filter === lib?.id ? pages : 1);
  const apps = shop ? findApps(shop.apps, query, shop.categories) : [];
  const known = new Set(apps.map((a) => a.item.id));
  const found = findServices(services ?? [], query), extra = found.filter((s) => !s.item.app || !known.has(s.item.app));
  const [picked, pick] = useState<Picked>(null);

  // An app or a service with this name comes first. If there's none, an article with exactly this title does.
  const best = apps[0]?.exact ? { app: apps[0].item } : extra[0]?.exact ? { service: extra[0].item } : null;
  const title = library.value?.best ?? null, bestTitle = best ? null : title;
  // While the library may still name the best result, whatever comes under it waits a moment, so nothing jumps.
  const [patient, setPatient] = useState(true);
  useEffect(() => { setPatient(true); const t = setTimeout(() => setPatient(false), 1200); return () => clearTimeout(t); }, [query]);
  const held = !best && library.pending && !library.value && patient && filter === "all";

  const local = apps.length + found.length, total = local + (docs.value?.total ?? 0) + (library.value?.total ?? 0);
  const pending = query !== "" && (library.pending || docs.pending);
  // Mote follows what is happening. Results that arrive at once skip Searching.
  useEffect(() => {
    if (!query) { setMote("idle"); return; }
    if (pending) { const t = setTimeout(() => setMote("search"), 140); return () => clearTimeout(t); }
    setMote(total > 0 ? "found" : offline || library.error === "offline" || library.error === "library_offline" ? "offline" : "none");
    return undefined;
  }, [query, pending, total > 0, library.error, offline]);
  useEffect(() => () => setMote("idle"), []);
  useEffect(() => { pick(null); }, [query, filter]);
  if (!shop) return null;

  const go = (changes: Record<string, string | null>): void => {
    const q = new URLSearchParams(url.search);
    for (const [k, v] of Object.entries(changes)) { if (v === null) q.delete(k); else q.set(k, v); }
    navigate(`/search?${q}`, true);
  };
  const groups: [string, string, number | null][] = [
    ["all", "All", pending ? null : total], ["apps", "Apps", apps.length], ["websites", "Websites", found.length], ["docs", "My docs", docs.value?.total ?? null],
    ...(lib ? [[lib.id, lib.name, library.value?.total ?? null] as [string, string, number | null]] : []),
  ];
  const show = (g: string): boolean => filter === "all" || filter === g;
  const appHits = filter === "apps" ? apps : apps.filter((a) => a.item !== best?.app).slice(0, 3);
  const serviceHits = filter === "websites" ? found : extra.filter((s) => s.item !== best?.service).slice(0, 2);
  const docHits = filter === "docs" ? docs.value?.results ?? [] : (docs.value?.results ?? []).slice(0, 3);
  const articles = (library.value?.results ?? []).filter((r) => !(filter === "all" && bestTitle && r.path === bestTitle.path));
  const nothing = query !== "" && !pending && total === 0 && !library.error;
  const more = filter === "docs" ? (docs.value?.results.length ?? 0) < (docs.value?.total ?? 0) : show(lib?.id ?? "") && (library.value?.results.length ?? 0) < (library.value?.total ?? 0);
  const first: Picked = bestTitle ? { kind: "article", ...bestTitle } : best && "app" in best && best.app ? { kind: "app", app: best.app }
    : articles[0] && docHits.length === 0 ? { kind: "article", ...articles[0] } : docHits[0] ? { kind: "doc", hit: docHits[0] } : null;

  if (!query) return <section class="alone"><h1 class="h1">Search everything</h1><p class="sub">Apps, websites, my docs{lib ? ` and ${lib.name}` : ""}. Press / from any page.</p></section>;
  if (nothing) return <Nothing query={query} close={library.value?.close ?? []} />;
  return (
    <>
      <h1 class="say">Results for {query}</h1>
      <div class="filters" role="group" aria-label="Filter results">
        {groups.filter(([id, , n]) => id === "all" || id === filter || n !== 0).map(([id, name, n]) => (
          <button key={id} type="button" aria-pressed={filter === id} onClick={() => go({ in: id === "all" ? null : id, page: null })}>{name}<span class={n === null ? "wait" : ""}>{n === null ? "" : count(n)}</span></button>
        ))}
      </div>
      <div class="sr">
        <div class="results" onKeyDown={move}>
          {filter === "all" && best && ("app" in best && best.app ? <BestApp app={best.app} /> : best.service && <BestService service={best.service} />)}
          {filter === "all" && bestTitle && (
            <section class="frame best article" aria-label="Best match">
              <h2 class="h1"><A to={read(bestTitle.library, bestTitle.path)} data-result onFocus={() => pick({ kind: "article", ...bestTitle })}>{bestTitle.title}</A></h2>
              <p class="opening">{bestTitle.lead}</p><p class="mono">{lib?.name}</p>
            </section>
          )}
          {held && <div class="best hold" />}
          {show("apps") && appHits.map(({ item: a }) => (
            <Result key={a.id} to={`/app/${a.id}`} title={a.name} from={meta(a, on, services ?? [])} pick={() => pick({ kind: "app", app: a })} icon={<Icon app={a} size={40} />}><p>{a.tagline}</p></Result>
          ))}
          {show("websites") && serviceHits.map(({ item: s }) => (
            <div class="res service" key={s.id}><SiteIcon service={s} size={40} /><div><h3 class="h3">{s.name}</h3><p class="mono">{address(s)}</p></div><Status service={s} /><a class="btn" href={s.open} target="_blank" rel="noopener" data-result aria-label={`Open ${s.name}, in a new tab`}>Open</a></div>
          ))}
          {show("docs") && !held && docHits.map((h) => (
            <Result key={`${h.app}/${h.path}`} to={docLink(h)} title={h.heading && !h.title.includes(h.heading) ? h.heading : h.title} from={`My docs, ${h.title}`} pick={() => pick({ kind: "doc", hit: h })}><Excerpt text={h.excerpt} /></Result>
          ))}
          {filter === "all" && !held && (docs.value?.total ?? 0) > docHits.length && <p class="group"><button class="more" type="button" onClick={() => go({ in: "docs" })}>All {count(docs.value!.total)} results in my docs</button></p>}
          {lib && show(lib.id) && articles.map((h) => (
            <Result key={h.path} to={read(h.library, h.path)} title={h.title} from={lib.name} pick={() => pick({ kind: "article", ...h })}><Excerpt text={h.excerpt} /></Result>
          ))}
          {lib && show(lib.id) && <LibraryNews name={lib.name} search={library} />}
          {filter === "docs" && docs.error && <p class="news">{explain(docs.error)}</p>}
          {!pending && filter !== "all" && !library.error && groups.find(([id]) => id === filter)?.[2] === 0 && <p class="news">No results here. <button class="more" type="button" onClick={() => go({ in: null })}>Search everything</button></p>}
          {more && !library.error && <button class="btn load" type="button" data-result disabled={pending} onClick={() => go({ page: String(pages + 1) })}>{pending ? "Loading" : "Load more"}</button>}
          {(library.value?.ms ?? 0) > 1500 && show(lib?.id ?? "") && <p class="mono">{lib?.name} took {(library.value!.ms / 1000).toFixed(1)} s.</p>}
        </div>
        <aside class="prev" aria-label="Preview">{!held && <Peek of={picked ?? first} />}</aside>
      </div>
    </>
  );
}

/** Up and down go through the results. Everything else is left to the general arrow keys. */
function move(e: KeyboardEvent & { currentTarget: HTMLElement }): void {
  if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
  const all = [...e.currentTarget.querySelectorAll<HTMLElement>("[data-result]:not([disabled])")], at = all.indexOf(document.activeElement as HTMLElement);
  if (at < 0) return;
  const next = all[at + (e.key === "ArrowDown" ? 1 : -1)];
  if (!next) return;
  e.preventDefault();
  next.focus({ preventScroll: true });
  (next.closest(".res, .best") ?? next).scrollIntoView({ block: "nearest", behavior: "instant" });
}

function Result({ to, title, from, pick, icon, children }: { to: string; title: string; from: string; pick: () => void; icon?: JSX.Element; children: JSX.Element }): JSX.Element {
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  return (
    <A to={to} class={`res${icon ? " with" : ""}`} data-result onFocus={pick} onPointerEnter={(e) => { if (e.pointerType === "mouse") timer.current = setTimeout(pick, 140); }} onPointerLeave={() => clearTimeout(timer.current)}>
      {icon}<div><h3 class="h3">{title}</h3>{children}<span class="mono">{from}</span></div>
    </A>
  );
}
function BestApp({ app }: { app: App }): JSX.Element {
  const on = useDevice(), services = useServices() ?? [];
  return (
    <section class="frame best" aria-label="Best match"><Icon app={app} size={88} />
      <div class="what"><h2 class="h1"><A to={`/app/${app.id}`} data-result>{app.name}</A></h2><p>{app.tagline}</p><p class="mono meta">{meta(app, on, services)}</p></div>
      <MainButton app={app} on={on} primary />
    </section>
  );
}
function BestService({ service }: { service: Service }): JSX.Element {
  return (
    <section class="frame best" aria-label="Best match">
      <SiteIcon service={service} size={72} /><div class="what"><h2 class="h1">{service.name}</h2>{service.text && <p>{service.text}</p>}<p class="mono meta">{address(service)}</p></div><Status service={service} /><OpenLink service={service} primary />
    </section>
  );
}

function LibraryNews({ name, search }: { name: string; search: Search<Hit> }): JSX.Element | null {
  if (search.error) return <div class="news" role="status"><p>{explain(search.error)}</p><p class="sub">Everything else still works. <button class="more" type="button" onClick={search.retry}>Try again</button></p></div>;
  if (!search.pending) return null;
  return <div class="news" role="status">{search.slow ? <><p>Still searching {name}.</p><p class="sub">The disk is slower than usual. This stops after 15 seconds.</p></> : <div class="lines" aria-hidden="true"><i /><i /><i /></div>}</div>;
}

function Peek({ of }: { of: Picked }): JSX.Element | null {
  const article = of?.kind === "article" ? of : null;
  const { value } = useLoad<Preview>(article ? `/api/library/${article.library}/article/${encodePath(article.path)}?preview=1` : null);
  // The old preview stays until the new one is here, so moving through the list doesn't flash.
  const last = useRef<Preview | null>(null);
  if (value) last.current = value;
  if (!of) return null;
  if (of.kind === "app") return <><h2 class="h1">{of.app.name}</h2><p class="text">{of.app.tagline}</p>{of.app.headline && <p class="text sub">Newest: {of.app.headline}</p>}<A class="btn" to={`/app/${of.app.id}`}>App page</A></>;
  if (of.kind === "doc") return <><h2 class="h1">{of.hit.title}</h2>{of.hit.heading && <p class="mono">{of.hit.heading}</p>}<div class="text"><Excerpt text={of.hit.excerpt} /></div><A class="btn" to={docLink(of.hit)}>Read</A></>;
  const page = value ?? last.current;
  if (!page) return null;
  return (
    <><h2 class="h1">{page.title}</h2><div class="text">{page.paragraphs.map((p) => <p key={p}>{p}</p>)}</div>
      {page.sections.length > 0 && <ul class="contents">{page.sections.map((s) => <li key={s}>{s}</li>)}</ul>}
      <A class="btn" to={read(page.library, page.path)}>Read article</A></>
  );
}

function Nothing({ query, close }: { query: string; close: { title: string; path: string; library: string }[] }): JSX.Element {
  return (
    <section class="alone">
      <Mote grid={45} />
      <h1 class="h1">No results</h1>
      <p class="sub">Nothing matches “{query}”.</p>
      {close.length > 0 && <><h2 class="mono">Close titles</h2><ul class="close" onKeyDown={move}>{close.map((t) => <li key={t.path}><A class="h3" to={read(t.library, t.path)} data-result>{t.title}</A></li>)}</ul></>}
    </section>
  );
}
