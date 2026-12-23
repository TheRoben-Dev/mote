import { useEffect, useState } from "preact/hooks";
import { get } from "./api";
import type { DocHit, Hit, LibraryResults } from "./types";

/** Full-text results, a page at a time. What was found stays here, so going back to a search shows it at once. */
export interface Found<T> { total: number; results: T[]; best: LibraryResults["best"]; close: LibraryResults["close"]; ms: number; pages: number }
export interface Search<T> { value: Found<T> | null; pending: boolean; slow: boolean; error: string | null; retry: () => void }

const kept = new Map<string, Found<unknown>>();
const asking = new Map<string, { promise: Promise<Found<unknown>>; stop: AbortController; readers: number }>();
const SIZE = { docs: 20, library: 10 };

function ask<T>(group: string, query: string, pages: number): Promise<Found<T>> {
  const key = `${group}|${query}`;
  const running = asking.get(`${key}|${pages}`);
  if (running) { running.readers++; return running.promise as Promise<Found<T>>; }
  const stop = new AbortController();
  const read = async (): Promise<Found<T>> => {
    let have = kept.get(key) as Found<T> | undefined;
    while (!have || have.pages < pages) {
      const offset = (have?.pages ?? 0) * (group === "docs" ? SIZE.docs : SIZE.library);
      const page = await get<Partial<LibraryResults> & { total: number; results: T[] }>(
        `/api/search/${group}?q=${encodeURIComponent(query)}&offset=${offset}`, stop.signal);
      have = {
        total: page.total, results: [...(have?.results ?? []), ...page.results], best: have?.best ?? page.best ?? null, close: page.close ?? [],
        ms: page.ms ?? 0, pages: (have?.pages ?? 0) + 1,
      };
      if (!page.results.length) have.pages = Math.max(have.pages, pages);
    }
    kept.delete(key);
    kept.set(key, have);
    while (kept.size > 40) kept.delete(kept.keys().next().value!);
    return have;
  };
  const promise = read().finally(() => asking.delete(`${key}|${pages}`));
  asking.set(`${key}|${pages}`, { promise, stop, readers: 1 });
  return promise;
}
/** Stops the request once nobody waits for it, so an outdated query doesn't keep the disk busy. */
function leave(group: string, query: string, pages: number): void {
  const running = asking.get(`${group}|${query}|${pages}`);
  if (running && --running.readers <= 0) running.stop.abort();
}

/** Asks ahead while someone is still in the search box. */
export function prepare(group: string, query: string): () => void {
  if (kept.has(`${group}|${query}`)) return () => undefined;
  ask(group, query, 1).catch(() => undefined);
  return () => leave(group, query, 1);
}

function useSearch<T>(group: string | null, query: string, pages: number): Search<T> {
  const key = group && query ? `${group}|${query}` : null;
  const [state, set] = useState<{ key: string | null; error: string | null; slow: boolean }>({ key: null, error: null, slow: false });
  const [round, again] = useState(0);
  const value = key ? (kept.get(key) as Found<T> | undefined) ?? null : null;
  const complete = value !== null && value.pages >= pages;
  useEffect(() => {
    if (!group || !query || complete) return;
    let here = true;
    const late = setTimeout(() => { if (here) set({ key, error: null, slow: true }); }, 2500);
    set({ key, error: null, slow: false });
    ask<T>(group, query, pages).then(
      () => { if (here) set({ key, error: null, slow: false }); },
      (error: Error) => { if (here && error.name !== "AbortError") set({ key, error: error.message, slow: false }); },
    ).finally(() => clearTimeout(late));
    return () => { here = false; clearTimeout(late); leave(group, query, pages); };
  }, [key, pages, round]);
  const mine = state.key === key;
  const error = mine ? state.error : null;
  return { value, pending: key !== null && !complete && !error, slow: mine && state.slow && !complete, error, retry: () => again((n) => n + 1) };
}
export const useDocs = (query: string, pages: number): Search<DocHit> => useSearch("docs", query, pages);
export const useLibrary = (id: string | null, query: string, pages: number): Search<Hit> => useSearch(id, query, pages);
