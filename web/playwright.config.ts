import { defineConfig } from "@playwright/test";

const port = 8431;
export default defineConfig({
  testDir: "e2e",
  timeout: 30_000,
  fullyParallel: true,
  use: { baseURL: `http://127.0.0.1:${port}`, trace: "off", viewport: { width: 1440, height: 900 } },
  webServer: [{ command: `${process.env.PYTHON ?? "../.venv/bin/python"} ../testing/serve.py ${port}`, port, reuseExistingServer: false, timeout: 60_000 },
    { command: `${process.env.PYTHON ?? "../.venv/bin/python"} ../testing/serve.py ${port + 1} --no-library --login`, port: port + 1, reuseExistingServer: false, timeout: 60_000 }],
});
