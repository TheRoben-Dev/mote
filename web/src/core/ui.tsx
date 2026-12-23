import type { ComponentChildren, JSX } from "preact";
import { useEffect, useRef, useState } from "preact/hooks";
import { renderSVG } from "uqr";
import { DEVICES, chooseDevice, downloaded, offer, runsOn, type Device } from "./device";
import * as format from "./format";
import { A } from "./router";
import { useCatalogue, useDevice, useServices } from "./store";
import { address } from "./match";
import type { App, AppFile, Service } from "./types";

export function useTitle(title: string | null): void {
  useEffect(() => { document.title = title ? `${title} · Mote` : "Mote"; }, [title]);
}

/** The app's own icon. One that has none gets its first letter in a frame, which doesn't pretend to be an icon. */
export function Icon({ app, size }: { app: Pick<App, "name" | "icon">; size: number }): JSX.Element {
  const style = { width: `${size / 16}rem`, height: `${size / 16}rem`, fontSize: `${size / 30}rem` };
  return app.icon
    ? <img class="icon" src={app.icon} alt="" style={style} width={size} height={size} />
    : <span class="icon letter" style={style} aria-hidden="true">{app.name[0]}</span>;
}

export function Head({ title, children, level: H = "h2" }: { title: ComponentChildren; children?: ComponentChildren; level?: "h1" | "h2" }): JSX.Element {
  return <div class="head"><H class={H === "h1" ? "h1" : "h2"}>{title}</H>{children}</div>;
}
export function Fact({ name, children }: { name: string; children: ComponentChildren }): JSX.Element {
  return <div class="lead"><dt>{name}</dt><dd>{children}</dd></div>;
}

export function Copy({ text, label = "Copy" }: { text: string; label?: string }): JSX.Element {
  const [done, set] = useState<"" | "Copied" | "Select it">("");
  const code = useRef<HTMLElement>(null);
  const copy = async (): Promise<void> => {
    try {
      await navigator.clipboard.writeText(text);
      set("Copied");
    } catch {
      // Without HTTPS a browser has no clipboard, so the text is selected instead.
      getSelection()?.selectAllChildren(code.current!);
      set("Select it");
    }
    setTimeout(() => set(""), 2500);
  };
  return (
    <div class="cmd">
      <code ref={code} tabIndex={0}>{text}</code>
      <button class="btn" type="button" onClick={() => void copy()} aria-label={`${label}: ${text}`}>{done === "Copied" ? "Copied" : "Copy"}</button>
      <span class="say" role="status">{done === "Select it" ? "Selected. Copy it with your keyboard." : done}</span>
    </div>
  );
}

const STATES = { up: "Up", down: "Down", unknown: "Unknown" };
export const Status = ({ service }: { service: Service }): JSX.Element => <span class={`st ${service.state}`}>{STATES[service.state]}</span>;
export function lastCheck(s: Service): string {
  if (!s.checked) return "No check is set up";
  if (s.state === "down" && s.since) return `Since ${format.time(s.since)}. ${s.why ?? ""}`.trim();
  if (s.state === "unknown") return s.at ? `${s.why ?? "Unknown"}, last checked ${format.time(s.at)}` : "Never checked";
  return `Checked ${format.time(s.at!)}`;
}
export function OpenLink({ service, primary = false, children = "Open" }: { service: Service; primary?: boolean; children?: ComponentChildren }): JSX.Element {
  return <a class={primary ? "btn pri" : "btn"} href={service.open} target="_blank" rel="noopener" aria-label={`Open ${service.name}, in a new tab`}>{children}</a>;
}

export function DownloadLink({ app, file, version, class: name = "btn", children, onStart }: {
  app: string; file: AppFile; version: string; class?: string; children: ComponentChildren; onStart?: (() => void) | undefined;
}): JSX.Element | null {
  const to = file.url ?? file.github;
  if (!to) return null;
  return (
    <a class={name} href={to} download={file.url ? file.name : undefined} rel="noopener"
      onClick={() => { downloaded(app, version); onStart?.(); }}>{children}</a>
  );
}

