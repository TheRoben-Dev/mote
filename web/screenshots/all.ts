import { test } from "@playwright/test";

const SIZES = { phone: [390, 844, 3], handheld: [1280, 800, 1], laptop: [1440, 900, 2], tv: [3840, 2160, 1] } as const;
const PAGES = {
  home: "/", apps: "/apps", app: "/app/nightgrid", "linux-app": "/app/lightcone", "tv-app": "/app/lightcone-tv", plugins: "/app/library-hub", websites: "/websites", updates: "/updates", settings: "/settings",
  "search-app": "/search?q=lightcone", "search-article": "/search?q=glacier", "search-nothing": "/search?q=qqqqzzz", article: "/read/wikipedia-en/Glacier", docs: "/docs/trailnet/README.md", mote: "/mote",
};
const DEVICE = { phone: "phone", handheld: "steamdeck", laptop: "mac", tv: "linux" };

for (const [size, [width, height, deviceScaleFactor]] of Object.entries(SIZES)) {
  test(size, async ({ browser, baseURL }) => {
    test.setTimeout(120_000);
    const context = await browser.newContext({ baseURL: baseURL!, viewport: { width, height }, deviceScaleFactor, serviceWorkers: "block" });
    await context.addInitScript((d) => localStorage.setItem("mote.device", d), DEVICE[size as keyof typeof DEVICE]);
    for (const [name, path] of Object.entries(PAGES)) {
      const page = await context.newPage();
      await page.goto(path);
      await page.waitForLoadState("networkidle");
      // Long enough for Mote to settle.
      await page.waitForTimeout(900);
      await page.screenshot({ path: `screenshots/out/${size}/${name}.png` });
      await page.close();
    }
    await context.close();
  });
}
