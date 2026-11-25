import { defineConfig } from "@playwright/test"
import process from "node:process"

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 60000,
  use: { baseURL: "http://127.0.0.1:5178", browserName: "chromium" },
  webServer: [
    { command: process.platform === "win32"
      ? "..\\.venv\\Scripts\\python.exe -m backend.scripts.e2e_server"
      : "../.venv/bin/python -m backend.scripts.e2e_server",
      env: { PYTHONPATH: ".." }, url: "http://127.0.0.1:8018/", timeout: 180000, reuseExistingServer: false },
    { command: "npm run dev -- --host 127.0.0.1 --port 5178 --strictPort",
      env: { API_PROXY_TARGET: "http://127.0.0.1:8018" }, url: "http://127.0.0.1:5178", reuseExistingServer: false },
  ],
})
