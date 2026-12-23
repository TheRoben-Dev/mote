/** Talks to Mote's own server, and to nothing else. */

export class ApiError extends Error {
  constructor(readonly code: string, readonly status: number) { super(code); }
}

/** Set when an answer came from what the service worker had saved. */
let offline = false;
const listeners = new Set<() => void>();
export const isOffline = (): boolean => offline;
export function onOffline(listener: () => void): () => void {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}
function setOffline(value: boolean): void {
  if (value === offline) return;
  offline = value;
  for (const l of listeners) l();
}

export async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, { signal: signal ?? null, headers: { Accept: "application/json" } });
  } catch (error) {
    if (signal?.aborted) throw error;
    setOffline(true);
    throw new ApiError("offline", 0);
  }
  setOffline(response.headers.get("x-mote-saved") === "1");
  const value: unknown = await response.json().catch(() => null);
  if (!response.ok || value === null) throw new ApiError((value as { error?: string } | null)?.error ?? "failed", response.status);
  return value as T;
}

export async function post(path: string, body?: unknown): Promise<void> {
  const response = await fetch(path, {
    method: "POST", headers: { "X-Mote": "1", "Content-Type": "application/json" }, body: body === undefined ? null : JSON.stringify(body),
  }).catch(() => null);
  if (!response) throw new ApiError("offline", 0);
  if (!response.ok) throw new ApiError(((await response.json().catch(() => null)) as { error?: string } | null)?.error ?? "failed", response.status);
}

/** An article's path with its slashes, and everything else encoded: "AC/DC", "What Is Life?". */
export const encodePath = (path: string): string => path.split("/").map(encodeURIComponent).join("/");
