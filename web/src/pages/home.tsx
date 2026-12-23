import type { JSX } from "preact";
import { works } from "../core/device";
import { count, day, edition, size, time } from "../core/format";
import { A } from "../core/router";
import { useCatalogue, useDevice, useLoad, useServices } from "../core/store";
import type { App, Update } from "../core/types";
import { AppLine, DeviceButton, Fact, Head, Icon, Sites, useTitle } from "../core/ui";

/** Featured first, then the most recently updated. */
export const order = (a: App, b: App): number => (a.featured ?? 99) - (b.featured ?? 99) || (b.date ?? "").localeCompare(a.date ?? "");

export function UpdateRow({ update, app }: { update: Update; app: App }): JSX.Element {
  return (
    <li class="upd">
      <time class="mono" dateTime={update.date}>{day(update.date)}</time>
      <Icon app={app} size={32} />
      <p><A to={`/app/${app.id}`}>{app.name}</A> <span class="sub">{update.headline}</span></p>
      <span class="mono">{update.version}</span>
    </li>
  );
}

export function HomePage(): JSX.Element | null {
  useTitle(null);
  const shop = useCatalogue(), on = useDevice(), services = useServices(), updates = useLoad<{ updates: Update[] }>("/api/updates", 300_000).value?.updates;
  if (!shop) return null;
  const main = shop.apps.filter((a) => !a.parent).sort(order), here = main.filter((a) => works(a, on, services ?? []));
  const up = services?.filter((s) => s.state === "up").length ?? 0, checked = services?.filter((s) => s.checked).length ?? 0;
  const seen = new Set<string>();
  // One line for each app: its newest release.
  const recent = updates?.filter((u) => !seen.has(u.app) && seen.add(u.app)).slice(0, 5) ?? [];
  const name = new Map(shop.apps.map((a) => [a.id, a]));
  return (
    <>
      <h1 class="say">Mote</h1>
      {services?.length !== 0 && (
        <section class="block"><Head title="Websites"><A class="more" to="/websites">Addresses and status</A></Head><Sites services={services ?? []} /></section>
      )}
      <section class="block">
        <Head title={`Apps for this ${on.word}`}><span class="links"><DeviceButton>Change device</DeviceButton><A class="more" to="/apps">All {count(main.length)} apps</A></span></Head>
        {here.length ? <ul class="tiles">{here.slice(0, 6).map((a) => <AppLine key={a.id} app={a} />)}</ul> : <p class="sub nothing">No app runs on this device yet.</p>}
      </section>
      <div class="block below">
        <section>
          <Head title="Recent updates"><A class="more" to="/updates">All updates</A></Head>
          <ul class="ups">{recent.map((u) => <UpdateRow key={u.app} update={u} app={name.get(u.app)!} />)}</ul>
        </section>
        <section>
          <Head title="Right now" />
          <dl>
            <Fact name="Websites up">{services ? `${up} of ${checked}` : "…"}</Fact>
            <Fact name="Apps">{count(shop.apps.length)}</Fact>
            <Fact name="Last sync">{shop.syncedAt ? time(shop.syncedAt) : "Not yet"}</Fact>
            <Library />
          </dl>
        </section>
      </div>
    </>
  );
}

/** Only there when a library is. Without one, the home page doesn't mention it. */
function Library(): JSX.Element | null {
  const shop = useCatalogue(), found = shop?.libraries[0];
  const state = useLoad<{ library?: { edition: string | null; size: number | null }[] }>(found ? "/health" : null).value?.library?.[0];
  if (!found) return null;
  return <Fact name={found.name}>{state?.edition ? <>{edition(state.edition)}<span class="say">, {size(state.size ?? 0)}</span></> : "…"}</Fact>;
}
