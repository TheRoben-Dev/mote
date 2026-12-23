/**
 * Mote's drawing. A tall eight-sided crystal, turned in real 3D and shown as flat light on a fixed grid of dots.
 *
 * Two drawings: 45x45 with 24 fragments, and 17x17 with 8 whole faces. Dots never move. They only grow and shrink, so nothing here
 * returns more than one brightness for each dot, and nothing can end up outside the grid.
 */

export type State = "idle" | "listen" | "search" | "found" | "none" | "offline";
export type Grid = 45 | 17;
export interface Frame { light: Float32Array; eye: Float32Array; mote: number }
type V3 = [number, number, number];
interface Face { v: [V3, V3, V3]; centre: V3; normal: V3; speed: number; phase: number; top: boolean; late: boolean }

const TAU = Math.PI * 2;
const SHAPE = { 45: { w: 11, h: 16.2, x: 19, y: 21 }, 17: { w: 5.4, h: 6.4, x: 7, y: 8 } } as const;
const LIGHT: V3 = [-0.5, 0.62, 0.6];
const clamp = (v: number, a: number, b: number): number => Math.max(a, Math.min(b, v));
const add = (a: V3, b: V3): V3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const scale = (a: V3, k: number): V3 => [a[0] * k, a[1] * k, a[2] * k];
const middle = (a: V3, b: V3): V3 => scale(add(a, b), 0.5);

function build(split: boolean): Face[] {
  const faces: { v: [V3, V3, V3]; late: boolean }[] = [];
  for (const y of [1, -1]) {
    for (let i = 0; i < 4; i++) {
      const a: V3 = [0, y, 0], b: V3 = [Math.cos(i * TAU / 4), 0, Math.sin(i * TAU / 4)], c: V3 = [Math.cos((i + 1) * TAU / 4), 0, Math.sin((i + 1) * TAU / 4)];
      if (!split) { faces.push({ v: [a, b, c], late: false }); continue; }
      const ab = middle(a, b), bc = middle(b, c), ca = middle(c, a);
      // The middle piece of each side is the one that's missing until Mote finds something.
      faces.push({ v: [a, ab, ca], late: false }, { v: [ab, b, bc], late: false }, { v: [ca, bc, c], late: false }, { v: [ab, bc, ca], late: true });
    }
  }
  return faces.map(({ v, late }, i) => {
    const centre = scale(add(add(v[0], v[1]), v[2]), 1 / 3);
    const normal = scale([Math.sign(centre[0]), Math.sign(centre[1]), Math.sign(centre[2])], 1 / Math.sqrt(3));
    return { v, late, centre, normal, speed: 2.1 + (i * 1.618 % 1) * 3.4, phase: i * 2.399, top: centre[1] > 0 };
  });
}
const MESH = { 45: build(true), 17: build(false) } as const;

const pulse = (t: number): number => Math.max(0, Math.sin(t * 0.8)) ** 3;
/** The nearest angle that looks the same as `o`, since the crystal repeats every quarter turn. */
const near = (v: number, o: number): number => Math.round((v - o) / (TAU / 4)) * (TAU / 4) + o;

/** Where the red mote is on its rectangle, as steps from the centre. */
export function track(u: number, grid: Grid): [number, number] {
  const g = SHAPE[grid];
  let l = (((u % 1) + 1) % 1) * 4 * (g.x + g.y);
  if (l <= g.x) return [l, -g.y];
  l -= g.x;
  if (l <= 2 * g.y) return [g.x, l - g.y];
  l -= 2 * g.y;
  if (l <= 2 * g.x) return [g.x - l, g.y];
  l -= 2 * g.x;
  if (l <= 2 * g.y) return [-g.x, g.y - l];
  return [l - 2 * g.y - g.x, -g.y];
}

//                         open amp  flat   fill dim
const POSE: Record<State, [number, number, number, number, number]> = {
  idle: [0.12, 0.18, 1, 0, 1], listen: [0.13, 0.08, 1, 0, 1], search: [0.12, 0.2, 1, 0, 1], found: [0, 0, 1, 1, 1], none: [0.05, 0, 0.035, 0, 0.6],
  offline: [0.12, 0, 1, 0, 0.3],
};

