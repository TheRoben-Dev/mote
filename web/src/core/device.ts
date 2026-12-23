import type { App, AppFile, Line, Service } from "./types";

export type DeviceId = "mac" | "windows" | "linux" | "steamdeck" | "ally" | "phone" | "tv";
export interface Device { id: DeviceId; name: string; /** In a sentence: "this phone". */ word: string; about: string; platforms: string[]; button: string }

/** What each device can use, best first. */
export const DEVICES: Device[] = [
  { id: "mac", name: "Mac", word: "Mac", about: "macOS", platforms: ["macos"], button: "for Mac" },
  { id: "windows", name: "Windows PC", word: "Windows PC", about: "Windows", platforms: ["windows"], button: "for Windows" },
  { id: "linux", name: "Linux PC", word: "Linux PC", about: "Ryoku, Arch, Ubuntu, Fedora", platforms: ["linux"], button: "for Linux" },
  { id: "steamdeck", name: "Steam Deck", word: "Steam Deck", about: "SteamOS", platforms: ["linux", "decky"], button: "for Steam Deck" },
  { id: "ally", name: "ROG Ally", word: "ROG Ally", about: "Bazzite", platforms: ["linux", "decky"], button: "for ROG Ally" },
  { id: "phone", name: "Phone", word: "phone", about: "iPhone, Android", platforms: [], button: "" },
  { id: "tv", name: "TV", word: "TV", about: "Samsung TV, Android TV", platforms: ["tizen", "androidtv"], button: "for TV" },
];

/** A browser can't tell SteamOS, Bazzite and Arch apart, or Apple silicon from Intel, so this is only the first guess. */
export function guess(agent: string, touch: boolean): DeviceId {
  if (/Tizen|SMART-TV|SmartTV|Android TV|GoogleTV|BRAVIA|AFT[A-Z]/i.test(agent)) return "tv";
  if (/iPhone|iPad|Android/i.test(agent) || (/Macintosh/.test(agent) && touch)) return "phone";
  if (/Windows/.test(agent)) return "windows";
  if (/Macintosh|Mac OS X/.test(agent)) return "mac";
  return "linux";
}

const KEY = "mote.device";
const listeners = new Set<() => void>();
let chosen: DeviceId | null = null;
export function deviceId(): DeviceId {
  if (chosen) return chosen;
  let saved: string | null = null;
  try { saved = localStorage.getItem(KEY); } catch { /* Guessed each time. */ }
  return chosen = DEVICES.find((d) => d.id === saved)?.id ?? guess(navigator.userAgent, navigator.maxTouchPoints > 1);
}
export const device = (): Device => DEVICES.find((d) => d.id === deviceId())!;
export function chooseDevice(id: DeviceId): void {
  chosen = id;
  try { localStorage.setItem(KEY, id); } catch { /* Kept until the page closes. */ }
  for (const l of listeners) l();
}
export function onDevice(l: () => void): () => void { listeners.add(l); return () => void listeners.delete(l); }

export interface Got { version: string; at: string }
/** What was last downloaded with this browser. It says nothing about what is installed. */
export function lastDownload(app: string): Got | null {
  try { return (JSON.parse(localStorage.getItem("mote.got") ?? "{}") as Record<string, Got>)[app] ?? null; } catch { return null; }
}
export function downloaded(app: string, version: string): void {
  try {
    const all = JSON.parse(localStorage.getItem("mote.got") ?? "{}") as Record<string, Got>;
    localStorage.setItem("mote.got", JSON.stringify({ ...all, [app]: { version, at: new Date().toISOString() } }));
  } catch { /* It's only a note. */ }
}

/** The one thing an app's main button does on a device. */
export type Offer =
  | { kind: "open"; service: Service }
  | { kind: "download"; file: AppFile; line: Line }
  | { kind: "sideload"; file: AppFile; line: Line }
  | { kind: "none"; why: "service" | "development" | "server" | "unsupported" | "empty" };

const OWN_DEVICES = ["macos", "windows", "linux", "tizen", "androidtv", "decky"];
export function offer(app: App, on: Device, services: Service[]): Offer {
  if (app.kind === "service") {
    const service = services.find((s) => s.id === app.service || s.app === app.id);
    return service ? { kind: "open", service } : { kind: "none", why: "service" };
  }
  const files = app.lines.flatMap((line) => line.files.filter((f) => !f.extra).map((file) => ({ file, line })));
  if (!files.length) return { kind: "none", why: app.status === "in-development" ? "development" : "empty" };
  for (const platform of on.platforms) {
    const found = files.find((f) => f.file.platform === platform);
    if (found) return { kind: on.id === "tv" ? "sideload" : "download", ...found };
  }
  if (files.every((f) => !OWN_DEVICES.includes(f.file.platform))) return { kind: "none", why: "server" };
  return { kind: "none", why: "unsupported" };
}
export const works = (app: App, on: Device, services: Service[]): boolean => offer(app, on, services).kind !== "none";

/** "Mac, Windows and Linux" */
export function runsOn(app: App, platforms: Record<string, string>): string[] {
  const own = new Set(app.lines.flatMap((l) => l.files.filter((f) => !f.extra).map((f) => f.platform)));
  return Object.keys(PLATFORM_ORDER).filter((p) => own.has(p)).map((p) => platforms[p] ?? p);
}
const PLATFORM_ORDER = { macos: 0, windows: 1, linux: 2, decky: 3, tizen: 4, androidtv: 5, server: 6 };
