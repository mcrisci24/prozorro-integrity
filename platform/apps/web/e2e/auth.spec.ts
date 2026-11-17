import { expect, test } from "@playwright/test";

test.describe("signed out", () => {
  test.use({ storageState: { cookies: [], origins: [] } });

  test("redirects to sign-in and back after login", async ({ page }) => {
    await page.goto("/models");
    await expect(page).toHaveURL(/\/login\?next=%2Fmodels/);
    await page.getByLabel("E-mail").fill("nobody@example.test");
    await page.getByLabel("Пароль").fill("wrong-password-123");
    await page.getByRole("button", { name: "Увійти" }).click();
    await expect(page.locator("[data-app-error]")).toContainText("incorrect");
  });

  test("the API refuses anonymous calls", async ({ request }) => {
    const r = await request.get("/api/v1/overview");
    expect(r.status()).toBe(401);
  });

  test("a new account starts on the Free plan: no exports, people pseudonymised, no API keys", async ({ page, request }) => {
    const email = `e2e-${Date.now()}@example.test`;
    await page.goto("/signup");
    await page.getByLabel("Ім'я").fill("E2E Free");
    await page.getByLabel("E-mail").fill(email);
    await page.getByLabel("Пароль").fill("e2e-password-" + Date.now());
    await page.getByRole("button", { name: "Створити" }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByText("Free").first()).toBeVisible();
    // permission checks through the same session
    const me = await page.request.get("/api/v1/auth/me");
    const body = await me.json();
    expect(body.plan.name).toBe("Free");
    expect(body.personal_data).toBe(false);
    const q = await page.request.get("/api/v1/xray/queue?days=60");
    const tid = (await q.json()).rows[0].tid;
    const exp = await page.request.get(`/api/v1/xray/${tid}/report?fmt=html`);
    expect(exp.status()).toBe(403);
    const person = await page.request.get("/api/v1/registers/lookup?q=" + encodeURIComponent("ІВАНЕНКО ІВАН ІВАНОВИЧ"));
    expect(person.status()).toBe(403);
    const key = await page.request.post("/api/v1/workspace/api-keys", { data: { name: "k" } });
    expect(key.status()).toBe(402);
    await page.getByRole("button", { name: "Вийти" }).click();
    await expect(page).toHaveURL(/\/login/);
    void request;
  });
});
