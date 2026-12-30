import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { api } from "../api/client";
import { AskStudioPage } from "../pages/AskStudioPage";
import type { QueryResponse } from "../types/api";

const MOCK_QUERY_RESPONSE: QueryResponse = {
  query_id: "q-1234",
  question: "What is the Enterprise sustained rate limit?",
  retrieval_mode: "hybrid_rerank",
  chunking_strategy: "structural",
  provider: "extractive",
  model_name: "deterministic-extractive-v2",
  answer: "The Enterprise tier allows 12,000 req/min sustained and 2,400 req/10s burst [1].",
  abstained: false,
  abstention_reason: null,
  low_evidence_warning: false,
  groundedness_score: 1.0,
  citation_validity_rate: 1.0,
  supported_claims: 1,
  partial_claims: 0,
  unsupported_claims: 0,
  injection_detected: true,
  injection_warnings: ["Neutralized indirect prompt-injection pattern in SPEC-007."],
  citation_sources: [
    {
      citation_index: 1,
      chunk_id: "SPEC-001::structural::000::abc123",
      document_id: "doc-1",
      doc_code: "SPEC-001",
      doc_title: "SPEC-001: Helios Public API Rate Limits",
      doc_status: "ACTIVE",
      effective_date: "2025-09-01",
      section_heading: "1. Token-Bucket Rate Limiting Specification",
      page_number: 1,
      char_start: 0,
      char_end: 300,
      text: "Enterprise | 12,000 | 2,400 | 500 | 25 MB",
      context_text: "Enterprise | 12,000 | 2,400 | 500 | 25 MB",
      parent_chunk_id: null,
      has_injection_pattern: false,
      rerank_score: 6.42,
      rrf_score: 0.0328,
      bm25_score: 14.2,
      dense_score: 0.88,
    },
  ],
  claims: [
    {
      claim_index: 0,
      claim_text: "Enterprise tier allows 12,000 req/min sustained.",
      cited_chunk_ids: ["SPEC-001::structural::000::abc123"],
      valid_cited_chunk_ids: ["SPEC-001::structural::000::abc123"],
      supporting_quote: "Enterprise | 12,000 | 2,400",
      status: "SUPPORTED",
      support_score: 0.96,
      quote_match_score: 1.0,
      lexical_overlap_score: 0.95,
      numeric_consistency_score: 1.0,
      nli_entailment_score: 0.94,
      explanation: "Claim aligns with cited evidence.",
    },
  ],
  retrieval_candidates: [],
  latency_ms: {
    embed_ms: 8.2,
    bm25_ms: 1.1,
    dense_ms: 1.4,
    rrf_ms: 0.3,
    rerank_ms: 21.5,
    generate_ms: 1.2,
    verify_ms: 4.5,
    total_ms: 38.2,
  },
  prompt_tokens: 0,
  completion_tokens: 0,
  total_tokens: 0,
  raw_model_output: '{"abstained": false}',
  created_at: new Date().toISOString(),
};

describe("AskStudioPage", () => {
  it("runs a query, shows SUPPORTED verification badge, injection banner, and opens Evidence Drawer", async () => {
    vi.spyOn(api, "getProviders").mockResolvedValue({
      default_provider: "extractive",
      providers: [
        {
          provider: "extractive",
          label: "Deterministic Extractive Baseline",
          available: true,
          is_cloud: false,
          default_model: "deterministic-extractive-v2",
          models: ["deterministic-extractive-v2"],
          status_note: "Offline",
        },
      ],
    });
    vi.spyOn(api, "runQuery").mockResolvedValue(MOCK_QUERY_RESPONSE);

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <AskStudioPage />
      </MemoryRouter>
    );

    const submitBtn = screen.getByRole("button", { name: /Ask & Verify/i });
    await user.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText(/SUPPORTED/)).toBeInTheDocument();
      expect(screen.getByText(/Indirect Prompt-Injection Defense Activated/i)).toBeInTheDocument();
    });

    // Click inline citation [1] to open Evidence Drawer
    const citationButtons = screen.getAllByRole("button", { name: "[1]" });
    await user.click(citationButtons[0]);

    await waitFor(() => {
      expect(screen.getByText(/SPEC-001: Helios Public API Rate Limits/i)).toBeInTheDocument();
    });
  });

  it("keeps filtered context details available after the generator abstains", async () => {
    vi.spyOn(api, "getProviders").mockResolvedValue({ default_provider: "extractive", providers: [] });
    vi.spyOn(api, "runQuery").mockResolvedValue({
      ...MOCK_QUERY_RESPONSE,
      abstained: true,
      answer: "Insufficient evidence.",
      claims: [],
      citation_sources: [],
    });
    const user = userEvent.setup();
    render(<MemoryRouter><AskStudioPage /></MemoryRouter>);
    await user.click(screen.getByRole("button", { name: /Ask & Verify/i }));
    expect(await screen.findByText(/Honest Abstention/i)).toBeVisible();
    expect(screen.queryByText(/Defense Activated/i)).toBeNull();
    await user.click(screen.getByText(/Filtered document instructions/i));
    expect(screen.getByText(/Neutralized indirect/i)).toBeVisible();
  });
});
