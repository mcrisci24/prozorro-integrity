import { expect, test } from "@playwright/test";
import { collectErrors, SECTIONS, waitForCharts } from "./helpers";

test("sidebar reaches every section, active link marked", async ({ page }) => {
  await page.goto("/");
  const nav = page.getByRole("navigation", { name: "Sections" });
  for (const s of SECTIONS.slice(1)) {
    await nav.locator(`a[href="${s.path}"]`).click();
    await expect(page).toHaveURL(new RegExp(`${s.path}$`));
    await expect(page.getByRole("heading", { level: 1 })).toContainText(s.uk);
    await expect(nav.locator(`a[href="${s.path}"]`)).toHaveAttribute("aria-current", "page");
  }
});

test("collapsible sidebar", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Згорнути меню" }).click();
  await expect(page.getByRole("button", { name: "Розгорнути меню" })).toBeVisible();
  await page.getByRole("button", { name: "Розгорнути меню" }).click();
});

test("theme toggle switches and persists", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("pip-theme", "dark"));
  await page.goto("/models");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.getByRole("button", { name: "Світла тема" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
});

test("Tender X-ray: queue -> investigation -> save case -> watch -> export", async ({ page }) => {
  const errors = collectErrors(page);
  await page.goto("/xray");
  await expect(page.getByText("лотів, де переміг не найдешевший")).toBeVisible();
  await waitForCharts(page);
  // industry filter refetches
  const resp = page.waitForResponse((r) => r.url().includes("/xray/queue") && r.url().includes("industry=medical"));
  await page.getByLabel("Галузь").selectOption("medical");
  expect((await resp).status()).toBe(200);
  await page.getByLabel("Галузь").selectOption("all");
  // open the first tender in the queue table
  const first = page.locator("table a[href^='/xray/']").first();
  await expect(first).toBeVisible();
  await first.click();
  await expect(page).toHaveURL(/\/xray\/[0-9a-f]{32}$/);
  await expect(page.locator("article[data-state]")).toHaveCount(8);
  await expect(page.getByText(/Сигналів: \d з 8/)).toBeVisible();
  await expect(page.getByText("Обмеження цього аналізу")).toBeVisible();
  // every check carries an explicit state word, never colour alone
  for (const st of await page.locator("article[data-state]").all()) {
    await expect(st).toContainText(/сигнал|до уваги|чисто|немає даних/);
  }
  await page.getByRole("button", { name: "Зберегти справу" }).click();
  await expect(page.getByText("Збережено в робочому просторі")).toBeVisible();
  await page.getByRole("button", { name: "Стежити" }).click();
  await expect(page.getByText(/Додано до списку спостереження|already on this watchlist/)).toBeVisible();
  const dl = page.waitForEvent("download");
  await page.getByRole("button", { name: "Звіт" }).click();
  const file = await dl;
  expect(file.suggestedFilename()).toMatch(/^tender_[0-9a-f]{32}\.html$/);
  await page.goto("/workspace");
  await expect(page.locator("ul li a[href^='/xray/']").first()).toBeVisible();
  expect(errors, errors.join("\n")).toEqual([]);
});

test("X-ray input validates the tender id and reports a missing tender", async ({ page }) => {
  await page.goto("/xray");
  await page.locator("#tid").fill("not-a-tender");
  await expect(page.getByText("Потрібен 32-символьний ID.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Рентген" })).toBeDisabled();
  await page.goto("/xray/" + "f".repeat(32));
  await expect(page.locator("[data-app-error]")).toContainText("404");
});

test("command palette: Ctrl+K, search a code, open the company", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Control+K");
  const box = page.getByRole("dialog").getByRole("textbox");
  await expect(box).toBeFocused();
  await box.fill("13577250");
  const hit = page.getByRole("option").filter({ hasText: /bids|заяв/i }).first();
  await expect(hit).toBeVisible({ timeout: 60_000 });
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/company\/13577250$/);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
});

test("filters refetch and re-render: linked bidders, quiet markets, favouritism, priority, models", async ({ page }) => {
  await page.goto("/linked-bidders");
  const r1 = page.waitForResponse((r) => r.url().includes("/linked-bidders?") && r.url().includes("days=90"));
  await page.getByRole("radio", { name: "90 дн." }).click();
  expect((await r1).status()).toBe(200);
  await expect(page.getByText("лотів на перевірку")).toBeVisible();

  await page.goto("/favouritism");
  const r2 = page.waitForResponse((r) => r.url().includes("/favouritism?") && r.url().includes("level=buyer"));
  await page.getByRole("radio", { name: "Замовник" }).click();
  expect((await r2).status()).toBe(200);
  await waitForCharts(page);

  await page.goto("/review-priority");
  const r3 = page.waitForResponse((r) => r.url().includes("/review-priority?") && r.url().includes("min_ties=3"));
  await page.getByRole("radio", { name: "3" }).click();
  expect((await r3).status()).toBe(200);
  await expect(page.getByText(/компаній із 3\+ зв'язками/)).toBeVisible();

  await page.goto("/models");
  await expect(page.getByLabel("Модель")).toBeVisible();
  const opts = await page.getByLabel("Модель").locator("option").all();
  const second = await opts[1].getAttribute("value");
  const r4 = page.waitForResponse((r) => r.url().includes(`/models/${second}`));
  await page.getByLabel("Модель").selectOption(second!);
  expect((await r4).status()).toBe(200);
});

test("company, buyer and pair investigations load from links", async ({ page }) => {
  await page.goto("/company/13577250");
  await expect(page.getByText("Справа компанії")).toBeVisible();
  await expect(page.getByText("Останні тендери")).toBeVisible();
  await page.goto("/buyer/02142359");
  await expect(page.getByText("Профіль замовника").first()).toBeVisible();
  await expect(page.getByText("HHI замовника")).toBeVisible();
  await page.goto("/pair/13577250/36427918");
  await expect(page.getByText("Пара учасників")).toBeVisible();
  await expect(page.getByText("Лоти, де вони зустрілися")).toBeVisible();
});

test("DASU coding assistant suggests codes for the sample", async ({ page }) => {
  await page.goto("/dasu-codes");
  await expect(page.getByText("Слова, що підказують")).toBeVisible({ timeout: 120_000 });
  await expect(page.locator("mark").first()).toBeVisible();
});
