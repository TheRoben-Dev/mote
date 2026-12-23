import type { JSX } from "preact";
import { useEffect, useRef, useState } from "preact/hooks";
import { lastDownload, offer, runsOn, type Device } from "../core/device";
import { count, day, list, size, time } from "../core/format";
import { setMote } from "../core/mote";
import { A, entry } from "../core/router";
import { useCatalogue, useDevice, useLoad, useServices } from "../core/store";
import type { App, AppFile, AppPage as Page, Note, Release } from "../core/types";
import { AppRow, Code, Copy, DeviceButton, DownloadLink, Fact, Head, Icon, MainButton, Status, explain, lastCheck, meta, useTitle } from "../core/ui";
import { Missing } from "./problem";

export function AppPage({ id }: { id: string }): JSX.Element | null {
  const shop = useCatalogue(), app = shop?.apps.find((a) => a.id === id);
  useTitle(app?.name ?? "Not found");
  const { value: page, error } = useLoad<Page>(app ? `/api/apps/${id}?v=${app.version ?? ""}` : null);
  useEffect(() => setMote("idle"), []);
  if (!shop) return null;
  return app ? <Body app={app} page={page} error={error} /> : <Missing />;
}

function Body({ app, page, error }: { app: App; page: Page | null; error: string | null }): JSX.Element {
  const shop = useCatalogue()!, on = useDevice(), services = useServices() ?? [];
  const [started, start] = useState(false);
  const o = offer(app, on, services), file = "file" in o ? o.file : null, line = "line" in o ? o.line : null;
  const files = app.lines.flatMap((l) => l.files.map((f) => ({ file: f, line: l }))).filter((f) => f.file !== file);
  const parent = shop.apps.find((a) => a.id === app.parent), children = shop.apps.filter((a) => a.parent === app.id);
  const current = page?.history.find((h) => h.current && (!line || h.version === line.version)) ?? page?.history.find((h) => h.current);
  const note = file ? page?.notes[file.platform] : app.kind === "service" ? page?.notes.server : undefined;
  const got = lastDownload(app.id), search = entry().search;
  const command = app.install && file?.platform === "linux" ? `curl -fsSL ${location.origin}/install/${app.id} | bash` : null;
  const server = files.find((f) => f.file.platform === "server") ? `curl -fsSL ${location.origin}/install/${app.id} | bash` : null;
  return (
    <>
      {search && <p class="back"><A class="more" to={search.url} onClickCapture={(e) => { e.preventDefault(); e.stopPropagation(); history.go(-search.steps); }}>Back to results</A></p>}
      <section class="apphead">
        <Icon app={app} size={128} />
        <div><h1 class="title">{app.name}</h1><p class="tagline">{app.tagline}</p></div>
        <div class="act">
          <MainButton app={app} on={on} primary onStart={() => start(true)} />
          {o.kind === "none" ? <Why app={app} on={on} why={o.why} platforms={shop.platforms} /> : <p class="mono meta">{meta(app, on, services)}{file?.label && on.id !== "tv" ? `   ${file.label}` : ""}</p>}
          {file && !file.mirrored && <p class="sub small">Not on this server yet, so it comes from GitHub.</p>}
          {parent && o.kind === "download" && <p class="sub small"><A class="more" to={`/app/${parent.id}`}>{parent.name}</A> can install it for you.</p>}
        </div>
      </section>
      {started && <Started note={note} file={file} />}
      {command && <Command app={app} command={command} />}
      {!!page?.screenshots.length && <Shots page={page} />}
      <div class="body2">
        <div>
          {error && !page && <p class="warn">{explain(error)}</p>}
          {app.status === "archived" && <p class="warn">This app is archived. It still works, but gets no new versions.</p>}
          {page?.about && <p class="about">{page.about}</p>}
          {current && <News release={current} />}
          {children.length > 0 && <section class="part"><Head title={`${count(children.length)} plugins and themes`} /><ul class="apps two-wide">{children.map((a) => <AppRow key={a.id} app={a} />)}</ul></section>}
          {files.length > 0 && (
            <section class="part"><Head title={file ? "Other downloads" : "Downloads"} />
              <ul>{files.map(({ file: f, line: l }) => (
                <li class="row file" key={f.name}><span>{f.label}{l.label && !f.label.includes(l.label) ? `, ${l.label}` : ""}{f.needs && <small class="sub"> {f.needs}</small>}{l.version !== app.version && <small class="mono"> {l.version}</small>}</span>
                  <span class="mono">{size(f.size)}</span><DownloadLink app={app.id} file={f} version={l.version!}>Get<span class="say"> {f.label}</span></DownloadLink></li>
              ))}</ul>
            </section>
          )}
          {!!page?.history.length && <Versions app={app} page={page} files={app.lines.flatMap((l) => l.files).length > 0} />}
        </div>
        <aside>
          <section><h2 class="h3">Details</h2>
            <dl>
              {file?.needs && <Fact name="Needs">{file.needs}</Fact>}
              {app.kind === "app" && runsOn(app, shop.platforms).length > 0 && <Fact name="Runs on">{runsOn(app, shop.platforms).join(", ")}</Fact>}
              {app.kind === "service" && <Fact name="Runs on">The server</Fact>}
              <Fact name="Updates">{app.updates === "self" ? "Updates itself" : app.updates === "hub" ? "Through Library Hub" : "By hand"}</Fact>
              {got && <Fact name="Last downloaded on this device">{got.version}</Fact>}
              <Fact name="Source"><a class="more" href={app.source} target="_blank" rel="noopener">{app.source.split("/").pop()}{app.private ? ", private" : ""}</a></Fact>
              {page?.docs.map((d) => <Fact key={d} name={d === "README.md" ? "Readme" : d === "CHANGELOG.md" ? "Changelog" : d.replace(/\.md$/, "")}><A class="more" to={`/docs/${app.id}/${d}`}>Read here</A></Fact>)}
            </dl>
          </section>
          {services.filter((s) => s.app === app.id || s.id === app.service).map((s) => <section key={s.id}><h2 class="h3">On this network</h2><p class="side"><Status service={s} /></p><p class="mono">{lastCheck(s)}</p></section>)}
          {note && <Steps note={note} />}
          {o.kind === "none" && page && Object.entries(page.notes).filter(([k]) => (k === "server" ? !server : app.lines.some((l) => l.files.some((f) => f.platform === k)))).map(([k, n]) => <Steps key={k} note={n} />)}
          {server && page?.notes.server && <section><h2 class="h3">{page.notes.server.title}</h2><p class="sub">{page.notes.server.text}</p><Copy text={server} /></section>}
          {app.lines.flatMap((l) => l.files).some((f) => f.platform === "tizen" || f.platform === "androidtv") && <OnTv app={app} />}
          {file && <Checksum file={file} />}
          <section><h2 class="h3">This device</h2><p class="sub">{on.name}, {on.about}. <DeviceButton>Change</DeviceButton></p></section>
        </aside>
      </div>
    </>
  );
}

