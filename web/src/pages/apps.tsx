import type { JSX } from "preact";
import { works } from "../core/device";
import { count } from "../core/format";
import { navigate, useAddress } from "../core/router";
import { useCatalogue, useDevice, useServices } from "../core/store";
import { AppRow, DeviceButton, Head, useTitle } from "../core/ui";
import { order } from "./home";

/** Every app, by category and device. Both choices are in the address, so Back and bookmarks work. */
export function AppsPage(): JSX.Element | null {
  useTitle("Apps");
  const shop = useCatalogue(), on = useDevice(), services = useServices() ?? [], url = useAddress();
  if (!shop) return null;
  const category = url.searchParams.get("category"), only = url.searchParams.get("device") === "this";
  const main = shop.apps.filter((a) => !a.parent), kinds = Object.keys(shop.categories).filter((c) => main.some((a) => a.category === c));
  const go = (c: string | null, here: boolean): void => {
    const q = new URLSearchParams();
    if (c) q.set("category", c);
    if (here) q.set("device", "this");
    navigate(`/apps${q.size ? `?${q}` : ""}`, true);
  };
  const shown = main.filter((a) => (!category || a.category === category) && (!only || works(a, on, services))).sort(order);
  return (
    <>
      <Head level="h1" title="Apps"><DeviceButton>{`This is a ${on.word}`}</DeviceButton></Head>
      <div class="filters" role="group" aria-label="Categories">
        <button type="button" aria-pressed={!category} onClick={() => go(null, only)}>All<span>{count(main.length)}</span></button>
        {kinds.map((c) => <button key={c} type="button" aria-pressed={category === c} onClick={() => go(c, only)}>{shop.categories[c]}<span>{count(main.filter((a) => a.category === c).length)}</span></button>)}
        <label class="only"><input type="checkbox" checked={only} onChange={(e) => go(category, e.currentTarget.checked)} />Only for this device</label>
      </div>
      <h2 class="say">{category ? shop.categories[category] : "All apps"}</h2>
      {shown.length ? <ul class="apps">{shown.map((a) => <AppRow key={a.id} app={a} />)}</ul> : <p class="sub nothing">No app here runs on a {on.word}.</p>}
    </>
  );
}
