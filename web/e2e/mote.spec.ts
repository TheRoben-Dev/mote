import AxeBuilder from "@axe-core/playwright";
import { connect, createServer, type AddressInfo, type Socket } from "node:net";
import { expect, test, type Page } from "@playwright/test";

const box = (page: Page) => page.getByRole("combobox", { name: "Search everything" });
const active = (page: Page): Promise<string> => page.evaluate(() => document.activeElement?.textContent ?? "");
const device = async (page: Page, id: string): Promise<void> => { await page.addInitScript((d) => localStorage.setItem("mote.device", d), id); };

const PAGES = ["/", "/apps", "/app/nightgrid", "/app/library-hub", "/app/lightcone-tv", "/app/photon-orchestrator", "/websites", "/updates", "/settings", "/search?q=lightcone", "/search?q=glacier", "/search?q=qqqqzzz", "/read/wikipedia-en/Glacier", "/docs/trailnet/README.md", "/mote", "/nothing/here"];
for (const path of PAGES) {
  test(`${path} has no errors, no accessibility problems and nothing outside a phone's screen`, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => { if (m.type() === "error" && !m.text().includes("404")) errors.push(m.text()); });
    await page.goto(path);
    await expect(page.locator("main h1").first()).toBeAttached();
    await page.waitForLoadState("networkidle");
    const found = await new AxeBuilder({ page: page as never }).analyze();
    expect(found.violations.map((v) => `${v.id}: ${v.nodes.slice(0, 3).map((n) => n.html.slice(0, 160)).join(" | ")}`)).toEqual([]);
    for (const [width, height] of [[390, 844], [1280, 800]] as const) {
      await page.setViewportSize({ width, height });
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), `${width} wide`).toBeLessThanOrEqual(0);
    }
    expect(errors).toEqual([]);
  });
}

test("the main button fits the device, and the choice is remembered", async ({ page }) => {
  await page.goto("/app/nightgrid");
  await expect(page.locator(".act .btn")).toContainText("Download for Linux");
  await page.getByRole("button", { name: "Change" }).click();
  await page.getByRole("dialog").getByRole("button", { name: /^Mac/ }).click();
  await expect(page.locator(".act .btn")).toContainText("Download for Mac");
  await page.reload();
  await expect(page.locator(".act .btn")).toContainText("Download for Mac");
  await expect(page.locator(".act .btn")).toHaveAttribute("href", /^\/files\/nightgrid\/[\d.]+\/Nightgrid_[\d.]+_aarch64\.dmg$/);
  await page.goto("/app/scanline");
  await expect(page.locator(".act")).toContainText("Scanline doesn't run on a Mac");
  await expect(page.locator(".act")).toContainText("It runs on Linux");
});

test("a download is noted for this browser, and shows the first-launch steps", async ({ page }) => {
  await device(page, "mac");
  await page.goto("/app/nightgrid");
  await expect(page.getByText("Last downloaded on this device")).toHaveCount(0);
  const [download] = await Promise.all([page.waitForEvent("download"), page.locator(".act .btn").click()]);
  expect(download.suggestedFilename()).toMatch(/^Nightgrid_.*\.dmg$/);
  await download.cancel();
  await expect(page.locator(".started")).toContainText("First launch on a Mac");
  await expect(page.getByText("Last downloaded on this device")).toBeVisible();
  await expect(page.locator("body")).not.toContainText(/\bInstalled\b/);
});

test("older versions can be downloaded from this server", async ({ page }) => {
  await page.goto("/app/nightgrid");
  await expect(page.locator(".version .where", { hasText: "On this server" })).toHaveCount(3);
  await page.locator(".version summary").nth(2).click();
  const link = page.locator(".version").nth(2).getByRole("link", { name: /Get Mac/ });
  await expect(link).toHaveAttribute("href", /^\/files\/nightgrid\//);
});

test("Linux gets one line to paste, and restarting Steam is a choice", async ({ page }) => {
  await device(page, "steamdeck");
  await page.goto("/app/lightcone");
  const line = page.locator(".install code[tabindex]");
  await expect(line).toHaveText(/^curl -fsSL http:\/\/127\.0\.0\.1:8431\/install\/lightcone \| bash$/);
  await page.getByLabel(/Restart Steam afterwards/).check();
  await expect(line).toHaveText(/\| bash -s -- --restart-steam$/);
});

test("a TV app has a short address and a code", async ({ page }) => {
  await device(page, "phone");
  await page.goto("/app/lightcone-tv");
  await expect(page.locator(".short")).toHaveText("127.0.0.1:8431/d/lightcone-tv");
  await expect(page.getByRole("img", { name: /QR code/ })).toBeVisible();
});

test("websites are one click away on the home page, whether they are up or not", async ({ page }) => {
  for (const path of ["/", "/websites", "/services"]) {
    await page.goto(path);
    for (const [name, state] of [["Plex", "Up"], ["Fireshare", "Down"], ["Paperless", "Up"], ["Lightcone Server", "Unknown"], ["NAS", "Unknown"]] as const) {
      const link = page.locator("a.site", { hasText: name }).first();
      await expect(link).toHaveAttribute("href", /^http:/);
      await expect(link).toHaveAttribute("target", "_blank");
      await expect(link).toHaveAccessibleName(new RegExp(`^${name} ?, .+\\.test.*, ${state}.*, opens in a new tab$`));
    }
  }
});

test("a website that was removed from the server is only named on the Websites page", async ({ page }) => {
  await page.goto("/websites");
  await expect(page.getByText("No longer on the server: Old Wiki")).toBeVisible();
  await expect(page.locator("a.site", { hasText: "Old Wiki" })).toHaveCount(0);
  await page.goto("/");
  await expect(page.locator("a.site", { hasText: "Paperless" })).toBeVisible();
  await expect(page.getByText("Old Wiki")).toHaveCount(0);
});

test("the home page has the search, the websites and the downloads on the first screen", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/");
  await expect(box(page)).toBeInViewport();
  for (const name of ["Plex", "NAS"]) await expect(page.locator("a.site", { hasText: name })).toBeInViewport({ ratio: 1 });
  await expect(page.locator(".line").nth(3)).toBeInViewport({ ratio: 1 });
  // A website's own icon, with a light square behind a black one. One without an icon gets its first letter.
  await expect(page.locator("a.site", { hasText: "Plex" }).locator("img")).toHaveClass("icon");
  await expect(page.locator("a.site", { hasText: "Portainer" }).locator("img")).toHaveClass("icon plate");
  await expect(page.locator("a.site", { hasText: "NAS" }).locator(".letter")).toHaveText("N");
});

