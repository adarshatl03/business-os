import path from "node:path";
import { defineConfig, devices } from "@playwright/test";

const webPort = process.env.E2E_WEB_PORT ?? "3010";
const apiPort = process.env.E2E_API_PORT ?? "8010";
const repoRoot = path.resolve(__dirname, "../..");
const reuseExistingServer = process.env.E2E_REUSE_SERVERS === "1" || !process.env.CI;

export default defineConfig({
  testDir: "./specs",
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: 0,
  use: {
    baseURL: `http://127.0.0.1:${webPort}`,
    trace: "on-first-retry",
  },
  webServer: [
    {
      command: `npx next start --port ${webPort} --hostname 127.0.0.1`,
      cwd: path.join(repoRoot, "apps/web"),
      url: `http://127.0.0.1:${webPort}`,
      reuseExistingServer,
      timeout: 120_000,
      env: {
        ...process.env,
        API_PROXY_TARGET: `http://127.0.0.1:${apiPort}`,
      },
    },
    {
      command: `${path.join(repoRoot, "apps/api/.venv/bin/python")} ${path.join(repoRoot, "apps/api/manage.py")} runserver 127.0.0.1:${apiPort} --noreload`,
      cwd: path.join(repoRoot, "apps/api"),
      url: `http://127.0.0.1:${apiPort}/api/v1/health`,
      reuseExistingServer,
      timeout: 120_000,
      env: {
        ...process.env,
        DJANGO_SETTINGS_MODULE: "config.settings_local",
      },
    },
  ],
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
});
