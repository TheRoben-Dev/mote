import type { JSX } from "preact";
import type { State } from "../core/mesh";
import { Mote } from "../core/mote";
import { Head, useTitle } from "../core/ui";

const STATES: [State, string, string][] = [
  ["idle", "Idle", "Turns slowly. About every eight seconds the halves part and the eye looks out."],
  ["listen", "Typing", "The eye stays on the text. The red mote locks beside it."],
  ["search", "Searching", "The halves turn against each other. The mote circles fast."],
  ["found", "Found", "The missing pieces fill in and the crystal locks solid."],
  ["none", "Nothing found", "One straight line, with scan lines checking above and below."],
  ["offline", "Offline", "Faint outlines only. No eye, no mote."],
];
/** Every state side by side, at /mote. Nothing links here: it's for looking at the drawing, and for the screenshots that check it. */
export function StatesPage(): JSX.Element {
  useTitle("Six states");
  return (
    <>
      <Head level="h1" title="Mote in six states" />
      <ul class="apps states">
        {STATES.map(([state, name, text]) => (
          <li key={state}><Mote grid={45} state={state} /><div class="small"><Mote grid={17} state={state} /><div><h2 class="h3">{name}</h2><p class="sub">{text}</p></div></div></li>
        ))}
      </ul>
    </>
  );
}
