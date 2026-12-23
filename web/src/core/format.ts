export function size(bytes: number): string {
  const units = ["B", "KB", "MB", "GB", "TB"];
  let value = bytes, unit = 0;
  while (value >= 999.5 && unit < units.length - 1) { value /= 1000; unit++; }
  return `${unit === 0 || value >= 99.95 ? Math.round(value) : value.toFixed(1)}\u00a0${units[unit]}`;
}

export function day(iso: string, now = new Date()): string {
  const date = new Date(iso);
  const year = date.getFullYear() === now.getFullYear() ? {} : { year: "numeric" as const };
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short", ...year });
}

/** "18:04" today, "22 Dec 18:04" on other days. */
export function time(iso: string, now = new Date()): string {
  const date = new Date(iso);
  const clock = date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
  return date.toDateString() === now.toDateString() ? clock : `${day(iso, now)} ${clock}`;
}

/** "2026-06" as "June 2026". */
export function edition(value: string): string {
  const [year, month] = value.split("-").map(Number);
  return new Date(year ?? 0, (month ?? 1) - 1, 1).toLocaleDateString("en-GB", { month: "long", year: "numeric" });
}

export const count = (n: number): string => n.toLocaleString("en-US");
export const list = (words: string[]): string => new Intl.ListFormat("en-GB").format(words);
