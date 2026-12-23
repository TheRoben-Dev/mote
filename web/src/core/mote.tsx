import type { JSX } from "preact";
import { useEffect, useRef, useState } from "preact/hooks";
import { Crystal, type Grid, type State } from "./mesh";

/** What Mote is doing, shared by every Mote on the page. It follows what is really happening, and nothing ever waits for it. */
let state: State = "idle", since = 0, key = -9, awake = false;
let back: ReturnType<typeof setTimeout> | undefined;
const listeners = new Set<() => void>();
const now = (): number => performance.now() / 1000;

export function setMote(next: State): void {
  clearTimeout(back);
  if (next === "found") back = setTimeout(() => setMote("idle"), 2600);
  if (next === state) return;
  state = next;
  since = now();
  for (const l of listeners) l();
}
export const moteState = (): State => state;
export function keystroke(): void {
  setMote("listen");
  if (now() - key > 0.34) key = now(); // Never more than three pulses a second.
}
/** The search box has the focus. Only then does Mote move on pages meant for reading. */
export function setAwake(value: boolean): void { awake = value; for (const l of listeners) l(); }

export function useMoteState(): State {
  const [value, set] = useState(state);
  useEffect(() => { const l = (): void => set(state); listeners.add(l); return () => void listeners.delete(l); }, []);
  return value;
}

class View {
  private crystal: Crystal;
  private shown: Float32Array;
  private red: Float32Array;
  private context: CanvasRenderingContext2D;
  private width = 0;
  stale = true;
  visible = true;

  constructor(readonly canvas: HTMLCanvasElement, readonly grid: Grid, readonly fixed: State | undefined, public still: boolean) {
    this.crystal = new Crystal(grid);
    this.shown = new Float32Array(grid * grid);
    this.red = new Float32Array(grid * grid);
    this.context = canvas.getContext("2d")!;
  }

  look(x: number, y: number): void {
    const box = this.canvas.getBoundingClientRect(), dx = x - box.left - box.width / 2, dy = y - box.top - box.height / 2;
    const far = Math.hypot(dx, dy) || 1;
    this.crystal.toward = Math.round(dx / far * Math.min(1, far / 160) * 2) / 2;
  }

  draw(t: number, dt: number, snap = false): void {
    const { canvas, context, grid, crystal } = this;
    const width = canvas.clientWidth;
    if (!width) return;
    const ratio = Math.max(2, Math.ceil(devicePixelRatio || 1));
    if (this.width !== width || canvas.width !== width * ratio) {
      this.width = width;
      canvas.width = canvas.height = width * ratio;
      context.scale(ratio, ratio);
    }
    crystal.state = this.fixed ?? state;
    crystal.since = this.fixed ? 0 : since;
    crystal.key = this.fixed ? -9 : key;
    crystal.step(t, dt, snap);
    const { light, eye, mote } = crystal.frame(t);
    const ease = snap ? 1 : 1 - Math.exp(-dt * 20), quick = snap ? 1 : 1 - Math.exp(-dt * 45), p = width / grid;
    const dot = (x: number, y: number, r: number, colour: string): void => {
      context.fillStyle = colour;
      context.beginPath();
      context.arc(x, y, r, 0, Math.PI * 2);
      context.fill();
    };
    context.clearRect(0, 0, width, width);
    for (let i = 0; i < grid * grid; i++) {
      const on = mote === i ? 1 : eye[i]!;
      this.shown[i]! += (light[i]! - this.shown[i]!) * ease;
      this.red[i]! += (on - this.red[i]!) * quick;
      const x = (i % grid + 0.5) * p, y = (Math.floor(i / grid) + 0.5) * p;
      if (grid === 45) dot(x, y, p * 0.13, "#1b1b1c");
      if (this.shown[i]! > 0.04) dot(x, y, p * 0.47 * Math.sqrt(this.shown[i]!), "#eceae5");
      if (this.red[i]! > 0.05) dot(x, y, p * 0.5 * Math.sqrt(this.red[i]!), "#e3263c");
    }
  }
}

const views = new Set<View>();
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
let running = false, last = 0;

function tick(): void {
  running = false;
  const t = now(), dt = Math.min(0.05, t - last);
  last = t;
  let moving = false;
  for (const view of views) {
    if (reduced.matches || (view.still && !awake && state === "idle")) {
      if (view.stale) { view.draw(1, 0, true); view.stale = false; }
    } else {
      view.stale = true;
      if (view.visible) { view.draw(t, dt); moving = true; }
    }
  }
  if (moving) run();
}
function run(): void {
  if (running || document.hidden) return;
  running = true;
  requestAnimationFrame(tick);
}
/** Something changed that a still Mote has to be drawn again for. */
function refresh(): void { for (const v of views) v.stale = true; run(); }
listeners.add(refresh);
document.addEventListener("visibilitychange", refresh);
reduced.addEventListener("change", refresh);
addEventListener("resize", refresh);
addEventListener("pointermove", (e) => { for (const v of views) v.look(e.clientX, e.clientY); }, { passive: true });

/** `state` pins one pose, for the design page and tests. `still` keeps it from moving until the search box is used. */
export function Mote({ grid, state: fixed, still = false, class: name }: { grid: Grid; state?: State; still?: boolean; class?: string }): JSX.Element {
  const ref = useRef<HTMLCanvasElement>(null);
  const view = useRef<View | null>(null);
  useEffect(() => {
    const canvas = ref.current!;
    const made = view.current = new View(canvas, grid, fixed, still);
    views.add(made);
    const seen = new IntersectionObserver((e) => { made.visible = e.at(-1)!.isIntersecting; if (made.visible) run(); });
    seen.observe(canvas);
    refresh();
    return () => { seen.disconnect(); views.delete(made); };
  }, [grid, fixed]);
  useEffect(() => { if (view.current) view.current.still = still; refresh(); }, [still]);
  return <canvas ref={ref} class={`mote ${name ?? ""}`} data-grid={grid} aria-hidden="true" />;
}
