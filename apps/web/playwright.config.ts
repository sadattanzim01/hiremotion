import os from "node:os";
import path from "node:path";

import { defineConfig, devices } from "@playwright/test";

import { API_PORT, API_URL, WEB_PORT, WEB_URL } from "./e2e/env";

const CI = Boolean(process.env.CI);
// A fresh SQLite database per run.
const DB_FILE = path.join(os.tmpdir(), "hiremotion-e2e.sqlite");

export default defineConfig({
  testDir: "e2e",
  // Single-user app on one shared database: run tests one at a time.
  fullyParallel: false,
  workers: 1,
  forbidOnly: CI,
  retries: CI ? 1 : 0,
  reporter: CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: WEB_URL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      name: "api",
      command: [
        `rm -f "${DB_FILE}"`,
        "uv run --directory ../api alembic upgrade head",
        `uv run --directory ../api uvicorn hiremotion_api.main:app --port ${API_PORT}`,
      ].join(" && "),
      url: `${API_URL}/health`,
      env: {
        DATABASE_URL: `sqlite:///${DB_FILE}`,
        CORS_ORIGINS: WEB_URL,
      },
      reuseExistingServer: !CI,
      timeout: 120_000,
    },
    {
      name: "web",
      // CI tests the standalone build the way the Docker image runs it.
      // Locally the dev server is quicker.
      command: CI
        ? [
            "pnpm build",
            "cp -r .next/static .next/standalone/.next/",
            "node .next/standalone/server.js",
          ].join(" && ")
        : "pnpm dev",
      url: WEB_URL,
      env: {
        PORT: String(WEB_PORT),
        HOSTNAME: "localhost",
        NEXT_PUBLIC_API_URL: API_URL,
        API_URL,
      },
      reuseExistingServer: !CI,
      timeout: 300_000,
    },
  ],
});
