import { defineConfig } from "@playwright/test"

const baseURL = "http://127.0.0.1:4184"
const executablePath = process.env.BRIDGE_CHROMIUM

export default defineConfig({
  testDir: "e2e",
  timeout: 100_000,
  workers: 1,
  expect: { timeout: 15_000 },
  use: { baseURL, launchOptions: { executablePath }, viewport: { width: 1420, height: 960 } },
  webServer: {
    url: baseURL + "/api/v1/health",
    command: "python3 server/serve.py --port 4184" + (process.env.BRIDGE_TEST_FORMATS === "1" ? " --formats" : ""),
    timeout: 90_000,
  },
})
