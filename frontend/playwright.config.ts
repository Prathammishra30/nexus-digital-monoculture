import { defineConfig } from "@playwright/test";

const baseURL = "http://127.0.0.1:3185";
export default defineConfig({
  testDir: "./tests",
  testMatch: process.env.CONTROLS
    ? "**/controls.test.ts"
    : process.env.ENTERPRISE
      ? "**/enterprise.test.ts"
      : process.env.VISUAL
        ? "**/visual.spec.ts"
        : process.env.PRIVACY
          ? "**/privacy.test.ts"
          : "**/*.spec.ts",
  timeout: 45000,
  workers: 1,
  use: {
    baseURL,
    colorScheme: process.env.PW_SCHEME === "dark" ? "dark" : "light",
    browserName:
      process.env.PW_BROWSER === "webkit"
        ? "webkit"
        : process.env.PW_BROWSER === "firefox"
          ? "firefox"
          : "chromium",
    channel: process.env.PW_BROWSER
      ? undefined
      : process.env.PW_CHANNEL || undefined,
    viewport: { width: 1920, height: 1080 },
  },
  webServer: [
    {
      cwd: "..",
      command:
        (process.env.NEXUS_PYTHON || "python") +
        " -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8185 --no-access-log",
      url: "http://127.0.0.1:8185/health",
      env: {
        GRAPH_BACKEND: "memory",
        CORS_ORIGINS: JSON.stringify([baseURL]),
        GEMINI_API_KEY: "",
      },
    },
    { command: "npm run start -- -H 127.0.0.1 -p 3185", url: baseURL },
  ],
});