function Why({ app, on, why, platforms }: { app: App; on: Device; why: string; platforms: Record<string, string> }): JSX.Element {
  const runs = list(runsOn(app, platforms));
  const [title, text] = {
    service: ["It runs on the server", "Its address isn't set up in services.ini yet, so there is nothing to open."],
    development: ["In development", "There is no download yet."],
    server: ["It runs on servers", "The command and the files are further down."],
    empty: ["Nothing to download", "None of its releases has a file for you."],
    unsupported: [`${app.name} doesn't run on a ${on.word}`, `It runs on ${runs}.`],
  }[why]!;
  return <div class="why"><p>{title}</p><p class="sub">{text}</p></div>;
}

/** What to do next, shown when the download starts, because that's when it's needed. */
function Started({ note, file }: { note: Note | undefined; file: AppFile | null }): JSX.Element {
  const ref = useRef<HTMLElement>(null);
  useEffect(() => ref.current?.scrollIntoView({ block: "nearest" }), []);
  return (
    <section class="frame started" ref={ref} role="status">
      <p class="mono">Downloading {file?.name}</p>
      {note ? <Steps note={note} /> : <p class="sub">Open the file when it's done.</p>}
    </section>
  );
}
function Steps({ note }: { note: Note }): JSX.Element {
  return (
    <section>
      <h2 class="h3">{note.title}</h2>
      {note.text && <p class="sub">{note.text}</p>}
      {note.steps && <ol class="steps">{note.steps.map((s) => <li key={s}>{s}</li>)}</ol>}
      {note.command && <Copy text={note.command} />}
      {note.link && <p><a class="more" href={note.link.url} target="_blank" rel="noopener">{note.link.text}</a></p>}
    </section>
  );
}

function Command({ app, command }: { app: App; command: string }): JSX.Element {
  const [restart, set] = useState(false);
  return (
    <section class="install" id="install" aria-label="Install with one command">
      <p>Or install it with one line, in bash or fish. It goes into your home folder, and the file is checked first. A new Ubuntu needs <code>sudo apt install curl</code> before it.</p>
      <Copy text={restart ? `${command} -s -- --restart-steam` : command} label="Copy the command" />
      {app.steam && (
        <label><input type="checkbox" checked={restart} onChange={(e) => set(e.currentTarget.checked)} />
          <span>Restart Steam afterwards <small class="sub">{app.name} shows up in Steam after its next start. This closes Steam now, and any game that is running.</small></span></label>
      )}
    </section>
  );
}

function OnTv({ app }: { app: App }): JSX.Element {
  const address = `${location.host}/d/${app.id}`;
  return (
    <section id="tv"><h2 class="h3">On the TV or another device</h2>
      <p class="sub">Type this in its browser, or scan the code. It leads to the newest file.</p>
      <p class="short">{address}</p>
      <Code text={`${location.origin}/d/${app.id}`} label={`QR code for ${address}`} />
    </section>
  );
}

function Checksum({ file }: { file: AppFile }): JSX.Element {
  const proof = file.proof;
  return (
    <section><h2 class="h3">SHA-256</h2>
      <p class="mono sum">{file.sha256 ?? "Not known until the file is on this server."}</p>
      {file.sha256 && <p class="sub small">{!proof ? "No published checksum. Mote calculated this one from its copy." : file.mirrored ? `Matches ${proof === "GitHub's digest" ? "the digest GitHub published" : proof}.` : `From ${proof}.`}</p>}
    </section>
  );
}

function Shots({ page }: { page: Page }): JSX.Element {
  const [open, set] = useState(-1), dialog = useRef<HTMLDialogElement>(null), shots = page.screenshots, shot = shots[open];
  const show = (i: number): void => { set(i); dialog.current?.showModal(); };
  const move = (by: number): void => set((n) => (n + by + shots.length) % shots.length);
  return (
    <section class={`shots of${Math.min(4, shots.length)}`} aria-label="Screenshots">
      {shots.slice(0, 4).map((s, i) => (
        <button key={s.src} type="button" class="frame" onClick={() => show(i)} aria-label={`Show larger: ${s.alt}`}><img src={i ? s.thumb : s.src} alt={s.alt} loading={i ? "lazy" : "eager"} /></button>
      ))}
      <dialog ref={dialog} class="large" aria-label="Screenshot" onClick={(e) => { if (e.target === e.currentTarget) e.currentTarget.close(); }}
        onKeyDown={(e) => { if (shots.length > 1 && (e.key === "ArrowRight" || e.key === "ArrowLeft")) { e.preventDefault(); move(e.key === "ArrowRight" ? 1 : -1); } }}>
        {shot && <><img src={shot.src} alt={shot.alt} width={shot.width} height={shot.height} />
          <div class="under"><p>{shot.alt}</p>{shots.length > 1 && <><button class="btn" type="button" onClick={() => move(-1)}>Previous</button><button class="btn" type="button" onClick={() => move(1)}>Next</button></>}<button class="btn" type="button" onClick={() => dialog.current?.close()}>Close</button></div></>}
      </dialog>
    </section>
  );
}

function News({ release }: { release: Release }): JSX.Element {
  const [all, set] = useState(false), long = release.notes.length > 1800;
  return (
    <section class="part"><Head title={`What's new in ${release.version}`}><span class="mono">{day(release.date)}</span></Head>
      {release.notes ? <div class={`notes prose${long && !all ? " cut" : ""}`} dangerouslySetInnerHTML={{ __html: release.notes }} /> : <p class="sub nothing">This release came without notes.</p>}
      <p class="after">{long && !all && <button class="more" type="button" onClick={() => set(true)}>Show all of it</button>}{release.url && <a class="more" href={release.url} target="_blank" rel="noopener">On GitHub</a>}</p>
    </section>
  );
}

function Versions({ app, page, files }: { app: App; page: Page; files: boolean }): JSX.Element {
  const [shown, more] = useState(6);
  return (
    <section class="part"><Head title="Versions" />
      <ul>{page.history.slice(0, shown).map((h) => {
        const here = h.files.filter((f) => f.mirrored), where = here.length ? "On this server" : h.files.length || !files ? "GitHub" : "No files";
        return (
          <li key={`${h.line}${h.version}`}><details class="version">
            <summary><span class="v">{h.version}{h.line ? ` ${h.line}` : ""}{h.test ? <span class="sub"> Test build</span> : null}</span><time class="mono" dateTime={h.date} title={time(h.date)}>{day(h.date)}</time><span class="mono where">{where}</span></summary>
            {h.files.length > 0 && <ul class="files">{h.files.map((f) => <li class="row file" key={f.name}><span>{f.label}</span><span class="mono">{size(f.size)}</span><DownloadLink app={app.id} file={f} version={h.version}>Get<span class="say"> {f.label} {h.version}</span></DownloadLink></li>)}</ul>}
            {h.notes ? <div class="notes prose" dangerouslySetInnerHTML={{ __html: h.notes }} /> : <p class="sub">No notes.</p>}
          </details></li>
        );
      })}</ul>
      {page.history.length > shown && <p class="after"><button class="more" type="button" onClick={() => more(shown + 20)}>Older versions</button></p>}
    </section>
  );
}
