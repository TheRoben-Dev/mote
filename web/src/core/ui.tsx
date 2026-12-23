import type { ComponentChildren, JSX } from "preact";
import { useEffect, useRef, useState } from "preact/hooks";
import { renderSVG } from "uqr";
import { DEVICES, chooseDevice, downloaded, offer, runsOn, type Device } from "./device";
import * as format from "./format";
import { A } from "./router";
import { useCatalogue, useDevice, useServices } from "./store";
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
export function ServiceRow({ service }: { service: Service }): JSX.Element {
  return (
    <li class="sv">
      <div><p>{service.name}</p><p class="mono">{lastCheck(service)}</p></div>
      <Status service={service} />
      <OpenLink service={service} />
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
    not_ready: "The first sync with GitHub hasn't finished.",
  }[code] ?? "Something went wrong on the server.";
}
