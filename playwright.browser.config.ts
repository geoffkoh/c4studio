import { defineConfig, devices } from "@playwright/test";

/**
 * The browser library (`packages/browser`) in the three engines its users
 * have (PP-429). Apart from `playwright.config.ts`, which needs the Studio's
 * servers and keeps its screenshots for Chromium: these tests open files from
 * disk. WebKit is Safari's engine, not Safari itself.
 */
export default defineConfig({
  testDir: "./e2e",
  testMatch: "browser-library.spec.ts",
  retries: 0,
  workers: 1,
  reporter: process.env.CI ? "line" : "list",
  projects: [
    { name: "chromium", use: devices["Desktop Chrome"] },
    { name: "firefox", use: devices["Desktop Firefox"] },
    { name: "webkit", use: devices["Desktop Safari"] },
  ],
});