export class Crystal {
  state: State = "idle";
  since = 0;
  key = -9;
  /** -1 to 1: which side the pointer is on. */
  toward = 0;
  private yaw = 0.35;
  private twist = 0;
  private open = 0.16;
  private amp = 0.2;
  private flat = 1;
  private fill = 0;
  private dim = 1;
  private lean = 0;
  private eye = 0;

  constructor(readonly grid: Grid) {}

  /** Moves everything toward where this state wants it. `snap` goes there at once, for a still picture. */
  step(t: number, dt: number, snap = false): void {
    const s = this.state, k = snap ? 1 : 1 - Math.exp(-dt * 7);
    const to = (from: number, target: number, by = k): number => from + (target - from) * by;
    const [open, amp, flat, fill, dim] = POSE[s];
    this.open = to(this.open, open);
    this.amp = to(this.amp, amp);
    this.flat = to(this.flat, flat);
    this.fill = to(this.fill, fill);
    this.dim = to(this.dim, dim);
    const attention = s === "listen" || s === "search" ? 1 : s === "idle" && !snap ? Math.min(1, pulse(t) * 1.6) : 0;
    this.eye = to(this.eye, attention, snap ? 1 : 1 - Math.exp(-dt * 9));
    if (s === "idle" && !snap) {
      // The eye opens only on a three-quarter turn, where no two fragments pair up like eyes.
      const p = 0.8 * t - TAU / 4, want = TAU / 8 + p / 2 - 0.35 * Math.sin(p);
      this.yaw += dt * (0.4 - 0.28 * Math.cos(p));
      this.yaw -= (this.yaw - near(this.yaw, want)) * (1 - Math.exp(-dt * 1.5));
    }
    if (s === "search" && !snap) { this.yaw += dt * 0.5; this.twist += dt * 1.7; }
    else this.twist = to(this.twist, near(this.twist, s === "idle" || s === "listen" ? 0.39 : 0));
    if (s === "listen") this.yaw = to(this.yaw, near(this.yaw, -0.25));
    if (s === "found" || s === "offline" || snap) this.yaw = to(this.yaw, near(this.yaw, 0.35));
    this.lean = to(this.lean, s === "listen" ? 1 : s === "idle" ? this.toward : 0);
  }

  private place(q: V3, top: boolean): V3 {
    const y = this.yaw + (top ? this.twist : -this.twist) + this.lean * 0.25, cos = Math.cos(y), sin = Math.sin(y);
    const x = q[0] * cos + q[2] * sin, z = -q[0] * sin + q[2] * cos, tilt = 0.24 * this.flat, up = q[1] * this.flat;
    return [x, up * Math.cos(tilt) + z * Math.sin(tilt), z * Math.cos(tilt) - up * Math.sin(tilt)];
  }

