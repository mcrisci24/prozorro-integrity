import { expect, type Page } from "@playwright/test";

export const SECTIONS = [
  { path: "/", uk: "Прозорість під лупою", en: "Transparency, under the lens" },
  { path: "/xray", uk: "Рентген тендера", en: "Tender X-ray" },
  { path: "/registers", uk: "Одна особа, усі реєстри", en: "One entity, every register" },
  { path: "/linked-bidders", uk: "Пов'язані учасники на одному лоті", en: "Linked bidders on the same lot" },
  { path: "/quiet-markets", uk: "Тихі ринки", en: "Quiet markets" },
  { path: "/favouritism", uk: "Хто кого обирає понад очікування", en: "Who keeps choosing whom" },
  { path: "/subcontracting", uk: "Куди йде робота після перемоги", en: "Where the work goes after the win" },
  { path: "/amcu", uk: "Повна історія АМКУ", en: "Full AMCU history" },
  { path: "/dasu-codes", uk: "Помічник кодування висновків ДАСУ", en: "A coding assistant for DASU conclusions" },
  { path: "/review-priority", uk: "Пріоритет перевірки", en: "Review priority" },
  { path: "/models", uk: "Наскільки добре працюють моделі", en: "How well the models work" },
  { path: "/workspace", uk: "Справи та моніторинг", en: "Cases & monitoring" },
] as const;

/** Console errors that come from outside the app (map tiles, browser extensions) are not app failures. */
const IGNORE = [/basemaps\.cartocdn\.com/, /favicon/, /Download the React DevTools/, /\[Fast Refresh\]/];

export function collectErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  page.on("console", (m) => {
    if (m.type() === "error" && !IGNORE.some((r) => r.test(m.text()))) errors.push(`console: ${m.text().slice(0, 6000)}`);
  });
  return errors;
}

export async function setLocale(page: Page, l: "uk" | "en", dataEn = true) {
  await page.addInitScript(
    ([loc, de]) => {
      // only on the first load: a later reload must see what the user changed
      if (!sessionStorage.getItem("e2e-locale-set")) {
        localStorage.setItem("pip-locale", loc as string);
        localStorage.setItem("pip-data-en", de ? "1" : "0");
        sessionStorage.setItem("e2e-locale-set", "1");
      }
    },
    [l, dataEn] as const,
  );
}

/** Charts initialise when they scroll into view, so bring each chart container into view, then count canvases. */
export async function waitForCharts(page: Page, min = 1) {
  await expect
    .poll(
      async () => {
        for (const el of await page.locator('div[role="img"]').all()) {
          await el.scrollIntoViewIfNeeded().catch(() => undefined);
          await page.waitForTimeout(120);
        }
        return page.locator('div[role="img"] canvas').count();
      },
      { timeout: 90_000, intervals: [500, 1000, 2000] },
    )
    .toBeGreaterThanOrEqual(min);
  await page.evaluate(() => window.scrollTo(0, 0));
}

/** No error banner from the app (the Next.js route announcer also has role="alert", so match ours). */
export async function expectNoAppError(page: Page) {
  await expect(page.locator("[data-app-error]")).toHaveCount(0);
}

/** No horizontal page scroll: the document is no wider than the viewport. */
export async function expectNoHorizontalScroll(page: Page) {
  const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(over, "page scrolls horizontally").toBeLessThanOrEqual(1);
}