/** The one main button, or in words why there isn't one. */
export function MainButton({ app, on, primary = false, onStart }: { app: App; on: Device; primary?: boolean; onStart?: () => void }): JSX.Element | null {
  const services = useServices(), all = useCatalogue();
  const o = offer(app, on, services ?? []), style = primary ? "btn pri" : "btn";
  if (o.kind === "open") return <OpenLink service={o.service} primary={primary} />;
  if (o.kind === "download") {
    const text = !primary ? (o.line.test ? "Download test build" : "Download") : `Download ${o.line.test ? "test build " : ""}${on.button}`;
    return <DownloadLink app={app.id} file={o.file} version={o.line.version!} class={style} onStart={onStart}>{text}<span class="say"> of {app.name}</span></DownloadLink>;
  }
  if (o.kind === "sideload") return <A to={`/app/${app.id}#install`} class={style}>How to install</A>;
  if (primary) return null;
  const runs = runsOn(app, all?.platforms ?? {});
  return o.why === "unsupported" && runs.length ? <p class="mono runs">{runs.join(", ")}</p> : null;
}

export function meta(app: App, on: Device, services: Service[]): string {
  const o = offer(app, on, services), parts: string[] = [];
  const line = o.kind === "download" || o.kind === "sideload" ? o.line : null;
  const version = line?.version ?? app.version;
  if (version) parts.push(version);
  if (line && "file" in o) parts.push(format.size(o.file.size));
  if (app.kind === "service") parts.push("On\u00a0the\u00a0server");
  if (line ? line.test : app.test) parts.push("Test\u00a0build");
  if (app.status !== "active") parts.push({ "pre-alpha": "Pre-alpha", "in-development": "In development", archived: "Archived" }[app.status]);
  return parts.join("   ");
}

export function AppRow({ app }: { app: App }): JSX.Element {
  const on = useDevice(), services = useServices() ?? [];
  return (
    <li class="app">
      <Icon app={app} size={72} />
      <div>
        <h3 class="h3"><A to={`/app/${app.id}`}>{app.name}</A></h3>
        <p class="sub">{app.tagline}</p>
        <p class="mono meta">{meta(app, on, services)}</p>
        <MainButton app={app} on={on} />
      </div>
    </li>
  );
}
/** A dark icon on Mote's black page can't be seen, so it gets a light square behind it. */
function tooDark(img: HTMLImageElement): boolean {
  const canvas = document.createElement("canvas"), side = 24;
  canvas.width = canvas.height = side;
  const paint = canvas.getContext("2d", { willReadFrequently: true });
  if (!paint) return false;
  paint.drawImage(img, 0, 0, side, side);
  const dots = paint.getImageData(0, 0, side, side).data;
  let light = 0, solid = 0;
  for (let i = 0; i < dots.length; i += 4) {
    const alpha = dots[i + 3]! / 255;
    solid += alpha;
    light += alpha * (0.2126 * dots[i]! + 0.7152 * dots[i + 1]! + 0.0722 * dots[i + 2]!);
  }
  return solid > 0 && light / solid < 48;
}

/** The website's own icon, or the icon of the app it belongs to. */
export function SiteIcon({ service, size }: { service: Service; size: number }): JSX.Element {
  const app = useCatalogue()?.apps.find((a) => a.id === service.app);
  const [broken, setBroken] = useState<string | null>(null), [dark, setDark] = useState(false);
  if (!service.icon || service.icon === broken) return <Icon app={{ name: service.name, icon: app?.icon ?? null }} size={size} />;
  const side = `${size / 16}rem`;
  return <img class={dark ? "icon plate" : "icon"} src={service.icon} alt="" width={size} height={size} style={{ width: side, height: side }}
    onLoad={(e) => setDark(tooDark(e.currentTarget))} onError={() => setBroken(service.icon)} />;
}

