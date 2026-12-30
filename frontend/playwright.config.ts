import { defineConfig, devices } from "@playwright/test";

const localApi = "http://127.0.0.1:18072";
const localUi = "http://127.0.0.1:15187";
const python = process.platform === "win32" ? ".venv\\Scripts\\python.exe" : ".venv/bin/python";

export default defineConfig({
  workers: 1,
  webServer: process.env.E2E_BASE_URL ? undefined : [
    {
      cwd: "../backend",
      command: `${python} -m uvicorn app.main:app --host 127.0.0.1 --port 18072`,
      url: `${localApi}/api/health`,
      env: {
        DATABASE_URL: `sqlite:///../tmp/e2e-${process.pid}.db`,
        UPLOAD_DIR: "../tmp/e2e-uploads",
        CORPUS_AUTO_SEED_DIR: "../data/samples",
        EVAL_REPORT_PATH: "../reports/evaluation.json",
        EMBEDDER_BACKEND: "hash",
        RERANKER_BACKEND: "lexical",
        VERIFIER_NLI_ENABLED: "false",
        ENABLE_CLOUD_PROVIDERS: "false",
        OLLAMA_BASE_URL: process.env.E2E_OLLAMA === "1" ? "http://127.0.0.1:11434" : "http://127.0.0.1:1",
      },
    },
    {
      command: "node node_modules/vite/bin/vite.js --port 15187 --strictPort",
      url: localUi,
      env: { API_PROXY_TARGET: localApi, VITE_API_BASE_URL: "" },
    },
  ],
  testDir: "./e2e",
  fullyParallel: false,
  timeout: 45_000,
  use: {
    baseURL: process.env.E2E_BASE_URL || localUi,
    trace: "on-first-retry",
    channel: process.env.PW_CHANNEL,
  },
  projects: [
    {
      name: "desktop-chrome",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } },
    },
    {
      name: "mobile-chrome",
      use: { ...devices["Pixel 7"], viewport: { width: 390, height: 844 } },
    },
  ],
});
