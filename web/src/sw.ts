// Offline support. Each version of Mote has its own cache with every file it needs, so a page never mixes files from two versions.
// What the server last said about apps is kept separately, and is only used when the server can't be reached.
declare const __FILES__: string[];
declare const __BUILD__: string;

const sw = globalThis as unknown as ServiceWorkerGlobalScope;
const APP = `mote-app-${__BUILD__}`;
const DATA = "mote-data-v1";
const PICTURES = "mote-pictures-v1";
const SAVED = /^\/api\/(catalogue|updates|apps\/[a-z0-9-]+)$/;
const MAX_PICTURES = 250;

sw.addEventListener("install", (event) => {
  event.waitUntil(caches.open(APP).then((cache) => cache.addAll(__FILES__.map((f) => new Request(f, { cache: "reload" })))));
});

sw.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const keep = new Set([APP, DATA, PICTURES]);
    for (const name of await caches.keys()) if (!keep.has(name)) await caches.delete(name);
    await sw.clients.claim();
  })());
});

// The page decides when it is safe to switch.
sw.addEventListener("message", (event) => { if (event.data === "activate") void sw.skipWaiting(); });

/** The server's answer, or the last one it gave, marked so the page can say that it's offline. */
async function fresh(request: Request): Promise<Response> {
  const cache = await caches.open(DATA);
  try {
    const response = await fetch(request);
    if (response.ok) await cache.put(request.url, response.clone());
    return response;
  } catch (error) {
    const saved = await cache.match(request.url);
    if (!saved) throw error;
    const headers = new Headers(saved.headers);
    headers.set("x-mote-saved", "1");
    return new Response(saved.body, { status: 200, headers });
  }
}

/** Pictures are named after their contents, so a saved one is always right. */
async function permanent(request: Request): Promise<Response> {
  const cache = await caches.open(PICTURES);
  const hit = await cache.match(request);
  if (hit) return hit;
  const response = await fetch(request);
  if (response.ok) {
    await cache.put(request, response.clone());
    const names = await cache.keys();
    for (const old of names.slice(0, Math.max(0, names.length - MAX_PICTURES))) await cache.delete(old);
  }
  return response;
}

sw.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== location.origin) return;
  if (SAVED.test(url.pathname)) { event.respondWith(fresh(event.request)); return; }
  if (/^\/(pictures|site-icons)\//.test(url.pathname)) { event.respondWith(permanent(event.request)); return; }
  // Downloads, scripts and everything else the server answers itself.
  if (/^\/(api|files|install|d)\/|^\/(health|login|login\/callback)$/.test(url.pathname)) return;
  const key = event.request.mode === "navigate" ? "/" : url.pathname;
  event.respondWith(caches.open(APP).then(async (c) => (await c.match(key)) ?? fetch(event.request)));
});
