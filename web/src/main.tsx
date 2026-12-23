import { render } from "preact";
import "@fontsource/instrument-serif/latin.css";
import "@fontsource/instrument-serif/latin-ext.css";
import "@fontsource/instrument-serif/latin-italic.css";
import "@fontsource-variable/inter/wght.css";
import "@fontsource-variable/inter/wght-italic.css";
import "@fontsource-variable/jetbrains-mono/wght.css";
import "./styles.css";
import { startArrows } from "./core/arrows";
import { start } from "./core/store";
import { register } from "./core/updates";
import { Shell } from "./pages/shell";

register();
start();
startArrows();
render(<Shell />, document.getElementById("app")!);
