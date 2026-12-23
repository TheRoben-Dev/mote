import type { JSX } from "preact";
import { useEffect } from "preact/hooks";
import { Mote, setMote } from "../core/mote";
import { A } from "../core/router";
import { catalogue } from "../core/store";
import { useTitle } from "../core/ui";

export function Missing(): JSX.Element {
  useTitle("Not found");
  return <section class="empty"><h1 class="h1">There is nothing at this address</h1><p class="sub">The page may have moved, or the app was removed.</p><A class="btn" to="/apps">All apps</A></section>;
}

/** No server and nothing saved. One of the few places with the large Mote. */
export function Unreachable(): JSX.Element {
  useTitle("Offline");
  useEffect(() => { setMote("offline"); return () => setMote("idle"); }, []);
  return (
    <section class="alone">
      <Mote grid={45} />
      <h1 class="h1">Mote can't be reached</h1>
      <p class="sub">Check that this device is connected to Tailscale. Nothing has been saved here yet, so there is no catalogue to show.</p>
      <button class="btn" type="button" onClick={() => void catalogue.load()}>Try again</button>
    </section>
  );
}
