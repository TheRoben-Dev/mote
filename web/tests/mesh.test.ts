import { describe, expect, it } from "vitest";
import { Crystal, track, type Grid, type State } from "../src/core/mesh";

const STATES: State[] = ["idle", "listen", "search", "found", "none", "offline"];
const GRIDS: Grid[] = [45, 17];
/** Runs one state at 60 frames a second and hands over every frame. */
function play(grid: Grid, state: State, seconds: number, see: (f: ReturnType<Crystal["frame"]>, t: number, c: Crystal) => void): void {
  const c = new Crystal(grid);
  c.state = state;
  for (let i = 0; i < seconds * 60; i++) { const t = i / 60; c.key = Math.floor(t / 0.35) * 0.35; c.step(t, 1 / 60); see(c.frame(t), t, c); }
}

describe.each(GRIDS)("the %i grid", (grid) => {
  it.each(STATES)("draws %s as brightness between 0 and 1, clear of the edge", (state) => {
    play(grid, state, 12, ({ light, eye }) => {
      for (let i = 0; i < light.length; i++) {
        expect(light[i]! >= 0 && light[i]! <= 1 && eye[i]! >= 0 && eye[i]! <= 1).toBe(true);
        const x = i % grid, y = Math.floor(i / grid);
        if (x === 0 || y === 0 || x === grid - 1 || y === grid - 1) expect(eye[i]).toBe(0);
      }
    });
  }, 20_000);

  it("keeps the eye closed when found, when nothing was found and when offline", () => {
    for (const state of ["found", "none", "offline"] as const) play(grid, state, 6, ({ eye }, t) => { if (t > 1) expect(Math.max(...eye)).toBe(0); });
  });
  it("opens the eye while typing and searching, and now and then when idle", () => {
    for (const state of ["listen", "search"] as const) play(grid, state, 5, ({ eye }, t) => { if (t > 1) expect(eye.some((v) => v > 0)).toBe(true); });
    const open: boolean[] = [];
    play(grid, "idle", 24, ({ eye }) => open.push(eye.some((v) => v > 0)));
    const times = open.filter((v, i) => v && !open[i - 1]).length;
    expect(times).toBeGreaterThanOrEqual(3);
    expect(times).toBeLessThanOrEqual(4);
    expect(open.filter(Boolean).length / open.length).toBeLessThan(0.5);
  });
  it("shows no mote when offline, and one everywhere else, always on its rectangle", () => {
    for (const state of STATES) play(grid, state, 3, ({ mote }) => { expect(state === "offline" ? mote === -1 : mote >= 0 && mote < grid * grid).toBe(true); });
    for (let u = 0; u < 1; u += 0.01) { const [x, y] = track(u, grid), [w, h] = grid === 45 ? [19, 21] : [7, 8]; expect(Math.abs(Math.abs(x) - w) < 1e-9 || Math.abs(Math.abs(y) - h) < 1e-9).toBe(true); }
  });
  it("locks into one solid piece when it finds something", () => {
    let last: Float32Array = new Float32Array();
    play(grid, "found", 3, ({ light }) => { last = light; });
    // No dark dots between lit ones, on any row.
    for (let y = 0; y < grid; y++) {
      const row = [...last.slice(y * grid, (y + 1) * grid)], a = row.findIndex((v) => v > 0), b = row.findLastIndex((v) => v > 0);
      if (a >= 0) expect(row.slice(a, b + 1).every((v) => v > 0)).toBe(true);
    }
  });
  it("never flashes more than three times a second", () => {
    for (const state of STATES) {
      const total: number[] = [];
      play(grid, state, 10, ({ light }) => total.push(light.reduce((a, b) => a + b, 0) / light.length));
      for (let s = 60; s + 60 <= total.length; s += 15) {
        const second = total.slice(s, s + 60);
        let swings = 0, low = second[0]!, high = second[0]!, up = true;
        for (const v of second) { if (up) { high = Math.max(high, v); if (high - v > 0.1) { swings++; up = false; low = v; } } else { low = Math.min(low, v); if (v - low > 0.1) { up = true; high = v; } } }
        expect(swings).toBeLessThanOrEqual(3);
      }
    }
  });
});
