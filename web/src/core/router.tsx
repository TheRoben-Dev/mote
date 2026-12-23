import type { ComponentChildren, JSX } from "preact";
import { useEffect, useState } from "preact/hooks";

/** Kept in each history entry, so going back returns to the same place on the page. */
export interface Entry {
  key: string;
  /** The search this page was opened from, and how many steps back it is. */
  search?: { url: string; steps: number } | undefined;
}
interface Spot { y: number; focus: string | null }

const listeners = new Set<() => void>();
const spots = new Map<string, Spot>();
/** This visit came from Back or Forward, so the page keeps the place it had. */
let returned = false;
export const cameBack = (): boolean => returned;
let stopRestoring = (): void => undefined;
history.scrollRestoration = "manual";
const newKey = (): string => crypto.randomUUID?.() ?? String(Math.random());
const known = history.state !== null;
// Every visit needs its own name, or two visits from outside would share one place on the page.
if (!known) history.replaceState({ key: newKey() } satisfies Entry, "");

export const entry = (): Entry => (history.state as Entry | null) ?? { key: "first" };
const here = (): string => location.pathname + location.search;

/** An element that can be found again after the page has been drawn from scratch. */
function name(el: Element | null): string | null {
  if (!el || el === document.body) return null;
  if (el.id) return `#${CSS.escape(el.id)}`;
  const link = el.getAttribute("href");
  return link ? `main a[href="${CSS.escape(link)}"]` : null;
}
function remember(): void {
  spots.set(entry().key, { y: scrollY, focus: name(document.activeElement) });
  try { sessionStorage.setItem("mote.spots", JSON.stringify([...spots].slice(-60))); } catch { /* Only a lost scroll position. */ }
}
try {
  for (const [k, v] of JSON.parse(sessionStorage.getItem("mote.spots") ?? "[]") as [string, Spot][]) spots.set(k, v);
} catch { /* Starts empty. */ }
addEventListener("pagehide", remember);

/** The page may still be loading, so this keeps trying until it's tall enough, or until someone scrolls. */
function restore(spot: Spot): void {
  stopRestoring();
  const until = performance.now() + 4000;
  let running = true;
  stopRestoring = () => { running = false; };
  for (const type of ["wheel", "touchstart", "keydown", "pointerdown"]) addEventListener(type, stopRestoring, { once: true, passive: true });
  const attempt = (): void => {
    if (!running) return;
    const tall = document.documentElement.scrollHeight - innerHeight >= spot.y - 1;
    const target = spot.focus ? document.querySelector<HTMLElement>(spot.focus) : null;
    if (tall && (target || !spot.focus)) {
      target?.focus({ preventScroll: true });
      scrollTo({ top: spot.y, behavior: "instant" });
      running = false;
    } else if (performance.now() < until) requestAnimationFrame(attempt);
    else scrollTo({ top: spot.y, behavior: "instant" });
  };
  requestAnimationFrame(attempt);
}

const show = (): void => { for (const l of listeners) l(); };

export function navigate(to: string, replace = false): void {
  const before = here(), from = entry();
  const url = new URL(to, location.href);
  const moved = url.pathname !== location.pathname;
  if (!replace) remember();
  let search = from.search;
  if (replace) search = from.search;
  else if (location.pathname === "/search") search = { url: before, steps: 1 };
  else if (search) search = { ...search, steps: search.steps + 1 };
  if (url.pathname === "/search" || !/^\/(read|docs|app)\//.test(url.pathname)) search = undefined;
  history[replace ? "replaceState" : "pushState"]({ key: replace ? from.key : newKey(), search } satisfies Entry, "", to);
  stopRestoring();
  returned = false;
  show();
  if (replace) return;
  if (url.hash) { jump(url.hash); return; }
  scrollTo({ top: 0, behavior: "instant" });
  if (moved) landed = true;
}

/** True once after a move to another page, so the new page can take the focus. */
let landed = false;
export function takeLanding(): boolean { const was = landed; landed = false; return was; }

/** Goes to a heading, also when the page it's on is still loading. */
export function jump(hash: string): void {
  const id = decodeURIComponent(hash.slice(1));
  const until = performance.now() + 4000;
  const attempt = (): void => {
    const target = document.getElementById(id);
    if (target) { target.closest("details")?.setAttribute("open", ""); target.scrollIntoView(); }
    else if (performance.now() < until) requestAnimationFrame(attempt);
  };
  requestAnimationFrame(attempt);
}

let place = here();
addEventListener("popstate", () => {
  if (here() === place && !spots.has(entry().key)) return; // A plain #link inside the page. The browser has moved already.
  place = here();
  returned = true;
  show();
  const spot = spots.get(entry().key);
  if (spot) restore(spot);
});
listeners.add(() => { place = here(); });
if (known && spots.has(entry().key)) returned = true;
if (returned) restore(spots.get(entry().key)!);
else if (location.hash) jump(location.hash);

export function useAddress(): URL {
  const [value, set] = useState(() => new URL(location.href));
  useEffect(() => {
    const update = (): void => set(new URL(location.href));
    listeners.add(update);
    update();
    return () => void listeners.delete(update);
  }, []);
  return value;
}

/** True if the browser should handle the click itself. */
export const native = (e: MouseEvent): boolean => e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey;

export function A({ to, children, ...rest }: { to: string; children: ComponentChildren } & Omit<JSX.IntrinsicElements["a"], "href" | "onClick" | "role">): JSX.Element {
  return <a href={to} {...rest} onClick={(e) => { if (!native(e)) { e.preventDefault(); navigate(to); } }}>{children}</a>;
}
