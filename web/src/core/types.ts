/** What the server sends. The names match server/mote/catalogue.py, services.py, library.py and app.py. */

export interface AppFile {
  name: string; size: number; platform: string; arch: string | null; label: string; needs: string | null; extra: boolean;
  mirrored: boolean; sha256: string | null; proof: string | null; url: string | null; github: string | null;
}
export interface Line {
  label: string | null; version: string | null; date: string | null; test: boolean; files: AppFile[]; headline: string;
}
export interface App {
  id: string; name: string; tagline: string; category: string; kind: "app" | "service"; status: "active" | "pre-alpha" | "in-development" | "archived";
  updates: "self" | "hub" | "manual"; featured: number | null; parent: string | null; service: string | null; aliases: string[]; icon: string | null;
  lines: Line[]; version: string | null; date: string | null; test: boolean; headline: string; source: string; private: boolean;
  install: string | null; steam: boolean;
}
export interface Catalogue {
  apps: App[]; categories: Record<string, string>; platforms: Record<string, string>; syncedAt: string | null; appVersion: string;
  libraries: { id: string; name: string }[];
}
export interface Release {
  version: string; line: string | null; date: string; test: boolean; url: string | null; notes: string; headline: string; files: AppFile[]; current: boolean;
}
export interface Note { title: string; text?: string; command?: string; steps?: string[]; link?: { text: string; url: string } }
export interface AppPage {
  id: string; about: string | null; screenshots: { src: string; thumb: string; alt: string; width: number; height: number }[];
  notes: Record<string, Note>; history: Release[]; docs: string[];
}
export interface Service {
  id: string; name: string; open: string; group: "mine" | "other"; text: string; checked: boolean; app: string | null;
  state: "up" | "down" | "unknown"; at: string | null; since: string | null; why: string | null; ms: number | null; icon: string | null;
}
export interface Update { app: string; version: string; line: string | null; date: string; test: boolean; headline: string }
export interface Title { title: string; path: string; library: string; name?: string }
export interface Hit { library: string; title: string; path: string; excerpt: string }
export interface LibraryResults {
  total: number; results: Hit[]; best: { library: string; title: string; path: string; lead: string } | null; close: Title[]; ms: number;
}
export interface DocHit { title: string; heading: string; app: string; path: string; part: number; excerpt: string }
export interface Section { id: string; title: string; level: number }
export interface Article {
  library: string; path: string; edition: string | null; source: string; license: { name: string; url: string }; live: string;
  title: string; lead: string; html: string; toc: Section[]; references: string;
}
export interface Preview { library: string; path: string; title: string; paragraphs: string[]; sections: string[] }
export interface Doc { title: string; html: string; toc: Section[]; app: string; source: string }
export interface Disk { free: number; total: number }
export interface LibraryState {
  id: string; name: string; title: string; state: "off" | "missing" | "no_folder" | "ready" | "offline" | "slow"; edition: string | null; size: number | null;
  download: { edition: string; have: number; size: number; verifying?: boolean } | null; offer: { edition: string; size: number } | null;
  problem: string | null; checkedAt: string | null; wanted: boolean;
}
export interface Settings {
  sync: { syncedAt?: string; checkedAt?: string; problems?: string[]; mirrorProblems?: string[]; pending: boolean; minutes: number; worker: boolean };
  mirror: { folder: string | null; used: number; files: number; limit: number; versions: number; keepFree: number; disk: Disk | null };
  docker: { root: string; used: number; free: number } | null;
  store: { installed: string; auto: boolean; pending: string[]; available?: string; lastCheck?: string; lastError?: string; updatedAt?: string };
  suggestions: { key: string; title: string; text: string; url: string; released: boolean; draft: string }[];
  manifestProblems: string[]; token: boolean; user: string | null; libraries: LibraryState[];
  library: { folder: string | null; available: boolean; disk: Disk | null; limit: number; keepFree: number };
}
