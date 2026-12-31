import { useEffect, useState } from "preact/hooks";
import { get, isOffline, onOffline } from "./api";
import { device, onDevice, type Device } from "./device";
import type { Catalogue, Service } from "./types";

/** Something every page shares. It's read again when someone comes back to the page, and once a minute while they look. */
class Shared<T> {
  value: T | null = null;
  failed = false;
  private listeners = new Set<() => void>();
  private loading: Promise<void> | null = null;
  constructor(private path: string) {}

  load(): Promise<void> {
    return this.loading ??= get<T>(this.path).then((v) => {
      this.failed = false;
      if (JSON.stringify(v) !== JSON.stringify(this.value)) this.value = v;
    }, () => { this.failed = true; }).finally(() => { this.loading = null; for (const l of this.listeners) l(); });
  }
  use(): T | null {
    const [, draw] = useState(0);
    useEffect(() => {
      const l = (): void => draw((n) => n + 1);
      this.listeners.add(l);
      l();
      return () => void this.listeners.delete(l);
    }, []);
    return this.value;
  }
}
export const catalogue = new Shared<Catalogue>("/api/catalogue");
const serviceList = new Shared<{ services: Service[]; problems: string[]; gone: string[] }>("/api/services");

export function start(): void {
  const load = (): void => { if (!document.hidden) { void catalogue.load(); void serviceList.load(); } };
  load();
  setInterval(load, 60_000);
  document.addEventListener("visibilitychange", load);
  addEventListener("online", load);
}
export const useCatalogue = (): Catalogue | null => catalogue.use();
export const useServices = (): Service[] | null => serviceList.use()?.services ?? null;
export const useServiceProblems = (): string[] => serviceList.use()?.problems ?? [];
export const useGone = (): string[] => serviceList.use()?.gone ?? [];

export function useDevice(): Device {
  const [value, set] = useState(device);
  useEffect(() => { set(device()); return onDevice(() => set(device())); }, []);
  return value;
}
export function useOffline(): boolean {
  const [value, set] = useState(isOffline);
  useEffect(() => { set(isOffline()); return onOffline(() => set(isOffline())); }, []);
  return value;
}

export type Loaded<T> = { value: T | null; error: string | null; reload: () => void };
/** One page's own data. An answer for an address that was left behind is dropped. */
export function useLoad<T>(path: string | null, every?: number): Loaded<T> {
  const [state, set] = useState<{ path: string | null; value: T | null; error: string | null }>({ path: null, value: null, error: null });
  const [round, again] = useState(0);
  useEffect(() => {
    if (!path) return;
    const stop = new AbortController();
    get<T>(path, stop.signal).then(
      (value) => set({ path, value, error: null }),
      (error: unknown) => { if (!stop.signal.aborted) set((old) => ({ path, value: old.path === path ? old.value : null, error: (error as Error).message })); },
    );
    return () => stop.abort();
  }, [path, round]);
  useEffect(() => {
    if (!every) return;
    const timer = setInterval(() => { if (!document.hidden) again((n) => n + 1); }, every);
    return () => clearInterval(timer);
  }, [every]);
  return { value: state.path === path ? state.value : null, error: state.path === path ? state.error : null, reload: () => again((n) => n + 1) };
}
