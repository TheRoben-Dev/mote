import { describe, expect, it } from "vitest";
import { next } from "../src/core/arrows";
import { DEVICES, guess, offer, runsOn } from "../src/core/device";
import { edition, size, time } from "../src/core/format";
import { address, close, findApps, findServices } from "../src/core/match";
import type { App, AppFile, Service } from "../src/core/types";

const file = (platform: string, extra = false): AppFile => ({ name: `x-${platform}`, size: 1e6, platform, arch: null, label: platform, needs: null, extra, mirrored: true, sha256: "0", proof: null, url: "/x", github: null });
const app = (name: string, platforms: string[] = [], more: Partial<App> = {}): App => ({
  id: name.toLowerCase().replaceAll(" ", "-"), name, tagline: "", category: "media", kind: "app", status: "active", updates: "self", featured: null, parent: null, service: null, aliases: [],
  icon: null, version: "1.0.0", date: "2026-12-01", test: false, headline: "", source: "", private: false, install: null, steam: false,
  lines: [{ label: null, version: "1.0.0", date: "2026-12-01", test: false, headline: "", files: platforms.map((p) => file(p)) }], ...more,
});
const service = (id: string, more: Partial<Service> = {}): Service => ({ id, name: id, open: "http://x", group: "mine", text: "", checked: true, app: null, state: "up", at: null, since: null, why: null, ms: null, icon: null, ...more });
const on = (id: string) => DEVICES.find((d) => d.id === id)!;

describe("finding apps", () => {
  const apps = [app("Lightcone"), app("Lightcone Server"), app("Savefile", [], { aliases: ["Cnema"] }), app("Luma Modman"), app("Scanline", [], { tagline: "A home for emulators", aliases: ["Eden Deck"] })];
  const names = (q: string): string[] => findApps(apps, q, { media: "Media" }).map((m) => m.item.name);
  it("puts the exact name first", () => expect(names("lightcone")).toEqual(["Lightcone", "Lightcone Server"]));
  it("finds old names", () => { expect(names("cnema")).toEqual(["Savefile"]); expect(names("eden")).toEqual(["Scanline"]); });
  it("forgives spaces and one wrong letter", () => { expect(names("light cone")[0]).toBe("Lightcone"); expect(names("scnaline")).toEqual(["Scanline"]); expect(names("savefle")).toEqual(["Savefile"]); });
  it("looks in the description, by whole words", () => expect(names("emulators")).toEqual(["Scanline"]));
  it("finds nothing for an encyclopedia question", () => { expect(names("glacier")).toEqual([]); expect(names("  ")).toEqual([]); });
  it("only calls it exact when the name is really what was typed", () => { expect(findApps(apps, "line", {})[0]?.exact ?? false).toBe(false); expect(findApps(apps, "savef", {})[0]?.exact).toBe(true); });
  it("finds a website by its address too", () => {
    expect(findServices([service("RomM", { open: "https://retro.example.com/" })], "retro").map((m) => m.item.id)).toEqual(["RomM"]);
    expect(address(service("x", { open: "http://server.example:8650/" }))).toBe("server.example:8650");
  });
  it("finds services by name", () => expect(findServices([service("Plex"), service("Portainer")], "ple").map((m) => m.item.id)).toEqual(["Plex"]));
  it("knows a typo from another word", () => { expect(close("plex", "pelx")).toBe(true); expect(close("plex", "alex")).toBe(true); expect(close("plex", "alep")).toBe(false); });
});

describe("what the main button does", () => {
  it.each([["mac", "download"], ["windows", "download"], ["linux", "none"], ["phone", "none"]])("on a %s: %s", (d, kind) => expect(offer(app("A", ["macos", "windows"]), on(d), []).kind).toBe(kind));
  it("prefers a Linux app over a Decky plugin on a handheld, and takes the plugin if that's all there is", () => {
    const both = offer(app("A", ["decky", "linux"]), on("steamdeck"), []);
    expect(both.kind === "download" && both.file.platform).toBe("linux");
    expect(offer(app("B", ["decky"]), on("ally"), []).kind).toBe("download");
  });
  it("opens services, and says so when no address is set up", () => {
    const a = app("TrailNet", [], { kind: "service", service: "trailnet" });
    expect(offer(a, on("phone"), [service("trailnet")]).kind).toBe("open");
    expect(offer(a, on("phone"), [])).toEqual({ kind: "none", why: "service" });
  });
  it("tells apart what runs on servers, what isn't released and what doesn't fit", () => {
    expect(offer(app("Node", ["server"]), on("linux"), [])).toEqual({ kind: "none", why: "server" });
    expect(offer(app("Photon", [], { status: "in-development" }), on("linux"), [])).toEqual({ kind: "none", why: "development" });
    expect(offer(app("Mac thing", ["macos"]), on("linux"), [])).toEqual({ kind: "none", why: "unsupported" });
  });
  it("sends a TV to the instructions", () => expect(offer(app("TV", ["tizen"]), on("tv"), []).kind).toBe("sideload"));
  it("lists platforms in a fixed order", () => expect(runsOn(app("A", ["linux", "macos"]), { linux: "Linux", macos: "Mac" })).toEqual(["Mac", "Linux"]));
});

it.each([
  ["Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Safari", false, "mac"], ["Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Safari", true, "phone"],
  ["Mozilla/5.0 (Windows NT 10.0; Win64; x64)", false, "windows"], ["Mozilla/5.0 (X11; Linux x86_64)", false, "linux"], ["Mozilla/5.0 (Linux; Android 15; Pixel)", true, "phone"],
  ["Mozilla/5.0 (SMART-TV; LINUX; Tizen 8.0)", false, "tv"], ["Mozilla/5.0 (Linux; Android 12; BRAVIA 4K)", false, "tv"],
])("guesses the device from %s", (agent, touch, id) => expect(guess(agent, touch)).toBe(id));

it("writes sizes, times and editions", () => {
  expect([size(999), size(34_960_000), size(119_800_000), size(5_608_884_639)]).toEqual(["999\u00a0B", "35.0\u00a0MB", "120\u00a0MB", "5.6\u00a0GB"]);
  expect(edition("2026-06")).toBe("June 2026");
  const now = new Date(2026, 11, 23, 20, 0);
  expect(time(new Date(2026, 11, 23, 18, 4).toISOString(), now)).toBe("18:04");
  expect(time(new Date(2026, 11, 22, 18, 4).toISOString(), now)).toBe("22 Dec 18:04");
});

it("moves the focus to what is really next", () => {
  const at = (x: number, y: number): DOMRect => ({ left: x, top: y, right: x + 10, bottom: y + 10 }) as DOMRect;
  expect(next(at(0, 0), at(0, 40), "ArrowDown")).toBe(30);
  expect(next(at(0, 40), at(0, 0), "ArrowDown")).toBeNull();
  expect(next(at(0, 0), at(50, 0), "ArrowRight")).toBe(40);
  expect(next(at(0, 0), at(50, 40), "ArrowRight")).toBeNull();
});
