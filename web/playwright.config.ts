import { defineConfig } from "@playwright/test";
import path from "node:path";

const repo = path.resolve(__dirname, "..");
const python =
  process.platform === "win32"
    ? ".venv\\Scripts\\python.exe"
    : ".venv/bin/python";
const api = "http://127.0.0.1:8103";
const web = "http://127.0.0.1:3103";

export default defineConfig({
  testDir: "./tests",
  workers: 1,
  timeout: 45000,
  use: {
    baseURL: web,
    browserName: "chromium",
    viewport: { width: 1280, height: 900 },
  },
  webServer: [
    {
      command: `${python} -m uvicorn backend.pitwall.api:app --host 127.0.0.1 --port 8103`,
      cwd: repo,
      url: api + "/openapi.json",
    },
    {
      command: "npm run start -- --hostname 127.0.0.1 --port 3103",
      cwd: __dirname,
      env: { PITWALL_API_URL: api },
      url: web,
      timeout: 60000,
    },
  ],
});
