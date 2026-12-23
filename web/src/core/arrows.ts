/**
 * Arrow keys move the focus to what is next in that direction, for remotes, controllers and keyboards. Where nothing is in reach, and
 * while reading, they scroll as usual.
 */
const FOCUSABLE = "a[href], button:not([disabled]), input, select, textarea, summary, [tabindex='0']";
type Way = "ArrowUp" | "ArrowDown" | "ArrowLeft" | "ArrowRight";
const WAYS = new Set(["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"]);

function reachable(root: ParentNode): HTMLElement[] {
  return [...root.querySelectorAll<HTMLElement>(FOCUSABLE)].filter((el) => el.checkVisibility({ visibilityProperty: true }) && el.getClientRects().length > 0);
}

export function next(from: DOMRect, to: DOMRect, way: Way): number | null {
  const [ahead, side, overlap] = way === "ArrowDown" ? [to.top - from.bottom, gap(from.left, from.right, to.left, to.right), 0]
    : way === "ArrowUp" ? [from.top - to.bottom, gap(from.left, from.right, to.left, to.right), 0]
    : way === "ArrowRight" ? [to.left - from.right, gap(from.top, from.bottom, to.top, to.bottom), 1]
    : [from.left - to.right, gap(from.top, from.bottom, to.top, to.bottom), 1];
  if (ahead < -4) return null;
  // Sideways moves stay on the same row. Up and down may drift, because columns rarely line up.
  if (overlap && side > 0) return null;
  return Math.max(0, ahead) + side * 2.5;
}
const gap = (a1: number, a2: number, b1: number, b2: number): number => Math.max(0, b1 - a2, a1 - b2);

export function startArrows(): void {
  addEventListener("keydown", (e) => {
    if (e.defaultPrevented || !WAYS.has(e.key) || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    const active = document.activeElement as HTMLElement | null;
    if (active?.matches("textarea, select, .scroll")) return;
    // In a text field, left and right move the cursor. Up and down leave it, unless it has a list open and used the key itself.
    if (active?.matches("input:not([type=checkbox], [type=radio])") && (e.key === "ArrowLeft" || e.key === "ArrowRight")) return;
    const way = e.key as Way, scope = document.querySelector("dialog[open]") ?? document;
    const started = active !== null && active !== document.body && active.tabIndex >= 0;
    if (!started && document.querySelector("main .prose")) return;
    // In the text of an article, up and down are for reading.
    if (active?.closest(".prose") && (way === "ArrowUp" || way === "ArrowDown")) { active.blur(); return; }
    const from = started ? active.getBoundingClientRect() : new DOMRect(0, 0, innerWidth, 1);
    let best: HTMLElement | null = null, least = Infinity;
    for (const el of reachable(scope)) {
      if (el === active || (started && active.contains(el))) continue;
      const box = el.getBoundingClientRect();
      if (box.bottom < -innerHeight * 0.6 || box.top > innerHeight * 1.6) continue;
      const cost = next(from, box, way);
      if (cost !== null && cost < least) { least = cost; best = el; }
    }
    if (!best) return;
    e.preventDefault();
    best.focus({ preventScroll: true });
    best.scrollIntoView({ block: "nearest", behavior: "instant" });
  });
}
