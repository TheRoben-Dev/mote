import type { JSX } from "preact";
import { useState } from "preact/hooks";
import { useCatalogue, useLoad } from "../core/store";
import type { Update } from "../core/types";
import { Head, explain, useTitle } from "../core/ui";
import { UpdateRow } from "./home";

export function UpdatesPage(): JSX.Element | null {
  useTitle("Updates");
  const shop = useCatalogue(), { value, error } = useLoad<{ updates: Update[] }>("/api/updates", 300_000);
  const [shown, more] = useState(40);
  if (!shop) return null;
  const apps = new Map(shop.apps.map((a) => [a.id, a])), all = (value?.updates ?? []).filter((u) => apps.has(u.app)), months = new Map<string, Update[]>();
  for (const u of all.slice(0, shown)) {
    const month = new Date(u.date).toLocaleDateString("en-GB", { month: "long", year: "numeric" });
    months.set(month, [...months.get(month) ?? [], u]);
  }
  return (
    <>
      <Head level="h1" title="Updates" />
      {error && !value && <p class="sub nothing">{explain(error)}</p>}
      {[...months].map(([month, list]) => (
        <section class="sec first" key={month}><Head title={month} /><ul class="ups">{list.map((u) => <UpdateRow key={`${u.app}${u.version}`} update={u} app={apps.get(u.app)!} />)}</ul></section>
      ))}
      {all.length > shown && <button class="btn after" type="button" onClick={() => more(shown + 40)}>Show older updates</button>}
    </>
  );
}
