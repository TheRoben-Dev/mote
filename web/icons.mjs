// Draws the icons from Mote's own drawing: node icons.mjs. The results are in public/ and only change when the drawing does.
import { writeFileSync } from "node:fs";
import { chromium } from "@playwright/test";
import { createServer } from "vite";

// For 16 px: four flat faces of the closed crystal, and the red mote beside it. No dots, because they would blur into grey.
const small = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path fill="#050506" d="M0 0h16v16H0z"/>
<path fill="#ECEAE5" d="M8 1 3.5 8H7.4z"/><path fill="#9A9893" d="M8 1 7.4 8H12.500z"/><path fill="#6F6D68" d="M3.500 8H7.4L8 15z"/><path fill="#45443F" d="M7.4 8H12.500L8 15z"/><path fill="#E3263C" d="M13 1h2v2h-2z"/></svg>\n`.replaceAll(".500", ".5");
writeFileSync("public/icon.svg", small);

const server = await createServer({ server: { port: 5199 }, logLevel: "error" });
await server.listen();
const browser = await chromium.launch();
const page = await browser.newPage();
await page.goto("http://localhost:5199/icon.svg");
for (const [name, size, room] of [["icon-192", 192, 0.88], ["icon-512", 512, 0.88], ["icon-mask", 512, 0.66], ["apple-touch-icon", 180, 0.8]]) {
  const data = await page.evaluate(async ([size, room]) => {
    const { Crystal } = await import("/src/core/mesh.ts");
    const crystal = new Crystal(17);
    crystal.state = "found";
    crystal.since = -9;
    crystal.step(1, 0, true);
    const { light, mote } = crystal.frame(1), canvas = new OffscreenCanvas(size, size), x = canvas.getContext("2d");
    x.fillStyle = "#050506";
    x.fillRect(0, 0, size, size);
    const p = size * room / 17, edge = size * (1 - room) / 2;
    for (let i = 0; i < 289; i++) {
      const red = i === mote, r = red ? 0.5 : 0.47 * Math.sqrt(light[i]);
      if (!red && light[i] < 0.04) continue;
      x.fillStyle = red ? "#e3263c" : "#eceae5";
      x.beginPath();
      x.arc(edge + (i % 17 + 0.5) * p, edge + (Math.floor(i / 17) + 0.5) * p, p * r, 0, 7);
      x.fill();
    }
    const blob = await canvas.convertToBlob();
    return [...new Uint8Array(await blob.arrayBuffer())];
  }, [size, room]);
  writeFileSync(`public/${name}.png`, Buffer.from(data));
}
await browser.close();
await server.close();
