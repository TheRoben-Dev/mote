import type { JSX } from "preact";
import { useServiceProblems, useServices } from "../core/store";
import type { Service } from "../core/types";
import { Head, OpenLink, Status, lastCheck, useTitle } from "../core/ui";

function Row({ service: s }: { service: Service }): JSX.Element {
  return (
    <li class="svc">
      <div><h3 class="h3">{s.name}</h3>{s.text && <p class="sub">{s.text}</p>}</div>
      <div class="how"><Status service={s} /><p class="mono">{lastCheck(s)}</p></div>
      <p class="mono ms">{s.ms !== null ? `${s.ms} ms` : ""}</p>
      <OpenLink service={s} />
    </li>
  );
}
export function ServicesPage(): JSX.Element {
  useTitle("Services");
  const services = useServices(), problems = useServiceProblems();
  const mine = services?.filter((s) => s.group === "mine") ?? [], other = services?.filter((s) => s.group !== "mine") ?? [];
  return (
    <>
      <Head level="h1" title="Services" />
      {problems.map((p) => <p key={p} class="warn">{p}</p>)}
      {services?.length === 0 && <p class="sub nothing">None are set up yet. They go in services.ini on the server, and docs/DEPLOY.md shows how.</p>}
      {mine.length > 0 && <section class="sec first"><Head title="My services" /><ul>{mine.map((s) => <Row key={s.id} service={s} />)}</ul></section>}
      {other.length > 0 && <section class="sec"><Head title="Also on the network" /><ul>{other.map((s) => <Row key={s.id} service={s} />)}</ul></section>}
      <p class="sub tail">Mote only looks and opens. To start or stop a service, use Nightgrid.</p>
    </>
  );
}