test("typing shows apps at once, and articles never move them", async ({ page }) => {
  await page.route("**/api/suggest*", async (route) => { await new Promise((r) => setTimeout(r, 600)); await route.continue(); });
  await page.goto("/");
  await page.keyboard.press("/");
  await expect(box(page)).toBeFocused();
  await page.keyboard.type("gla");
  const every = page.getByRole("option", { name: /Search everything for/ });
  await expect(every).toBeVisible();
  const before = await every.boundingBox(), list = await page.getByRole("listbox").boundingBox();
  await expect(page.getByRole("option", { name: /^Glacier/ })).toBeVisible();
  expect(await every.boundingBox()).toEqual(before);
  expect((await page.getByRole("listbox").boundingBox())!.height).toBe(list!.height);
});

test("from a query to an article and back, with the keyboard only", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Control+k");
  await page.keyboard.type("glacier");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/search\?q=glacier$/);
  await expect(page.locator(".best h2")).toHaveText("Glacier");
  await expect.poll(() => active(page)).toBe("Glacier");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("ArrowDown");
  const title = await page.evaluate(() => document.activeElement!.querySelector("h3")!.textContent);
  const y = await page.evaluate(() => scrollY);
  await expect(page.locator(".prev h2")).toHaveText(title!);
  await page.keyboard.press("Enter");
  await expect(page.locator(".prose h1")).toHaveText(title!);
  await page.goBack();
  await expect.poll(() => page.evaluate(() => document.activeElement?.querySelector("h3")?.textContent)).toBe(title);
  expect(Math.abs(await page.evaluate(() => scrollY) - y)).toBeLessThan(3);
  await page.keyboard.press("Escape");
  await expect(box(page)).toBeFocused();
});

test("the back link returns to the same place after several articles", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 500 });
  await page.goto("/search?q=glacier");
  await page.getByRole("button", { name: "Load more" }).click();
  await expect(page).toHaveURL(/page=2/);
  await expect.poll(() => page.locator("a.res").count()).toBeGreaterThan(12);
  const link = page.locator("a.res").nth(12);
  await link.scrollIntoViewIfNeeded();
  const y = await page.evaluate(() => scrollY);
  expect(y).toBeGreaterThan(300);
  await link.click();
  await expect(page.locator(".prose h1")).toBeVisible();
  await page.goto("/search?q=glacier&page=2").catch(() => undefined);
  await page.goBack();
  await page.getByRole("link", { name: "Back to results for “glacier”" }).click();
  await expect(page).toHaveURL(/page=2/);
  await expect.poll(() => page.evaluate(() => scrollY)).toBeGreaterThan(y - 3);
});

