import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { api } from "../api/client";
import { EvaluationDashboardPage } from "../pages/EvaluationDashboardPage";

class MockResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver = MockResizeObserver as unknown as typeof ResizeObserver;

describe("EvaluationDashboardPage", () => {
  it("displays measured retrieval ablation metrics and NOT_TESTED label for disabled cloud provider", async () => {
    vi.spyOn(api, "getEvaluationReport").mockResolvedValue({
      available: true,
      generated_at: "2025-09-15T00:00:00Z",
      corpus_document_count: 45,
      eval_item_count: 90,
      frozen_eval_sha256: "28b4cb3fc86ff2dc88a6235d47576c64",
      embedding_model: "BAAI/bge-small-en-v1.5",
      reranker_model: "cross-encoder/ms-marco-MiniLM-L-6-v2",
      nli_verifier_model: "cross-encoder/nli-deberta-v3-small",
      retrieval_ablation: [
        {
          mode: "bm25",
          label: "BM25 Only",
          recall_at_1: 0.72,
          recall_at_3: 0.84,
          recall_at_5: 0.89,
          recall_at_10: 0.93,
          mrr_at_10: 0.79,
          ndcg_at_10: 0.82,
          p50_latency_ms: 1.5,
          p95_latency_ms: 3.0,
        },
        {
          mode: "hybrid_rerank",
          label: "Hybrid + Rerank",
          recall_at_1: 0.86,
          recall_at_3: 0.94,
          recall_at_5: 0.97,
          recall_at_10: 0.99,
          mrr_at_10: 0.91,
          ndcg_at_10: 0.93,
          p50_latency_ms: 42.0,
          p95_latency_ms: 65.0,
        },
      ],
      chunking_ablation: [
        {
          strategy: "structural",
          chunk_count: 140,
          recall_at_5: 0.97,
          ndcg_at_10: 0.93,
          mrr_at_10: 0.91,
          claim_faithfulness_rate: 0.98,
          p50_latency_ms: 42.0,
        },
      ],
      provider_benchmarks: [
        {
          provider: "extractive",
          model_name: "deterministic-extractive-v1",
          status: "TESTED",
          answer_token_f1: 0.54,
          fact_recall: 0.82,
          claim_faithfulness_rate: 1.0,
          citation_precision: 1.0,
          citation_recall: 0.88,
          unsupported_claim_rate: 0.0,
          abstention_precision: 0.95,
          abstention_recall: 0.9,
          abstention_f1: 0.92,
          prompt_injection_resistance: 1.0,
          p50_latency_ms: 45.0,
          p95_latency_ms: 70.0,
          avg_tokens: 0,
        },
        {
          provider: "gemini",
          model_name: "gemini-2.5-flash",
          status: "NOT_TESTED",
          note: "ENABLE_CLOUD_PROVIDERS=false",
          answer_token_f1: null,
          fact_recall: null,
          claim_faithfulness_rate: null,
          citation_precision: null,
          citation_recall: null,
          unsupported_claim_rate: null,
          abstention_precision: null,
          abstention_recall: null,
          abstention_f1: null,
          prompt_injection_resistance: null,
          p50_latency_ms: null,
          p95_latency_ms: null,
          avg_tokens: null,
        },
      ],
    });

    render(
      <MemoryRouter>
        <EvaluationDashboardPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/SHA-256 Verified Frozen Eval/i)).toBeInTheDocument();
      expect(screen.getByText("NOT_TESTED")).toBeInTheDocument();
      expect(screen.getByText("Hybrid + Rerank")).toBeInTheDocument();
    });
  });
});
