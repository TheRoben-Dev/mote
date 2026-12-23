import type { JSX } from "preact";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "preact/hooks";
import { encodePath, get } from "./api";
import { count } from "./format";
import { findApps, findServices } from "./match";
import { Mote, keystroke, setAwake, setMote, moteState } from "./mote";
import { prepare } from "./results";
import { navigate, useAddress } from "./router";
import { useCatalogue, useServices } from "./store";
import type { Title } from "./types";
import { Icon, SiteIcon } from "./ui";

const TITLES = 5;
interface Option { id: string; open: () => void; row: JSX.Element }

/** The search box on every page. On the home page Mote stands above it instead of inside. On the results page it changes the results in place, and elsewhere it opens a short list. */
export function SearchBox({ still, mascot }: { still: boolean; mascot: boolean }): JSX.Element {
  const address = useAddress(), results = address.pathname === "/search", asked = results ? address.searchParams.get("q") ?? "" : "";
  const [text, setText] = useState(asked);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [titles, setTitles] = useState<{ for: string; list: Title[] }>({ for: "", list: [] });
  const input = useRef<HTMLInputElement>(null), box = useRef<HTMLDivElement>(null);
  const typed = useRef(false);
  const shop = useCatalogue(), services = useServices();
  const query = text.trim(), library = shop?.libraries[0];

  useEffect(() => { if (document.activeElement !== input.current || !typed.current) setText(asked); }, [address.href]);
  useEffect(() => { setOpen(false); }, [address.pathname]);

  // Anywhere: / or Ctrl/Cmd+K. Escape on the results page. Ready before the first frame, so an early key isn't lost.
  useLayoutEffect(() => {
    const keys = (e: KeyboardEvent): void => {
      const field = (e.target as HTMLElement).matches("input:not([type=checkbox]), textarea, select");
      const wanted = (e.key === "/" && !field && !e.ctrlKey && !e.metaKey && !e.altKey) || (e.key.toLowerCase() === "k" && (e.ctrlKey || e.metaKey));
      if (!wanted && !(e.key === "Escape" && location.pathname === "/search" && !field && !document.querySelector("dialog[open]"))) return;
      e.preventDefault();
      input.current?.focus();
      input.current?.select();
    };
    addEventListener("keydown", keys);
    return () => removeEventListener("keydown", keys);
  }, []);

  // Article titles, once there's a moment between two keys. An answer to an older text is dropped.
  useEffect(() => {
    if (!query || !library || results || !typed.current) return;
    const stop = new AbortController();
    const timer = setTimeout(() => {
      get<{ titles: Title[] }>(`/api/suggest?q=${encodeURIComponent(query)}`, stop.signal)
        .then((v) => setTitles({ for: query, list: v.titles.slice(0, TITLES) }), () => { if (!stop.signal.aborted) setTitles({ for: query, list: [] }); });
    }, 90);
    return () => { clearTimeout(timer); stop.abort(); };
  }, [query, library?.id, results]);

  // After a pause: the results page follows along, and other pages ask ahead so Enter is answered at once.
  useEffect(() => {
    if (!typed.current) return;
    if (results) {
      const timer = setTimeout(() => {
        if (query === asked) return;
        const next = new URL(location.href);
        next.search = query ? `?q=${encodeURIComponent(query)}` : "";
        navigate(next.pathname + next.search, true);
      }, 450);
      return () => clearTimeout(timer);
    }
    if (query.length < 3 || !library) return;
    let cancel = (): void => undefined;
    const timer = setTimeout(() => { cancel = prepare(library.id, query); }, 700);
    return () => { clearTimeout(timer); if (location.pathname !== "/search") cancel(); };
  }, [query, results, library?.id]);

  const options = useMemo<Option[]>(() => {
    if (!query || !shop) return [];
    const go = (to: string) => (): void => { typed.current = false; navigate(to); };
    const apps = findApps(shop.apps, query, shop.categories).slice(0, 4);
    const known = new Set(apps.map((a) => a.item.id));
    const list: Option[] = apps.map(({ item }) => ({
      id: `app-${item.id}`, open: go(`/app/${item.id}`), row: <><Icon app={item} size={32} /><span class="name">{item.name}</span><span class="mono">{item.version ?? "App"}</span></>,
    }));
    for (const { item } of findServices(services ?? [], query).filter((s) => !s.item.app || !known.has(s.item.app)).slice(0, 2)) {
      list.push({ id: `service-${item.id}`, open: () => { window.open(item.open, "_blank", "noopener"); setOpen(false); }, row: <><SiteIcon service={item} size={32} /><span class="name">{item.name}</span><span class="mono">Website, opens in a new tab</span></> });
    }
    return list;
  }, [query, shop, services]);
  const go = (): void => {
    if (!query) return;
    typed.current = false;
    setOpen(false);
    navigate(`/search?q=${encodeURIComponent(query)}`, results);
  };
  const found = titles.list.map((t): Option => ({
    id: `title-${t.path}`, open: () => { typed.current = false; navigate(`/read/${t.library}/${encodePath(t.path)}`); },
    row: <><span class="blank" /><span class="name serif">{t.title}</span><span class="mono">{t.name}</span></>,
  }));
  const all: Option[] = [...options, { id: "everything", open: go, row: <><span class="blank" /><span class="name">Search everything for “{query}”</span><kbd>Enter</kbd></> }, ...found];
  const shown = open && !results && query !== "" && shop !== null;
  useEffect(() => { setActive(-1); }, [query]);
  // What was picked with the arrows stays picked when article titles arrive, because they are added below it.
  const current = shown ? all[active] : undefined;

  const keys = (e: KeyboardEvent): void => {
    if (e.isComposing) return;
    if (e.key === "Enter") { e.preventDefault(); if (current) { setOpen(false); current.open(); } else go(); input.current?.blur(); if (results || !current) focusResult(); }
    else if (e.key === "Escape") { if (shown) setOpen(false); else if (text) { setText(""); typed.current = true; setMote("idle"); } else input.current?.blur(); }
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const step = e.key === "ArrowDown" ? 1 : -1;
      if (shown) setActive((n) => (n + 1 + step + all.length + 1) % (all.length + 1) - 1); // -1 is the box itself.
      else if (step === 1 && results) focusResult(true);
      else if (step === 1 && query) setOpen(true);
      else if (step === 1) document.querySelector<HTMLElement>("main a[href], main button")?.focus();
    }
  };
  return (
    <div class="searching" ref={box} role="search" onFocusOut={(e) => { if (!box.current?.contains(e.relatedTarget as Node | null)) { setOpen(false); setAwake(false); if (moteState() === "listen") setMote("idle"); } }}>
      <div class="bar" onClick={() => input.current?.focus()}>
        {mascot && <Mote grid={17} still={still} />}
        <input
          ref={input} type="text" inputMode="search" enterKeyHint="search" role="combobox" aria-label="Search everything" aria-expanded={shown} aria-controls="suggestions" aria-autocomplete="list"
          aria-activedescendant={current ? `o-${active}` : undefined} placeholder="Search everything" value={text} autoComplete="off" autoCapitalize="off" autoCorrect="off" spellcheck={false}
          onFocus={() => { setAwake(true); if (typed.current && query) setOpen(true); }}
          onInput={(e) => { typed.current = true; const v = e.currentTarget.value; setText(v); setOpen(true); if (v.trim()) keystroke(); else setMote("idle"); }}
          onKeyDown={keys}
        />
        {text === "" && <kbd aria-hidden="true">/</kbd>}
      </div>
      <ul class="drop" id="suggestions" role="listbox" aria-label="Suggestions" hidden={!shown} style={{ minHeight: library && query ? `calc(${(options.length + 1 + TITLES) * 3 + 0.5}rem + 2px)` : undefined }}>
        {shown && all.map((o, i) => (
          <li key={o.id} id={`o-${i}`} role="option" aria-selected={i === active} class={i === options.length ? "every" : undefined}
            onMouseDown={(e) => e.preventDefault()} onClick={() => { setOpen(false); input.current?.blur(); o.open(); }}>{o.row}</li>
        ))}
      </ul>
      <span class="say" role="status">{shown ? `${count(options.length)} apps and websites, ${count(found.length)} articles` : ""}</span>
    </div>
  );
}

/** Puts the focus on the first result, as soon as there is one. */
function focusResult(now = false): void {
  const until = performance.now() + (now ? 0 : 6000);
  const attempt = (): void => {
    const first = document.querySelector<HTMLElement>("[data-result]");
    const free = document.activeElement === document.body || now;
    if (first && location.pathname === "/search") { if (free) first.focus({ preventScroll: !now }); return; }
    if (free && performance.now() < until) setTimeout(attempt, 60);
  };
  setTimeout(attempt, now ? 0 : 60);
}