/** Shortcuts to the websites on the network. Whether one is up comes second, and never takes the link away. */
export function Sites({ services, full = false }: { services: Service[]; full?: boolean }): JSX.Element {
  return (
    <ul class={full ? "sites full" : "sites"}>
      {services.map((s) => (
        <li key={s.id}>
          <a class="site" href={s.open} target="_blank" rel="noopener">
            <SiteIcon service={s} size={full ? 48 : 40} />
            <span class="what">
              <span class="name">{s.name}</span>
              <span class={full ? "mono addr" : "say"}><span class="say">, </span>{address(s)}</span>
              {full && s.text && <span class="sub">{s.text}</span>}
              <span class={full || s.state === "down" ? "state" : "say"}><span class="say">, </span><Status service={s} />{full && <span class="mono">{lastCheck(s)}</span>}</span>
              <span class="say">, opens in a new tab</span>
            </span>
          </a>
        </li>
      ))}
    </ul>
  );
}

/** One line for an app, with its download. */
export function AppLine({ app }: { app: App }): JSX.Element {
  const on = useDevice(), services = useServices() ?? [];
  return (
    <li class="line">
      <Icon app={app} size={40} />
      <div><h3 class="name"><A to={`/app/${app.id}`}>{app.name}</A></h3><p class="mono meta">{meta(app, on, services)}</p></div>
      <MainButton app={app} on={on} />
    </li>
  );
}

/** Which device this is. A browser can't know for sure, so it can always be changed. */
export function DeviceButton({ children }: { children: ComponentChildren }): JSX.Element {
  const dialog = useRef<HTMLDialogElement>(null), on = useDevice();
  return (
    <>
      <button class="more" type="button" onClick={() => dialog.current?.showModal()}>{children}</button>
      <dialog ref={dialog} class="frame box" aria-labelledby="device-title" onClick={(e) => { if (e.target === e.currentTarget) e.currentTarget.close(); }}>
        <form method="dialog">
          <h2 class="h2" id="device-title">Which device is this?</h2>
          <p class="sub">Mote remembers it for this browser.</p>
          <ul>
            {DEVICES.map((d) => (
              <li key={d.id}>
                <button class="pick" value={d.id} aria-current={d.id === on.id ? "true" : undefined} onClick={() => chooseDevice(d.id)}>
                  <span>{d.name}</span><span class="mono">{d.id === on.id ? "This device" : d.about}</span>
                </button>
              </li>
            ))}
          </ul>
        </form>
      </dialog>
    </>
  );
}

/** Marks around the words that matched. The server sends two control characters, never markup. */
export function Excerpt({ text }: { text: string }): JSX.Element {
  return <p>{text.split("\u0002").flatMap((part, i) => {
    if (!i) return [part];
    const [hit, ...rest] = part.split("\u0003");
    return [<mark key={i}>{hit}</mark>, rest.join("")];
  })}</p>;
}

export function Code({ text, label }: { text: string; label: string }): JSX.Element {
  const svg = renderSVG(text, { border: 2, whiteColor: "#ECEAE5", blackColor: "#050506" });
  return <img class="qr" src={`data:image/svg+xml,${encodeURIComponent(svg)}`} alt={label} />;
}

export function Bar({ value, limit }: { value: number; limit: number }): JSX.Element {
  return <div class="meter" aria-hidden="true"><span style={{ width: `${Math.min(100, value / limit * 100)}%` }} /></div>;
}
/** Words for what went wrong, for the few errors someone can meet. */
export function explain(code: string): string {
  return {
    offline: "This device can't reach Mote right now.",
    library_offline: "The library is off or restarting.",
    library_slow: "The library took too long to answer.",
    library_changed: "The library gave an answer Mote doesn't understand.",
    library_no_index: "This library has no full-text index, so only titles can be searched.",
    no_library: "This library isn't set up.",
    no_article: "There is no article with this name in the library.",
    not_found: "There is nothing at this address.",
    sign_in: "You're signed out. Sign in again to do this.",
    not_ready: "The first sync with GitHub hasn't finished.",
  }[code] ?? "Something went wrong on the server.";
}
