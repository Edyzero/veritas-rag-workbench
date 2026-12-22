import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { api } from "../api/client";
import { RetrievalDebuggerPage } from "../pages/RetrievalDebuggerPage";

// Mock ResizeObserver for Recharts in jsdom
class MockResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver = MockResizeObserver as unknown as typeof ResizeObserver;

describe("RetrievalDebuggerPage", () => {
  it("renders BM25 -> Dense -> RRF -> Rerank trace with rank delta badge", async () => {
    vi.spyOn(api, "debugRetrieval").mockResolvedValue({
      question: "Active data retention policy",
      retrieval_mode: "hybrid_rerank",
      chunking_strategy: "structural",
      top_score: 7.45,
      used_neural_reranker: true,
      embed_ms: 9.1,
      bm25_ms: 1.2,
      dense_ms: 0.9,
      rrf_ms: 0.2,
      rerank_ms: 28.4,
      candidates: [
        {
          chunk_id: "POL-001-v2::structural::001::abc",
          document_id: "doc-2",
          doc_code: "POL-001-v2",
          doc_title: "POL-001 v2 Active Retention Policy",
          doc_status: "ACTIVE",
          effective_date: "2025-07-01",
          section_heading: "2. Active Retention Schedule (v2.0)",
          page_number: 1,
          bm25_rank: 4,
          bm25_score: 11.2,
          dense_rank: 2,
          dense_score: 0.87,
          rrf_rank: 3,
          rrf_score: 0.0319,
          rerank_rank: 1,
          rerank_score: 7.45,
          rerank_delta: 2,
          selected_for_context: true,
          has_injection_pattern: false,
          snippet: "Under active policy POL-001-v2, application debug logs are retained for 30 days.",
        },
      ],
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <RetrievalDebuggerPage />
      </MemoryRouter>
    );

    await user.click(screen.getByRole("button", { name: /Inspect Retrieval Trace/i }));

    await waitFor(() => {
      expect(screen.getByText("POL-001-v2")).toBeInTheDocument();
      expect(screen.getByText("+2")).toBeInTheDocument();
      expect(screen.getByText("TOP-N")).toBeInTheDocument();
    });
  });
});
