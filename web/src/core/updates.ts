/**
 * Moves the page to a new app version when nothing would be lost: no dialog open, no field being edited, no
 * unsaved text, and either the page is in the background, idle, or someone just navigated.
 */
let ready: ServiceWorker | null = null;
let lastInput = Date.now();
const listeners = new Set<() => void>();

export const updateReady = (): boolean => ready !== null;
export function onUpdate(listener: () => void): () => void {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

function busy(): boolean {
  const field = document.activeElement?.matches("input:not([type=checkbox], [type=radio]), textarea, select") ?? false;
  return field || document.querySelector("dialog[open], [data-unsaved]") !== null;
}

export function applyUpdate(): void { ready?.postMessage("activate"); }
export function applyIfSafe(): void { if (ready && !busy()) applyUpdate(); }

export function register(): void {
  if (!("serviceWorker" in navigator) || !import.meta.env.PROD) return;
  let hadController = navigator.serviceWorker.controller !== null;
  let reloading = false;
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    // The first controller belongs to this same version. Every later one is an update.
    if (!hadController) { hadController = true; return; }
    if (reloading) return;
    reloading = true;
    location.reload();
  });
  for (const type of ["pointerdown", "keydown"]) addEventListener(type, () => { lastInput = Date.now(); }, { passive: true });
  document.addEventListener("visibilitychange", () => { if (document.hidden) applyIfSafe(); });
  setInterval(() => { if (Date.now() - lastInput > 60_000) applyIfSafe(); }, 10_000);

  void navigator.serviceWorker.register("/sw.js", { updateViaCache: "none" }).then((registration: ServiceWorkerRegistration | undefined) => {
    if (!registration) return; // Some privacy modes accept the call and register nothing.
    const found = (worker: ServiceWorker | null): void => {
      if (!worker || !navigator.serviceWorker.controller) return;
      const check = (): void => {
        if (worker.state !== "installed") return;
        ready = worker;
        for (const l of listeners) l();
        if (document.hidden) applyIfSafe();
      };
      worker.addEventListener("statechange", check);
      check();
    };
    found(registration.waiting);
    registration.addEventListener("updatefound", () => found(registration.installing));
    const poll = (): void => void registration.update().catch(() => undefined);
    setInterval(poll, 15 * 60_000);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) poll(); });
  }).catch((error: unknown) => console.warn("Offline use is unavailable:", error));
}
