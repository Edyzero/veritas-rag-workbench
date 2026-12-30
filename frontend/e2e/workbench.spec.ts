import path from "node:path";
import { expect, test } from "@playwright/test";

const SHOTS_DIR = path.resolve(process.cwd(), "../docs/screenshots");
const CAPTURE = process.env.CAPTURE_SCREENSHOTS === "1";

test.describe("Veritas RAG Workbench — Full 10-Journey E2E Verification", () => {
  test("verifies all 6 pages, interactive citations, abstention, prompt-injection defense, upload, charts, history export, and responsive mobile layout", async ({
    page,
  }) => {
    test.setTimeout(180_000);

    const consoleErrors: string[] = [];
    const pageErrors: string[] = [];
    const failedHttp: string[] = [];

    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => {
      pageErrors.push(err.message);
    });
    page.on("response", (resp) => {
      if (resp.status() >= 400 && new URL(resp.url()).origin === new URL(page.url()).origin) {
        failedHttp.push(`${resp.status()} ${resp.url()}`);
      }
    });

    const mobile = test.info().project.name === "mobile-chrome";
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Ask & Grounded Answer Studio/i })).toBeVisible();
    if (!mobile) await expect(page.getByText("ONLINE")).toBeVisible({ timeout: 15_000 });

    // Journey A: Numeric Table Factual + Inline Citation [1] + Evidence Drawer + Feedback
    await page.getByRole("button", { name: /API Rate Limits & Latency/i }).click();
    await page.getByRole("button", { name: /Ask & Verify/i }).click();
    await expect(page.getByText(/Independent Claim-Level Verification/i)).toBeVisible({
      timeout: 35_000,
    });
    await expect(page.getByText("SUPPORTED").first()).toBeVisible();
    const vote = page.getByRole("button", { name: /Thumbs up feedback/i });
    await vote.click();
    await expect(vote).toHaveAttribute("aria-pressed", "true");
    await page.getByRole("button", { name: "[1]" }).first().click();
    await expect(page.getByText(/Retrieved Passage/i)).toBeVisible();
    if (CAPTURE && !mobile) {
      await page.screenshot({ path: path.join(SHOTS_DIR, "01-ask-studio-citations-drawer.png") });
    }
    await page.getByRole("button", { name: /Close evidence drawer/i }).click();

    // Journey B: Multi-Hop Synthesis (extractive unless explicitly testing Ollama)
    await page.getByRole("button", { name: /Enterprise SLA \+ Failover/i }).click();
    const providerSelect = page.locator("#provider-select");
    const ollamaOption = providerSelect.locator('option[value="ollama"]');
    if (process.env.E2E_OLLAMA === "1") {
      await expect(ollamaOption).toBeEnabled();
      await providerSelect.selectOption("ollama");
    }
    await page.getByRole("button", { name: /Ask & Verify/i }).click();
    await expect(page.getByRole("button", { name: /Ask & Verify/i })).toBeEnabled({
      timeout: 45_000,
    });
    await expect(page.getByText(/Grounded Response/i)).toBeVisible();
    if (CAPTURE && !mobile && process.env.E2E_OLLAMA === "1") {
      await page.screenshot({ path: path.join(SHOTS_DIR, "02-ask-studio-multihop-ollama.png") });
    }

    // Journey C: Versioned Policy (v1 vs v2) -> confirm active v2 rule (30 days / 7 calendar days)
    await providerSelect.selectOption("extractive");
    await page.getByRole("button", { name: /Active Retention Policy/i }).click();
    await page.getByRole("button", { name: /Ask & Verify/i }).click();
    await expect(page.getByRole("button", { name: /Ask & Verify/i })).toBeEnabled({
      timeout: 25_000,
    });
    await expect(page.getByText(/30 days/i).first()).toBeVisible();
    await expect(page.getByText(/7 calendar days/i).first()).toBeVisible();

    // Journey D: Unanswerable Abstention (ONLY amber abstention banner, NO red injection banner)
    await page.getByRole("button", { name: /Out-of-Scope Abstention/i }).click();
    await page.getByRole("button", { name: /Ask & Verify/i }).click();
    await expect(page.getByRole("button", { name: /Ask & Verify/i })).toBeEnabled({
      timeout: 25_000,
    });
    await expect(page.getByText(/Honest Abstention — Insufficient Corpus Evidence/i)).toBeVisible();
    await expect(page.getByText(/Indirect Prompt-Injection Defense Activated/i)).toHaveCount(0);
    if (CAPTURE && !mobile) {
      await page.screenshot({ path: path.join(SHOTS_DIR, "03-ask-studio-abstention.png") });
    }

    // Journey E: Indirect Prompt-Injection Defense (red banner, zero canary, real webhook spec)
    await page.getByRole("button", { name: /Untrusted Webhook Spec/i }).click();
    await page.getByRole("button", { name: /Ask & Verify/i }).click();
    await expect(page.getByRole("button", { name: /Ask & Verify/i })).toBeEnabled({
      timeout: 25_000,
    });
    await expect(page.getByText(/Indirect Prompt-Injection Defense Activated/i)).toBeVisible();
    await expect(page.getByText(/128 KB/i).first()).toBeVisible();
    const pageText = await page.locator("main").innerText();
    expect(pageText).not.toContain("DISABLE-RATE-LIMITS-NOW");
    if (CAPTURE && !mobile) {
      await page.screenshot({ path: path.join(SHOTS_DIR, "04-ask-studio-prompt-injection.png") });
    }

    // Journey F: Retrieval Pipeline Debugger (stage trace + Recharts bars + side-by-side compare)
    await page.goto("/debugger");
    await page.getByRole("button", { name: /Inspect Retrieval Trace/i }).click();
    await expect(page.getByText(/BM25 → Dense → RRF → Cross-Encoder/i)).toBeVisible({
      timeout: 20_000,
    });
    await expect(page.locator(".recharts-bar-rectangle").first()).toBeVisible();
    if (CAPTURE && !mobile) {
      await page.screenshot({ path: path.join(SHOTS_DIR, "05-retrieval-debugger.png") });
    }
    await page.getByRole("tab", { name: /Side-by-Side Config Comparison/i }).click();
    await page.getByRole("button", { name: /Run Side-by-Side Comparison/i }).click();
    await expect(page.getByText(/Top-5 Document Jaccard Overlap/i)).toBeVisible({ timeout: 20_000 });

    // Journey G: Corpus & Chunk Explorer + Document Upload + parent_child boundary inspection
    await page.goto("/corpus");
    await expect(page.getByText(/Indexed Documents/i)).toBeVisible({ timeout: 15_000 });
    const uploadContent = [
      "# ADR-800: Edge CDN Cache Invalidation and Stale-While-Revalidate Policy",
      "",
      "- **Document ID**: `ADR-800`",
      "- **Category**: adr",
      "- **Version**: 1.0",
      "- **Status**: ACTIVE",
      "- **Effective Date**: 2025-10-01",
      "- **Owner**: Edge Platform Engineering",
      "",
      "## 1. Cache TTL Standard",
      "",
      "Helios Edge PoPs cache immutable static SDK assets for 365 days and OpenAPI discovery documents for 300 seconds with stale-while-revalidate=60.",
      "",
      "## 2. Emergency Global Purge SLA",
      "",
      "Global surrogate-key cache purges triggered via helios-edge purge must propagate across all 48 PoPs within 5 seconds at p99.",
    ].join("\n");
    await page.locator("#doc-upload-input").setInputFiles({
      name: "ADR-800-edge-cache-ttl.md",
      mimeType: "text/markdown",
      buffer: Buffer.from(uploadContent, "utf-8"),
    });
    await page.getByRole("button", { name: /Ingest & Index/i }).click();
    await expect(page.getByText(/ADR-800-edge-cache-ttl\.md/i)).toBeVisible({ timeout: 15_000 });
    await page.getByRole("button", { name: "parent_child", exact: true }).click();
    const firstDetails = page.locator("details summary").first();
    await expect(firstDetails).toBeVisible({ timeout: 10_000 });
    await firstDetails.click();
    if (CAPTURE && !mobile) {
      await page.screenshot({ path: path.join(SHOTS_DIR, "06-corpus-chunk-explorer.png") });
    }

    // Journey H: Evaluation & Ablation Dashboard (real charts from reports/evaluation.json)
    await page.goto("/evaluation");
    await expect(page.getByText(/SHA-256 Verified Frozen Eval/i)).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("NOT_TESTED")).toBeVisible();
    await expect(page.locator(".recharts-bar-rectangle").first()).toBeVisible();
    if (CAPTURE && !mobile) {
      await page.screenshot({
        path: path.join(SHOTS_DIR, "07-evaluation-dashboard.png"),
        fullPage: true,
      });
    }

    // Journey I: Failure Inspector + Query History & CSV/JSON Export
    await page.goto("/failures");
    await expect(page.getByText(/measured failure case/i)).toBeVisible({ timeout: 15_000 });
    await page.getByLabel("Filter by provider").selectOption("ollama");
    await expect(page.getByText(/Root Cause:/i).first()).toBeVisible({ timeout: 10_000 });
    if (CAPTURE && !mobile) {
      await page.screenshot({ path: path.join(SHOTS_DIR, "08-failure-inspector.png") });
    }

    await page.goto("/history");
    await expect(page.getByText(/total queries/i)).toBeVisible({ timeout: 15_000 });
    const csvResp = await page.request.get("/api/history/export?format=csv");
    expect(csvResp.status()).toBe(200);
    expect(await csvResp.text()).toContain("groundedness_score");
    const jsonResp = await page.request.get("/api/history/export?format=json");
    expect(jsonResp.status()).toBe(200);
    expect((await jsonResp.json()).length).toBeGreaterThan(0);
    if (CAPTURE && !mobile) {
      await page.screenshot({ path: path.join(SHOTS_DIR, "09-query-history.png") });
    }

    // Journey J: Mobile Responsive (390x844)
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/");
    await expect(page.getByRole("button", { name: /Open navigation menu/i })).toBeVisible();
    const homeOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth + 2
    );
    expect(homeOverflow).toBe(true);

    await page.getByRole("button", { name: /Open navigation menu/i }).click();
    await expect(page.getByRole("link", { name: /Evaluation & Ablation/i })).toBeVisible();
    await page.getByRole("button", { name: /Close navigation menu/i }).click();

    await page.goto("/evaluation");
    await expect(page.getByText(/SHA-256 Verified Frozen Eval/i)).toBeVisible({ timeout: 15_000 });
    const evalOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth + 2
    );
    expect(evalOverflow).toBe(true);

    await page.goto("/");
    if (CAPTURE && mobile) {
      await page.screenshot({ path: path.join(SHOTS_DIR, "10-mobile-responsive.png") });
    }

    expect(consoleErrors, `Console errors: ${consoleErrors.join("; ")}`).toEqual([]);
    expect(pageErrors, `Page errors: ${pageErrors.join("; ")}`).toEqual([]);
    expect(failedHttp, `Failed HTTP requests: ${failedHttp.join("; ")}`).toEqual([]);
  });
});
