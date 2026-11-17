import { expect, test } from "@playwright/test";
import { collectErrors, expectNoAppError, SECTIONS, setLocale, waitForCharts } from "./helpers";

/** Every section renders its heading, its live data and its charts, with no app errors; a full-page
 *  screenshot of each, light and dark, is written to test-results/screens for layout review. */
for (const theme of ["dark", "light"] as const) {
  test.describe(`every page (${theme})`, () => {
    test.beforeEach(async ({ page }) => {
      await page.addInitScript((th) => localStorage.setItem("pip-theme", th), theme);
    });
    for (const s of SECTIONS) {
      test(`${s.path} renders`, async ({ page }) => {
        const errors = collectErrors(page);
        await page.goto(s.path);
        await expect(page.getByRole("heading", { level: 1 })).toContainText(s.uk);
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        // the page's data arrived: no spinner left and no error banner
        await expect(page.getByRole("status").filter({ hasText: /…/ })).toHaveCount(0, { timeout: 120_000 });
        await expectNoAppError(page);
        if (!["/registers", "/workspace"].includes(s.path)) await waitForCharts(page);
        await page.screenshot({ path: `test-results/screens/${theme}${s.path === "/" ? "/overview" : s.path}.png`, fullPage: true });
        expect(errors, errors.join("\n")).toEqual([]);
      });
    }
  });
}

test("English interface and English data values", async ({ page }) => {
  await setLocale(page, "en", true);
  const calls: string[] = [];
  page.on("request", (r) => r.url().includes("/api/v1/") && calls.push(r.url()));
  await page.goto("/linked-bidders");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Linked bidders on the same lot");
  await expect(page.getByText("lots to review")).toBeVisible();
  await expect.poll(() => calls.some((u) => u.includes("/linked-bidders") && u.includes("en=true"))).toBe(true);
  await page.getByRole("button", { name: "Data in English" }).click();
  await expect.poll(() => calls.some((u) => u.includes("/linked-bidders") && !u.includes("en=true"))).toBe(true);
  await page.reload();
  await expect(page.getByRole("button", { name: "Data in Ukrainian" })).toBeVisible();
});

test("language switch persists across navigation", async ({ page }) => {
  await page.goto("/models");
  await page.getByRole("button", { name: "ENG" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("How well the models work");
  await page.getByRole("link", { name: "AMCU check" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Full AMCU history for every bidder");
  await page.getByRole("button", { name: "УКР" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Повна історія АМКУ для кожного учасника");
});
