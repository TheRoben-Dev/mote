import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import preact from "@preact/preset-vite";
import { build, defineConfig, type Plugin } from "vite";

const here = import.meta.dirname;
const dist = resolve(here, process.env.MOTE_DIST ?? "dist");

/** Builds the service worker last, with the exact list of files this version consists of. */
function serviceWorker(): Plugin {
  let files: string[] = [];
  return {
    name: "mote-sw",
    apply: "build",
    writeBundle(_, bundle) {
      files = Object.keys(bundle).filter((f) => !f.endsWith(".map"));
    },
    async closeBundle() {
      const pub = readdirSync(resolve(here, "public"));
      const list = [...new Set([...files, ...pub])].filter((f) => f !== "index.html" && !f.endsWith(".woff")).sort();
      const hash = createHash("sha256");
      for (const f of ["index.html", ...list]) hash.update(f).update(readFileSync(resolve(dist, f)));
      await build({
        configFile: false,
        logLevel: "warn",
        define: {
          __FILES__: JSON.stringify(["/", ...list.map((f) => `/${f}`)]),
          __BUILD__: JSON.stringify(hash.digest("hex").slice(0, 12)),
        },
        build: {
          outDir: dist,
          emptyOutDir: false,
          copyPublicDir: false,
          lib: { entry: resolve(here, "src/sw.ts"), formats: ["iife"], name: "sw", fileName: () => "sw.js" },
        },
      });
    },
  };
}

const server = "http://127.0.0.1:8430";
export default defineConfig({
  plugins: [preact(), serviceWorker()],
  build: { target: "es2023", assetsInlineLimit: 0, outDir: dist, emptyOutDir: true },
  server: { proxy: Object.fromEntries(["/api", "/files", "/install", "/d/", "/pictures", "/health"].map((p) => [p, server])) },
  test: { include: ["tests/**/*.test.ts"] },
} as Parameters<typeof defineConfig>[0]);
