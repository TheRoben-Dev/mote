import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// The second server in playwright.config.ts: it has a stand-in login server, which lets everyone in as Roben.
test.use({ baseURL: "http://127.0.0.1:8432" });

test("a guest uses Mote without signing in, and only Settings asks", async ({ page }) => {
  await page.goto("/app/nightgrid");
  await expect(page.locator(".act .btn")).toContainText("Download for");
  await page.getByRole("link", { name: "Settings" }).click();
  await expect(page.getByText("You're using Mote as a guest")).toBeVisible();
  expect((await new AxeBuilder({ page: page as never }).analyze()).violations.map((v) => v.id)).toEqual([]);
});

test("the admin signs in and out, also when the service worker answers for pages", async ({ page }) => {
  await page.goto("/settings");
  await page.evaluate(() => navigator.serviceWorker.ready);
  await page.reload();
  await page.getByRole("link", { name: "Sign in" }).click();
  await expect(page.getByText("Signed in as Roben")).toBeVisible();
  await expect(page.getByRole("heading", { name: "App files" })).toBeVisible();
  expect(new URL(page.url()).pathname).toBe("/settings");
  expect((await new AxeBuilder({ page: page as never }).analyze()).violations.map((v) => v.id)).toEqual([]);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByText("You're using Mote as a guest")).toBeVisible();
  await expect(page.getByRole("heading", { name: "App files" })).toHaveCount(0);
});

test("a sign-in that went wrong says so", async ({ page }) => {
  await page.goto("/login/callback?state=x&code=y");
  await expect(page.getByRole("alert")).toContainText("Signing in didn't work");
});
