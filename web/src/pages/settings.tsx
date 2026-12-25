import type { ComponentChildren, JSX } from "preact";
import { useState } from "preact/hooks";
import { post } from "../core/api";
import { count, edition, size, time } from "../core/format";
import { useAddress } from "../core/router";
import { useLoad } from "../core/store";
import type { LibraryState, Settings } from "../core/types";
import { Bar, Copy, Fact, Head, explain, useTitle } from "../core/ui";

function Action({ path, body, children, busy = false, done }: { path: string; body?: unknown; children: ComponentChildren; busy?: boolean; done: () => void }): JSX.Element {
  const [state, set] = useState<"" | "working" | string>("");
  const run = async (): Promise<void> => {
    set("working");
    try { await post(path, body); set(""); done(); } catch (error) { set(explain((error as Error).message)); }
  };
  return <span class="action"><button class="btn" type="button" disabled={busy || state === "working"} onClick={() => void run()}>{children}</button>{state && state !== "working" && <span class="sub small" role="alert">{state}</span>}</span>;
}

/** Settings for someone who isn't signed in, or whose account doesn't run Mote. */
function Guest({ admin, reload }: { admin: boolean; reload: () => void }): JSX.Element {
  const result = useAddress().searchParams.get("signin");
  return (
    <>
      <Head level="h1" title="Settings" />
      <div class="guest">
        {result === "failed" && <p class="warn" role="alert">Signing in didn't work. Try again. If it keeps failing, the reason is in Mote's log on the server.</p>}
        {result === "unreachable" && <p class="warn" role="alert">Mote can't reach the login server right now. Everything except Settings still works.</p>}
        {admin ? (
          <><p>You're using Mote as a guest. Search, websites, downloads and the library all work without signing in. Only Settings needs an admin.</p>
            <p><a class="btn" href="/login?next=/settings">Sign in</a></p></>
        ) : (
          <><p>Your account isn't an admin, so it can't open Settings. Everything else works.</p>
            <p><Action path="/api/logout" done={reload}>Sign out</Action></p></>
        )}
      </div>
    </>
  );
}

export function SettingsPage(): JSX.Element {
  useTitle("Settings");
  const { value: s, error, reload } = useLoad<Settings>("/api/settings", 5000);
  if (error === "sign_in" || error === "admins_only") return <Guest admin={error === "sign_in"} reload={reload} />;
  if (!s) return <><Head level="h1" title="Settings" />{error && <p class="sub nothing">{explain(error)}</p>}</>;
  const problems = [...s.sync.problems ?? [], ...s.sync.mirrorProblems ?? [], ...s.manifestProblems];
  return (
    <>
      <Head level="h1" title="Settings" />
      {s.user && <p class="who"><span>Signed in as {s.user}</span><Action path="/api/logout" done={reload}>Sign out</Action></p>}
      <div class="settings">
        <section><h2 class="h2">GitHub</h2>
          <dl>
            <Fact name="Last sync">{s.sync.syncedAt ? time(s.sync.syncedAt) : "Not yet"}</Fact>
            <Fact name="Checks every">{s.sync.minutes} minutes</Fact>
            <Fact name="Read-only token">{s.token ? "Set" : "Not set"}</Fact>
          </dl>
          {!s.sync.worker && <p class="warn">The background worker isn't running, so nothing is synced or downloaded.</p>}
          {problems.map((p) => <p class="warn" key={p}>{p}</p>)}
          <Action path="/api/sync" busy={s.sync.pending} done={reload}>{s.sync.pending ? "Checking GitHub" : "Check GitHub now"}</Action>
        </section>
        <section><h2 class="h2">Mote itself</h2>
          <dl>
            <Fact name="Version">{s.store.installed}</Fact>
            <Fact name="Newest">{s.store.available ?? "Not checked yet"}</Fact>
            <Fact name="Last check">{s.store.lastCheck ? time(s.store.lastCheck) : "Not yet"}</Fact>
          </dl>
          {s.store.lastError && <p class="warn">{s.store.lastError}</p>}
          <label class="switch"><input type="checkbox" checked={s.store.auto} onChange={(e) => void post("/api/store/auto", { enabled: e.currentTarget.checked }).finally(reload)} /><span>Update by itself <small class="sub">Mote backs up first, and goes back to the old version if the new one doesn't start. Downloads and the library aren't touched.</small></span></label>
          <Action path="/api/store/check" busy={s.store.pending.length > 0} done={reload}>{s.store.pending.length ? "Waiting for the server" : "Check for updates"}</Action>
          {s.store.available && s.store.available !== s.store.installed && !s.store.auto && <Action path="/api/store/update" busy={s.store.pending.length > 0} done={reload}>Update to {s.store.available}</Action>}
        </section>
        <section><h2 class="h2">App files</h2>
          <p class="mono">{size(s.mirror.used)} of {size(s.mirror.limit)}</p><Bar value={s.mirror.used} limit={s.mirror.limit} />
          <dl>
            <Fact name="Files">{count(s.mirror.files)}</Fact>
            <Fact name="Kept of each app">{s.mirror.versions === 1 ? "The newest" : `The newest and ${s.mirror.versions - 1} older`}</Fact>
            <Fact name="Folder">{s.mirror.folder ?? "Unknown"}</Fact>
            <Fact name="Free on its disk">{s.mirror.disk ? `${size(s.mirror.disk.free)}, ${size(s.mirror.keepFree)} stays free` : "The folder is missing"}</Fact>
            {s.docker && <Fact name="Docker's own files">{size(s.docker.used)} in {s.docker.root}, {size(s.docker.free)} free</Fact>}
          </dl>
        </section>
        {s.libraries.map((l) => <Library key={l.id} library={l} place={s.library} reload={reload} />)}
        <section class="whole"><h2 class="h2">Suggested apps</h2>
          {s.suggestions.length === 0 ? <p class="sub">No new repos or version lines on GitHub.</p> : (
            <><p class="sub">New on GitHub. Nothing here is in the store until its manifest is added to the repo.</p>
              <ul>{s.suggestions.map((g) => (
                <li key={g.key}><details class="version"><summary><span class="v">{g.title}</span><span class="sub">{g.text}</span><span class="mono where">{g.released ? "Released" : "No releases"}</span></summary>
                  <pre class="draft" tabIndex={0}>{g.draft}</pre>
                  <p class="after"><a class="btn" href={g.url} target="_blank" rel="noopener">See it on GitHub</a> <Action path="/api/suggestions/dismiss" body={{ key: g.key }} done={reload}>Don't suggest this</Action></p>
                </details></li>
              ))}</ul></>
          )}
        </section>
      </div>
    </>
  );
}

const STATES: Record<LibraryState["state"], string> = { off: "Not installed", missing: "Not downloaded", no_folder: "Its folder is missing", ready: "Ready", offline: "Off", slow: "Slow" };
function Library({ library: l, place, reload }: { library: LibraryState; place: Settings["library"]; reload: () => void }): JSX.Element {
  const d = l.download, o = l.offer;
  return (
    <section><h2 class="h2">{l.title}</h2>
      <dl>
        <Fact name="Status">{STATES[l.state]}</Fact>
        {l.edition && <Fact name="Edition">{edition(l.edition)}{l.size ? `, ${size(l.size)}` : ""}</Fact>}
        {l.checkedAt && <Fact name="Looked for a new one">{time(l.checkedAt)}</Fact>}
        {l.state !== "off" && <><Fact name="Folder">{place.folder ?? "Unknown"}</Fact><Fact name="Free on its disk">{place.disk ? `${size(place.disk.free)}, ${size(place.keepFree)} stays free` : "Can't be read"}</Fact></>}
      </dl>
      {l.state === "no_folder" && <p class="warn">The folder isn't there. If it's on another disk, that disk may not be mounted. Nothing is downloaded until it's back.</p>}
      {l.problem && <p class="warn">{l.problem[0]!.toUpperCase() + l.problem.slice(1)}.</p>}
      {d && <><p class="mono" role="status">{d.verifying ? `Checking the ${edition(d.edition)} edition` : `${size(d.have)} of ${size(d.size)}, ${edition(d.edition)}`}</p><Bar value={d.have} limit={d.size} /></>}
      {o && !d && !l.edition && place.disk && (
        <div class="ask"><p>The {edition(o.edition)} edition is {size(o.size)}. The disk has {size(place.disk.free)} free, so {size(Math.max(0, place.disk.free - o.size))} would be left.</p>
          <Action path={`/api/library/${l.id}/download`} busy={l.wanted} done={reload}>{l.wanted ? "Starting" : `Download ${size(o.size)}`}</Action></div>
      )}
      {o && !d && l.edition && <p class="sub">The {edition(o.edition)} edition is waiting. The old one stays until the new one works.</p>}
      {l.state !== "off" && <details class="how"><summary>Use another folder</summary><p class="sub">Run this on the server. It moves what is already downloaded, checks the copy, and only then removes the old one. A web page can't do this, because Mote only sees the folders it was given.</p><Copy text="sudo motectl library move /path/to/folder" /></details>}
      {l.state === "off" && <><p class="sub">Search a whole encyclopedia on this server. Turn it on with this command there.</p><Copy text="sudo motectl library on" /></>}
    </section>
  );
}
