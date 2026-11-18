import { expect, test } from "@playwright/test";
import { expectNoHorizontalScroll, SECTIONS } from "./helpers";

/** Phone layout (Pixel 7): every page fits the width, the menu is a drawer, screenshots for review. */
for (const s of SECTIONS) {
  test(`mobile ${s.path}`, async ({ page }) => {
    await page.goto(s.path);
    await expect(page.getByRole("heading", { level: 1 })).toContainText(s.uk);
    await expect(page.getByRole("status").filter({ hasText: /…/ })).toHaveCount(0, { timeout: 120_000 });
    await page.waitForTimeout(800);
    await expectNoHorizontalScroll(page);
    await page.screenshot({ path: `test-results/screens/mobile${s.path === "/" ? "/overview" : s.path}.png`, fullPage: true });
  });
}

test("mobile menu drawer opens, navigates, closes", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Меню" }).click();
  await page.locator("aside:visible").getByRole("link", { name: "Рентген тендера" }).click();
  await expect(page).toHaveURL(/\/xray$/);
  await expect(page.getByRole("button", { name: "Закрити меню" })).toHaveCount(0);
});
