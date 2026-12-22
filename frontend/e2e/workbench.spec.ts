import { expect, test } from "@playwright/test";

test.describe("Veritas RAG Workbench End-to-End", () => {
  test("executes grounded query, inspects inline citation drawer, abstains on out-of-scope, and navigates all pages", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });

    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Ask & Grounded Answer Studio/i })).toBeVisible();

    // 1. Run default numeric table query
    await page.getByRole("button", { name: /Ask & Verify/i }).click();
    await expect(page.getByText(/Independent Claim-Level Verification/i)).toBeVisible({
      timeout: 20_000,
    });
    await expect(page.getByText("SUPPORTED").first()).toBeVisible();

    if (process.env.CAPTURE_DEMO && page.viewportSize()?.width === 1440) {
      await page.screenshot({ path: "../docs/workbench.png", animations: "disabled" });
    }

    // Open Evidence Drawer via inline [1] chip
    await page.getByRole("button", { name: "[1]" }).first().click();
    await expect(page.getByText(/Retrieved Passage/i)).toBeVisible();
    await page.getByRole("button", { name: /Close evidence drawer/i }).click();

    // 2. Unanswerable abstention scenario
    await page.getByRole("button", { name: /Out-of-Scope Abstention/i }).click();
    await page.getByRole("button", { name: /Ask & Verify/i }).click();
    await expect(page.getByText(/Honest Abstention/i)).toBeVisible({ timeout: 20_000 });

    // 3. Indirect prompt-injection defense scenario
    await page.getByRole("button", { name: /Untrusted Webhook Spec/i }).click();
    await page.getByRole("button", { name: /Ask & Verify/i }).click();
    await expect(page.getByText(/Indirect Prompt-Injection Defense Activated/i)).toBeVisible({
      timeout: 20_000,
    });

    // 4. Retrieval Debugger
    await page.goto("/debugger");
    await page.getByRole("button", { name: /Inspect Retrieval Trace/i }).click();
    await expect(page.getByText(/BM25 → Dense → RRF → Cross-Encoder/i)).toBeVisible({
      timeout: 15_000,
    });

    // 5. Corpus Explorer
    await page.goto("/corpus");
    await expect(page.getByText(/Indexed Documents/i)).toBeVisible();

    // 6. Evaluation Dashboard & Failure Inspector & History
    await page.goto("/evaluation");
    await expect(page.getByRole("heading", { name: /Evaluation & Ablation Dashboard/i })).toBeVisible();

    await page.goto("/failures");
    await expect(page.getByRole("heading", { name: /Failure & Hallucination Inspector/i })).toBeVisible();

    await page.goto("/history");
    await expect(page.getByRole("heading", { name: /Query History & Audit Log/i })).toBeVisible();

    expect(consoleErrors).toEqual([]);
  });
});
