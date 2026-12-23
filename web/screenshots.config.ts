import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

/** `npx playwright test -c screenshots.config.ts` writes every page at every size to screenshots/. */
export default defineConfig({ ...base, testDir: "screenshots", testMatch: "all.ts", workers: 2 });
