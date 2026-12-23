import type { JSX } from "preact";
import { useEffect, useRef, useState } from "preact/hooks";
import { time } from "../core/format";
import { Mote, useMoteState } from "../core/mote";
import { A, takeLanding, useAddress } from "../core/router";
import { SearchBox } from "../core/searchbox";
import { catalogue, useCatalogue, useOffline } from "../core/store";
import { applyUpdate, onUpdate, updateReady } from "../core/updates";
import { AppPage } from "./app";
import { AppsPage } from "./apps";
import { ArticlePage, DocPage } from "./article";
import { HomePage } from "./home";
import { Missing, Unreachable } from "./problem";
import { SearchPage } from "./search";
import { WebsitesPage } from "./websites";
import { SettingsPage } from "./settings";
import { StatesPage } from "./states";
import { UpdatesPage } from "./updates";

const NAV = [["/apps", "Apps"], ["/websites", "Websites"], ["/updates", "Updates"], ["/settings", "Settings"]] as const;
const SAY = { idle: "", listen: "", search: "Searching", found: "Results ready", none: "No results", offline: "Offline" };

function page(url: URL): JSX.Element {
  const [, first = "", ...rest] = url.pathname.split("/").map((p) => { try { return decodeURIComponent(p); } catch { return p; } });
  const one = rest.length === 1 && rest[0] ? rest[0] : null;
  if (first === "") return <HomePage />;
  if (first === "apps" && !rest.length) return <AppsPage />;
  if (first === "app" && one) return <AppPage key={one} id={one} />;
  // The page was called Services in 0.1.1 and before.
  if ((first === "websites" || first === "services") && !rest.length) return <WebsitesPage />;
  if (first === "updates" && !rest.length) return <UpdatesPage />;
  if (first === "settings" && !rest.length) return <SettingsPage />;
  if (first === "search" && !rest.length) return <SearchPage />;
  if (first === "read" && rest.length > 1) return <ArticlePage key={url.pathname} library={rest[0]!} path={rest.slice(1).join("/")} />;
  if (first === "docs" && rest.length > 1) return <DocPage key={url.pathname} app={rest[0]!} path={rest.slice(1).join("/")} />;
  if (first === "mote") return <StatesPage />;
  return <Missing />;
}

export function Shell(): JSX.Element {
  const url = useAddress(), shop = useCatalogue(), offline = useOffline(), mote = useMoteState();
  const main = useRef<HTMLElement>(null);
  const [newer, setNewer] = useState(updateReady());
  useEffect(() => onUpdate(() => setNewer(true)), []);
  // After a link, the focus goes to the new page, so a keyboard or a screen reader continues there.
  useEffect(() => { if (takeLanding() && url.pathname !== "/search" && !document.activeElement?.closest("[role=search]")) main.current?.focus({ preventScroll: true }); }, [url.pathname]);
  const front = url.pathname === "/";
  const reading = /^\/(read|docs)\//.test(url.pathname);
  return (
    <>
      <a class="skip" href="#main">Skip to content</a>
      <header class={front ? "wrap top front" : "wrap top"}>
        <A class="word" to="/" aria-label="Mote, home">Mote</A>
        {front && <Mote grid={45} class="big" />}
        <SearchBox still={reading} mascot={!front} />
        <nav class="nav" aria-label="Main">
          {NAV.map(([to, name]) => <A key={to} to={to} aria-current={url.pathname === to || (to === "/apps" && url.pathname.startsWith("/app/")) ? "page" : undefined}>{name}</A>)}
        </nav>
        <span class="say" role="status">{SAY[mote]}</span>
      </header>
      {offline && shop && <p class="wrap strip" role="status">Offline. This is the catalogue from {shop.syncedAt ? time(shop.syncedAt) : "the last visit"}. Downloads and the library need a connection to Mote.</p>}
      <main id="main" ref={main} tabIndex={-1} class="wrap">
        {shop || url.pathname === "/mote" ? page(url) : catalogue.failed ? <Unreachable /> : <div class="waiting" role="status"><span class="say">Loading</span></div>}
      </main>
      <footer class="wrap foot mono">
        <span>Mote {shop?.appVersion ?? ""}</span>
        {newer && <button class="more" type="button" onClick={applyUpdate}>Load the new version</button>}
        <span>{shop?.syncedAt ? `Synced with GitHub ${time(shop.syncedAt)}` : "Not synced with GitHub yet"}</span>
      </footer>
    </>
  );
}
