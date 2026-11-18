import { defineConfig, devices } from "@playwright/test";

/** End-to-end tests against the real local stack (FastAPI on :8000 with the live warehouse, Next.js on :3000).
 *  Start both first (see platform/README.md) or let `webServer` start them. */
export default defineConfig({
  testDir: "./e2e",
  timeout: 180_000,
  expect: { timeout: 45_000 },
  fullyParallel: false,
  workers: 2,
  retries: 0,
  reporter: [["list"], ["html", { open: "never", outputFolder: "playwright-report" }], ["json", { outputFile: "test-results/results.json" }]],
  globalSetup: "./e2e/global-setup.ts",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    storageState: "e2e/.auth/dev.json",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    viewport: { width: 1440, height: 900 },
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } }, testIgnore: /mobile\.spec/ },
    { name: "mobile", use: { ...devices["Pixel 7"] }, testMatch: /mobile\.spec/ },
  ],
  // with E2E_BASE_URL set, test an already running stack (e.g. the production build); otherwise start dev servers
  webServer: process.env.E2E_BASE_URL ? undefined : [
    {
      command: "..\\api\\.venv\\Scripts\\python -m uvicorn app.main:app --app-dir ../api --port 8000",
      url: "http://127.0.0.1:8000/api/v1/health",
      reuseExistingServer: true,
      timeout: 120_000,
    },
    { command: "npm run dev", url: "http://localhost:3000/login", reuseExistingServer: true, timeout: 180_000 },
  ],
});
