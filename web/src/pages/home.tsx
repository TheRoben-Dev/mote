import type { JSX } from "preact";
import { works } from "../core/device";
import { count, day, edition, size, time } from "../core/format";
import { Mote } from "../core/mote";
import { A } from "../core/router";
import { useCatalogue, useDevice, useLoad, useServices } from "../core/store";
import type { App, AppPage, Update } from "../core/types";
import { AppRow, DeviceButton, Fact, Head, Icon, MainButton, ServiceRow, meta, useTitle } from "../core/ui";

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

function Featured({ app }: { app: App }): JSX.Element {
  const on = useDevice(), services = useServices() ?? [];
  const page = useLoad<AppPage>(`/api/apps/${app.id}`).value, shot = page?.screenshots[0];
  return (
    <article class="frame feat">
      <A class="shot" to={`/app/${app.id}`} aria-label={`${app.name}, more about it`} tabIndex={-1}>{shot && <img src={shot.src} alt={shot.alt} fetchpriority="high" />}</A>
      <div class="featrow">
        <Icon app={app} size={72} />
        <div class="what"><h1 class="h1"><A to={`/app/${app.id}`}>{app.name}</A></h1><p class="sub">{app.tagline}</p></div>
        <div class="get"><MainButton app={app} on={on} primary /><p class="mono meta">{meta(app, on, services)}</p></div>
      </div>
    </article>
  );
}

export function HomePage(): JSX.Element | null {
  useTitle(null);
  const shop = useCatalogue(), on = useDevice(), services = useServices(), updates = useLoad<{ updates: Update[] }>("/api/updates", 300_000).value?.updates;
  if (!shop) return null;
  const main = shop.apps.filter((a) => !a.parent).sort(order), here = main.filter((a) => works(a, on, services ?? []));
  const featured = here.find((a) => a.featured) ?? here[0] ?? main[0];
  const mine = here.filter((a) => a !== featured), rest = main.filter((a) => !here.includes(a) && a.status !== "in-development" && a.status !== "archived");
  const up = services?.filter((s) => s.state === "up").length ?? 0, checked = services?.filter((s) => s.checked).length ?? 0;
  const seen = new Set<string>();
  // One line for each app: its newest release.
  const recent = updates?.filter((u) => !seen.has(u.app) && seen.add(u.app)).slice(0, 7) ?? [];
  const name = new Map(shop.apps.map((a) => [a.id, a]));
  return (
    <>
      <section class="hero" aria-label="Featured">
        <div class="herol">
          <Mote grid={45} class="big" />
          <dl>
            <Fact name="Apps">{count(shop.apps.length)}</Fact>
            <Fact name="Last sync">{shop.syncedAt ? time(shop.syncedAt) : "Not yet"}</Fact>
            <Fact name="Services up">{services ? `${up} of ${checked}` : "…"}</Fact>
            <Library />
          </dl>
        </div>
        {featured && <Featured app={featured} />}
      </section>
      <section class="sec">
        <Head title={`For this ${on.word}`}><DeviceButton>Change device</DeviceButton></Head>
        {mine.length ? <ul class="apps">{mine.slice(0, 6).map((a) => <AppRow key={a.id} app={a} />)}</ul> : <p class="sub nothing">Nothing else runs on this device. Everything is under <A class="more" to="/apps">all apps</A>.</p>}
        <p class="after"><A class="more" to="/apps">All {count(main.length)} apps</A></p>
      </section>
      {mine.length < 3 && rest.length > 0 && (
        <section class="sec"><Head title="For your other devices" /><ul class="apps">{rest.slice(0, 6).map((a) => <AppRow key={a.id} app={a} />)}</ul></section>
      )}
      <section class="sec two">
        <div>
          <Head title="Recent updates"><A class="more" to="/updates">All updates</A></Head>
          <ul class="ups">{recent.map((u) => <UpdateRow key={u.app} update={u} app={name.get(u.app)!} />)}</ul>
        </div>
        <div>
          <Head title="Services"><A class="more" to="/services">All services</A></Head>
          {services?.length === 0 ? <p class="sub nothing">None are set up yet. They go in services.ini on the server.</p> : <ul>{(services ?? []).slice(0, 6).map((s) => <ServiceRow key={s.id} service={s} />)}</ul>}
        </div>
      </section>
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
