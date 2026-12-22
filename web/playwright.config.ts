import { defineConfig } from "@playwright/test";

// Runs against an already running stack (`make up`, or the processes it starts).
export default defineConfig({
  testDir: "e2e",
  timeout: 90_000,
  use: {
    baseURL: process.env.WEB_URL ?? "http://localhost:5173",
    launchOptions: process.env.CHROMIUM_PATH
      ? { executablePath: process.env.CHROMIUM_PATH }
      : {},
  },
});
