import { expect, test } from "@playwright/test";

test.describe("scroll-triggered animation", () => {
  test("sections reveal as they enter the viewport; the story pins and advances", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    // the story is pinned by GSAP ScrollTrigger: step 1 is current at first
    await page.waitForTimeout(1500);
    const top = await page.evaluate(() => document.getElementById("story")!.getBoundingClientRect().top + window.scrollY);
    // the active step is the most opaque one
    const active = () => page.locator("ol li").evaluateAll((els) => {
      const o = els.map((e) => Number(getComputedStyle(e).opacity));
      return o.indexOf(Math.max(...o));
    });
    const at = async (y: number) => {
      await page.evaluate((v) => window.scrollTo(0, v), y);
      await page.waitForTimeout(900);
      return active();
    };
    expect(await at(top)).toBe(0);                    // pinned, step 1
    expect(await at(top + 700)).toBeGreaterThan(0);   // scrubbed forward
    expect(await at(top + 1300)).toBe(3);             // last step at the end of the pin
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
