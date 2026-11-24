// Product screenshots for the overview deck (English, light theme), from the running dev servers.
//   node e2e/deck-screens.mjs            (web on :3000 and API on :8000 must be running; signs in as the seeded dev account)
// Output: deliverables/figures/deck/*.png
import { chromium } from "@playwright/test";
import { mkdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

const OUT = resolve("../../../deliverables/figures/deck");
mkdirSync(OUT, { recursive: true });
const shots = [
  ["xray_queue", "/xray", 1000],
  ["forecast", "/forecast?code=25593656", 1500],
  ["overview", "/", 1000],
];
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1.5 });
await ctx.addInitScript(() => {
  localStorage.setItem("pip-locale", "en");
  localStorage.setItem("pip-data-en", "1");
  localStorage.setItem("pip-theme", "light");
});
const page = await ctx.newPage();
// sign in with the local dev account written by apps/api/scripts/seed_dev.py (test values, localhost only)
const acct = JSON.parse(readFileSync("../api/var/dev_account.json", "utf8"));
await page.goto("http://localhost:3000/login", { waitUntil: "networkidle" });
await page.fill('input[type="email"]', acct.email);
await page.fill('input[type="password"]', acct.password);
await page.click('button[type="submit"]');
await page.waitForURL((u) => !u.pathname.startsWith("/login"), { timeout: 20000 });
for (const [name, path, h] of shots) {
  await page.setViewportSize({ width: 1440, height: h });
  await page.goto(`http://localhost:3000${path}`, { waitUntil: "networkidle" });
  await page.waitForTimeout(2500);
  await page.screenshot({ path: `${OUT}/${name}.png`, fullPage: false });
  console.log("saved", name);
}
await browser.close();