  /** The brightness every dot should have now. */
  frame(t: number): Frame {
    const n = this.grid, s = this.state, g = SHAPE[n], big = n === 45, c = (n - 1) / 2, a = t - this.since;
    const light = new Float32Array(n * n), eye = new Float32Array(n * n);
    const faces: { v: V3[]; value: number; z: number; core: boolean }[] = [];
    const hit = s === "listen" ? Math.exp(-(t - this.key) * 5) : 0;
    const speak = s === "idle" ? 0.35 + 0.65 * pulse(t) : 1, part = 0.21 * this.eye;
    const wave = s === "found" ? Math.exp(-((a * 2.6 - 1.1) ** 2) * 4) : 0;

    for (const f of MESH[n]) {
      if (f.late && this.fill < 0.04) continue;
      const out = this.open + this.amp * speak * (0.5 + 0.5 * Math.sin(t * f.speed + f.phase))
        + hit * 0.34 * (0.4 + 0.6 * Math.abs(Math.sin(f.phase))) + (f.late ? (1 - this.fill) * 1.1 : 0);
      const k = (f.late ? this.fill : 1) * ((big ? 0.86 : 0.88) + 0.14 * this.fill);
      const v = f.v.map((q) => {
        const w = this.place(add(add(f.centre, scale(add(q, scale(f.centre, -1)), k)), scale(f.normal, out)), f.top);
        w[1] += f.top ? part : -part;
        return w;
      });
      const normal = this.place(f.normal, f.top);
      const lit = clamp(normal[0] * LIGHT[0] + normal[1] * LIGHT[1] + normal[2] * LIGHT[2], -1, 1);
      let value = normal[2] > 0 ? 0.3 + 0.7 * Math.max(0, lit) : 0.12 + 0.1 * Math.max(0, -lit);
      if (s === "search") value *= 0.55 + 0.75 * (0.5 + 0.5 * Math.sin(t * f.speed * 1.5 + f.phase)) ** 2;
      if (s === "none") value = 0.5;
      if (!big) value = clamp(value * 1.25, 0, 1);
      faces.push({ v, value: clamp(value + hit * 0.3 + wave * 0.5, 0, 1) * this.dim, z: (v[0]![2] + v[1]![2] + v[2]![2]) / 3, core: false });
    }
    if (this.eye > 0.12 && s !== "none" && s !== "offline") {
      for (const f of MESH[17]) {
        const v = f.v.map((q): V3 => {
          const w = this.place(q, true);
          return [w[0] * (big ? 0.4 : 0.42) + this.lean * 0.08, w[1] * (big ? 0.27 : 0.3) * this.eye, w[2] * 0.4];
        });
        const normal = this.place(f.normal, true);
        if (normal[2] > 0) faces.push({ v, value: 0.62 + 0.38 * Math.max(0, normal[1] * 0.6 + normal[2] * 0.7), z: -0.05, core: true });
      }
    }
    faces.sort((p, q) => p.z - q.z);

    for (const f of faces) {
      const q = f.v.map((v): [number, number] => [c + v[0] * g.w, c - v[1] * g.h]);
      const [p0, p1, p2] = q as [[number, number], [number, number], [number, number]];
      const area = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p2[0] - p0[0]) * (p1[1] - p0[1]);
      if (Math.abs(area) < 0.05) continue;
      const xs = q.map((v) => v[0]), ys = q.map((v) => v[1]);
      for (let y = Math.max(0, Math.ceil(Math.min(...ys) - 0.3)); y <= Math.min(n - 1, Math.max(...ys) + 0.3); y++) {
        for (let x = Math.max(0, Math.ceil(Math.min(...xs))); x <= Math.min(n - 1, Math.max(...xs)); x++) {
          let edge = 9;
          for (let i = 0; i < 3; i++) {
            const m = q[i]!, o = q[(i + 1) % 3]!;
            edge = Math.min(edge, ((o[0] - m[0]) * (y - m[1]) - (o[1] - m[1]) * (x - m[0])) * Math.sign(area) / Math.hypot(o[0] - m[0], o[1] - m[1]));
          }
          if (edge < -0.12) continue;
          const i = y * n + x;
          light[i] = f.core ? 0 : s === "offline" ? (edge < 0.75 ? 0.32 : 0) : f.value;
          eye[i] = f.core ? f.value : 0;
        }
      }
    }
    if (s === "none") {
      for (let x = 0; x < n; x++) if (Math.abs(x - c) <= g.w) light[Math.round(c) * n + x] = 0.75;
      if (big) {
        const o = 3 + Math.floor(a * 9) % 14;
        for (const y of [c - o, c + o]) for (let x = 0; x < n; x++) if (Math.abs(x - c) <= g.w * (1 - o / 20)) light[y * n + x] = 0.22;
      }
    }
    // One exact step a second when idle, thirty when searching, and locked in place otherwise.
    const u = { idle: Math.floor(t) / 40, listen: 0.25, search: Math.floor(t * 30) / 40, found: 0, none: 0.5, offline: 0 }[s];
    const [x, y] = track(u, n);
    return { light, eye, mote: s === "offline" ? -1 : Math.round(c + y) * n + Math.round(c + x) };
  }
}
