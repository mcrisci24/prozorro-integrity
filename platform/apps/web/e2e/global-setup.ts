import { request, type FullConfig } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

/** Signs in the local dev account (created by apps/api/scripts/seed_dev.py; credentials live only in the
 *  git-ignored apps/api/var/dev_account.json) and saves the session for every test. */
export default async function globalSetup(config: FullConfig) {
  const api = join(__dirname, "..", "..", "api");
  const cred = join(api, "var", "dev_account.json");
  if (!existsSync(cred)) {
    execFileSync(join(api, ".venv", "Scripts", "python.exe"), [join(api, "scripts", "seed_dev.py")], { cwd: api, stdio: "inherit" });
  }
  const { email, password } = JSON.parse(readFileSync(cred, "utf-8"));
  const baseURL = config.projects[0].use.baseURL ?? "http://localhost:3000";
  const ctx = await request.newContext({ baseURL });
  const res = await ctx.post("/api/v1/auth/login", { data: { email, password } });
  if (!res.ok()) throw new Error(`dev login failed: ${res.status()} ${await res.text()}`);
  mkdirSync(join(__dirname, ".auth"), { recursive: true });
  await ctx.storageState({ path: join(__dirname, ".auth", "dev.json") });
  await ctx.dispose();
}
