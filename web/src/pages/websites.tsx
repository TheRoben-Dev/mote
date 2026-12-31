import type { JSX } from "preact";
import { useGone, useServiceProblems, useServices } from "../core/store";
import { Head, Sites, useTitle } from "../core/ui";

export function WebsitesPage(): JSX.Element {
  useTitle("Websites");
  const services = useServices(), problems = useServiceProblems(), gone = useGone();
  const mine = services?.filter((s) => s.group === "mine") ?? [], other = services?.filter((s) => s.group !== "mine") ?? [];
  return (
    <>
      <Head level="h1" title="Websites" />
      {problems.map((p) => <p key={p} class="warn">{p}</p>)}
      {services?.length === 0 && <p class="sub nothing">None were found yet. Mote lists what Caddy serves, and services.ini on the server adds others.</p>}
      {mine.length > 0 && <section class="sec first"><Head title="My websites" /><Sites services={mine} full /></section>}
      {other.length > 0 && <section class="sec"><Head title="Also on the network" /><Sites services={other} full /></section>}
      {gone.length > 0 && <p class="sub nothing">No longer on the server: {gone.join(", ")}. A website shows up again when it's back.</p>}
    </>
  );
}
