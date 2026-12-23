import type { App, Service } from "./types";

/** Search for apps and services. It runs here, on what is already loaded, so it answers at once and also offline. */
export interface Match<T> { item: T; score: number; /** The query is the name itself, or the start of it. */ exact: boolean }

const plain = (text: string): string => text.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, " ").trim();

function score(words: string[], query: string, names: string[], rest: string): number {
  let best = 0;
  for (const [i, raw] of names.entries()) {
    const name = plain(raw), joined = name.replaceAll(" ", ""), asked = query.replaceAll(" ", ""), old = i ? 2 : 0;
    if (name === query || joined === asked) best = Math.max(best, 100 - old);
    else if (name.startsWith(query) || joined.startsWith(asked)) best = Math.max(best, 80 - old - Math.min(10, name.length - query.length));
    else if (words.every((w) => name.split(" ").some((part) => part.startsWith(w)))) best = Math.max(best, 60 - old);
    else if (asked.length > 2 && joined.includes(asked)) best = Math.max(best, 45 - old);
    else if (asked.length > 4 && close(joined, asked)) best = Math.max(best, 40 - old);
  }
  if (best) return best;
  const text = plain(rest).split(" ");
  return words.every((w) => w.length > 2 && text.some((t) => t.startsWith(w))) ? 20 : 0;
}

/** One letter missing, extra, wrong or swapped. */
export function close(a: string, b: string): boolean {
  if (Math.abs(a.length - b.length) > 1) return false;
  let i = 0;
  while (i < a.length && a[i] === b[i]) i++;
  if (a.slice(i + 1) === b.slice(i + 1) || a.slice(i + 1) === b.slice(i) || a.slice(i) === b.slice(i + 1)) return true;
  return a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2);
}

function rank<T extends { name: string }>(items: T[], query: string, of: (item: T) => [string[], string]): Match<T>[] {
  const text = plain(query);
  if (!text) return [];
  const words = text.split(" ");
  return items.map((item) => { const s = score(words, text, ...of(item)); return { item, score: s, exact: s >= 70 }; })
    .filter((m) => m.score > 0).sort((a, b) => b.score - a.score || a.item.name.localeCompare(b.item.name));
}

export const findApps = (apps: App[], query: string, categories: Record<string, string>): Match<App>[] =>
  rank(apps, query, (a) => [[a.name, ...a.aliases], `${a.tagline} ${categories[a.category] ?? ""}`]);
/** A website's address the way people read it: without https:// and a slash at the end. */
export const address = (s: Service): string => s.open.replace(/^https?:\/\//, "").replace(/\/$/, "");
export const findServices = (services: Service[], query: string): Match<Service>[] => rank(services, query, (s) => [[s.name], `${s.text} ${address(s)}`]);
