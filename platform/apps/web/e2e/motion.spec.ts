import { expect, test } from "@playwright/test";

test.describe("scroll-triggered animation", () => {
  test("sections reveal as they enter the viewport; the story pins and advances", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    // the story is pinned by GSAP ScrollTrigger: step 1 is current at first
    await page.getByRole("heading", { name: "Як виглядає інсценована конкуренція" }).scrollIntoViewIfNeeded();
    await page.mouse.wheel(0, 900);
    await page.waitForTimeout(600);
    const opacities = await page.locator("ol li").evaluateAll((els) => els.map((e) => Number(getComputedStyle(e).opacity)));
    expect(opacities.filter((o) => o === 1).length).toBe(1);
    await page.mouse.wheel(0, 1400);
    await page.waitForTimeout(800);
    const later = await page.locator("ol li").evaluateAll((els) => els.findIndex((e) => Number(getComputedStyle(e).opacity) === 1));
    expect(later).toBeGreaterThan(0);
    // a panel far below starts hidden and becomes opaque once scrolled to
    const panel = page.getByText("Воєнні галузі: де зосереджені сигнали");
    await panel.scrollIntoViewIfNeeded();
    await expect.poll(async () => panel.evaluate((e) => Number(getComputedStyle(e.closest("section")!.parentElement!).opacity))).toBeGreaterThan(0.95);
  });
});

test.describe("reduced motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("no pinning, content visible immediately, counters show final values", async ({ page }) => {
    await page.goto("/");
    // the story falls back to four static cards (no pinned scrubber)
    await expect(page.getByText("Крок 4")).toHaveCount(1);
    await expect(page.getByText("Крок 4")).toBeVisible();
    await expect(page.locator(".pin-spacer")).toHaveCount(0);
    // KPI counter shows its exact value without animating
    const kpi = page.getByText("лотів, де змагалися пов'язані учасники").locator("..");
    await expect(kpi.locator("[aria-label]").first()).toHaveAttribute("aria-label", /\d/);
    // CSS animations are effectively off
    const dur = await page.locator(".live-dot").first().evaluate((e) => getComputedStyle(e).animationDuration);
    expect(parseFloat(dur)).toBeLessThan(0.01);
  });
});
