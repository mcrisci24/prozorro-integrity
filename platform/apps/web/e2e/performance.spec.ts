import { expect, test } from "@playwright/test";
import { writeFileSync, mkdirSync } from "node:fs";

/** Realistic-use timings on the local stack with a warm result cache: time to first heading and time until
 *  the page's main data request has completed. Budgets are generous; the numbers are written to
 *  test-results/perf.json so regressions can be compared run to run. */
const PAGES: { path: string; api: string; budget: number }[] = [
  { path: "/", api: "/api/v1/overview", budget: 6000 },
  { path: "/xray", api: "/api/v1/xray/queue", budget: 5000 },
  { path: "/linked-bidders", api: "/api/v1/linked-bidders", budget: 5000 },
  { path: "/quiet-markets", api: "/api/v1/quiet-markets", budget: 5000 },
  { path: "/review-priority", api: "/api/v1/review-priority", budget: 4000 },
  { path: "/models", api: "/api/v1/models", budget: 4000 },
];

test("warm-cache page timings", async ({ page }) => {
  const out: Record<string, { heading_ms: number; data_ms: number; api_server_ms: number | null }> = {};
  for (const p of PAGES) {
    await page.goto(p.path); // warm
    const t0 = Date.now();
    const resp = page.waitForResponse((r) => r.url().includes(p.api) && r.status() === 200);
    await page.goto(p.path);
    await page.getByRole("heading", { level: 1 }).waitFor();
    const heading = Date.now() - t0;
    const r = await resp;
    const data = Date.now() - t0;
    const st = r.headers()["server-timing"];
    out[p.path] = { heading_ms: heading, data_ms: data, api_server_ms: st ? Number(st.match(/dur=(\d+)/)?.[1]) : null };
    expect(data, `${p.path} data within ${p.budget} ms`).toBeLessThan(p.budget);
  }
  mkdirSync("test-results", { recursive: true });
  writeFileSync("test-results/perf.json", JSON.stringify(out, null, 2));
});

test("five analysts at once on the X-ray queue", async ({ browser }) => {
  const ctxs = await Promise.all(Array.from({ length: 5 }, () => browser.newContext({ storageState: "e2e/.auth/dev.json" })));
  const t0 = Date.now();
  const res = await Promise.all(ctxs.map(async (c) => (await c.request.get("/api/v1/xray/queue?days=60")).status()));
  const ms = Date.now() - t0;
  expect(res.every((s) => s === 200)).toBe(true);
  expect(ms).toBeLessThan(8000);
  await Promise.all(ctxs.map((c) => c.close()));
});