test("links stay in the reader, contents follow, references open", async ({ page }) => {
  await page.goto("/read/wikipedia-en/Glacier");
  await page.locator(".art > .toc").getByRole("link", { name: "Motion" }).click();
  await expect(page.locator(".art > .toc a[aria-current]")).toHaveText(/Motion|See also|References/);
  await expect(page.locator("details.refs")).not.toHaveAttribute("open", "");
  await page.locator(".text .ref a").first().click();
  await expect(page.locator("details.refs")).toHaveAttribute("open", "");
  await expect(page).toHaveURL(/#cite_note-1$/);
  await page.evaluate(() => scrollTo(0, 0));
  await page.locator(".text a", { hasText: /^ice$/ }).first().hover();
  await expect(page.locator(".peek")).toContainText("Ice is water that is frozen");
  await page.locator(".text a", { hasText: /^ice$/ }).first().click();
  await expect(page.locator(".prose h1")).toHaveText("Ice");
  await expect(page.locator(".prose a.ext, .prose a[target=_blank]").first()).toHaveAttribute("rel", /noopener/);
});

test("find in article counts, steps and closes", async ({ page }) => {
  await page.goto("/read/wikipedia-en/Glacier");
  await page.getByRole("button", { name: "Find in article" }).click();
  await page.keyboard.type("glacial ice");
  await expect(page.locator(".find [role=status]")).toHaveText("1 of 1");
  await page.getByRole("textbox", { name: "Find in article" }).fill("glacier");
  await expect(page.locator(".find [role=status]")).toHaveText(/^1 of (?!1$)\d+$/);
  await page.keyboard.press("Enter");
  await expect(page.locator(".find [role=status]")).toHaveText(/^2 of/);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "Find in article" })).toBeFocused();
});

test("nothing found offers close titles", async ({ page }) => {
  await page.goto("/search?q=glacierz");
  await expect(page.getByRole("heading", { name: "No results" })).toBeVisible();
  await expect(page.locator(".close a").first()).toContainText("Glacier");
});

test("with the library off, everything else still works", async ({ page }) => {
  await page.route(/\/api\/(search\/wikipedia|suggest)/, (route) => route.fulfill({ status: 503, json: { error: "library_offline" } }));
  await page.goto("/search?q=lightcone");
  await expect(page.locator(".best h2")).toHaveText("Lightcone");
  await expect(page.getByText("The library is off or restarting.")).toBeVisible();
  await expect(page.locator("a.res").first()).toBeVisible();
});

test("a slow library says so, and is left alone when the query changes", async ({ page }) => {
  const dropped: string[] = [];
  page.on("requestfailed", (r) => dropped.push(r.url()));
  await page.route(/\/api\/search\/wikipedia.*q=lightcone/, async (route) => { await new Promise((r) => setTimeout(r, 9000)); await route.abort().catch(() => undefined); });
  await page.goto("/search?q=lightcone");
  await expect(page.getByText("Still searching Wikipedia.")).toBeVisible({ timeout: 8000 });
  await box(page).fill("glacier");
  await expect(page.locator(".best h2")).toHaveText("Glacier");
  expect(dropped.some((u) => u.includes("q=lightcone"))).toBe(true);
});

test("offline shows the last catalogue and says so", async ({ page, baseURL }) => {
  // A line to the server that can be cut. Playwright's own offline switch doesn't reach the service worker.
  const open = new Set<Socket>(), target = Number(new URL(baseURL!).port);
  const line = createServer((from) => {
    const to = connect(target, "127.0.0.1");
    for (const s of [from, to]) { open.add(s); s.on("error", () => undefined).on("close", () => { open.delete(s); from.destroy(); to.destroy(); }); }
    from.pipe(to).pipe(from);
  });
  await new Promise<void>((done) => line.listen(0, "127.0.0.1", done));
  await page.goto(`http://127.0.0.1:${(line.address() as AddressInfo).port}/`);
  await page.evaluate(() => navigator.serviceWorker.ready);
  await page.reload();
  await expect(page.getByRole("heading", { name: "Recent updates" })).toBeVisible();
  await page.waitForLoadState("networkidle");
  line.close();
  for (const s of open) s.destroy();
  await page.reload();
  await expect(page.getByText(/^Offline\. This is the catalogue from/)).toBeVisible();
  await expect(page.getByRole("heading", { name: "Nightgrid" })).toBeVisible();
  await box(page).fill("savefile");
  await expect(page.getByRole("option", { name: /Savefile/ }).first()).toBeVisible();
});

test("reduced motion keeps Mote still", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  const picture = (): Promise<string> => page.locator("canvas.big").evaluate((c) => (c as HTMLCanvasElement).toDataURL());
  await page.waitForLoadState("networkidle");
  const before = await picture();
  await page.waitForTimeout(1200);
  expect(await picture()).toBe(before);
});

test("Mote doesn't move while an article is read", async ({ page }) => {
  await page.goto("/read/wikipedia-en/Glacier");
  await expect(page.locator(".prose h1")).toBeVisible();
  const picture = (): Promise<string> => page.locator("header canvas").evaluate((c) => (c as HTMLCanvasElement).toDataURL());
  await page.waitForTimeout(300);
  const before = await picture();
  await page.waitForTimeout(1200);
  expect(await picture()).toBe(before);
  await box(page).focus();
  await expect.poll(picture).not.toBe(before);
});

test("arrow keys alone reach an app", async ({ page }) => {
  await page.goto("/apps");
  await expect(page.locator(".app").first()).toBeVisible();
  for (let i = 0; i < 12 && !(await page.evaluate(() => document.activeElement?.closest(".app"))); i++) await page.keyboard.press("ArrowDown");
  expect(await page.evaluate(() => document.activeElement?.closest(".app") !== null)).toBe(true);
  await page.keyboard.press("ArrowRight");
  expect(await page.evaluate(() => document.activeElement?.closest(".app") !== null)).toBe(true);
});
