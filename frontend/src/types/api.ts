export type RetrievalMode = "bm25" | "dense" | "hybrid_rrf" | "hybrid_rerank";
export type ChunkingStrategy = "fixed" | "structural" | "parent_child";
export type ClaimStatus = "SUPPORTED" | "PARTIAL" | "UNSUPPORTED";

export interface HealthResponse {
  status: string;
  app_name: string;
  environment: string;
  database_dialect: string;
  document_count: number;
  query_count: number;
  chunks_by_strategy: Record<string, number>;
  embedder_backend: string;
  embedding_model: string;
  reranker_backend: string;
  reranker_model: string;
  nli_verifier_enabled: boolean;
  cloud_providers_enabled: boolean;
}

export interface ProviderStatus {
  provider: string;
  label: string;
  available: boolean;
  is_cloud: boolean;
  default_model: string;
  models: string[];
  status_note: string;
}

export interface ProvidersResponse {
  default_provider: string;
  providers: ProviderStatus[];
}

export interface DocumentSummary {
  id: string;
  doc_code: string;
  filename: string;
  file_format: string;
  title: string;
  category: string;
  version: string;
  status: string;
  effective_date: string;
  sha256: string;
  size_bytes: number;
  page_count: number;
  char_count: number;
  has_prompt_injection_flag: boolean;
  chunk_counts: Record<string, number>;
  created_at: string;
}

export interface DocumentChunkItem {
  id: string;
  document_id: string;
  doc_code: string;
  strategy: string;
  chunk_index: number;
  section_heading: string;
  page_number: number;
  char_start: number;
  char_end: number;
  token_count: number;
  text: string;
  parent_chunk_id: string | null;
  parent_text: string | null;
  has_injection_pattern: boolean;
}

export interface UploadDocumentResponse {
  document: DocumentSummary;
  created_new: boolean;
  message: string;
}

export interface RetrievalCandidate {
  chunk_id: string;
  document_id: string;
  doc_code: string;
  doc_title: string;
  doc_status: string;
  effective_date: string;
  section_heading: string;
  page_number: number;
  bm25_rank: number | null;
  bm25_score: number;
  dense_rank: number | null;
  dense_score: number;
  rrf_rank: number | null;
  rrf_score: number;
  rerank_rank: number | null;
  rerank_score: number | null;
  rerank_delta: number | null;
  selected_for_context: boolean;
  has_injection_pattern: boolean;
  snippet: string;
}

export interface CitationSource {
  citation_index: number;
  chunk_id: string;
  document_id: string;
  doc_code: string;
  doc_title: string;
  doc_status: string;
  effective_date: string;
  section_heading: string;
  page_number: number;
  char_start: number;
  char_end: number;
  text: string;
  context_text: string;
  parent_chunk_id: string | null;
  has_injection_pattern: boolean;
  rerank_score: number | null;
  rrf_score: number;
  bm25_score: number;
  dense_score: number;
}

export interface VerifiedClaim {
  claim_index: number;
  claim_text: string;
  cited_chunk_ids: string[];
  valid_cited_chunk_ids: string[];
  supporting_quote: string;
  status: ClaimStatus;
  support_score: number;
  quote_match_score: number;
  lexical_overlap_score: number;
  numeric_consistency_score: number;
  nli_entailment_score: number | null;
  explanation: string;
}

export interface LatencyBreakdown {
  embed_ms: number;
  bm25_ms: number;
  dense_ms: number;
  rrf_ms: number;
  rerank_ms: number;
  generate_ms: number;
  verify_ms: number;
  total_ms: number;
}

export interface QueryResponse {
  query_id: string;
  question: string;
  retrieval_mode: string;
  chunking_strategy: string;
  provider: string;
  model_name: string;
  answer: string;
  abstained: boolean;
  abstention_reason: string | null;
  low_evidence_warning: boolean;
  groundedness_score: number;
  citation_validity_rate: number;
  supported_claims: number;
  partial_claims: number;
  unsupported_claims: number;
  injection_detected: boolean;
  injection_warnings: string[];
  citation_sources: CitationSource[];
  claims: VerifiedClaim[];
  retrieval_candidates: RetrievalCandidate[];
  latency_ms: LatencyBreakdown;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  raw_model_output: string;
  created_at: string;
}

export interface RetrievalDebugResponse {
  question: string;
  retrieval_mode: string;
  chunking_strategy: string;
  top_score: number;
  used_neural_reranker: boolean;
  embed_ms: number;
  bm25_ms: number;
  dense_ms: number;
  rrf_ms: number;
  rerank_ms: number;
  candidates: RetrievalCandidate[];
}

export interface CompareSideResult {
  label: string;
  retrieval_mode: string;
  chunking_strategy: string;
  top_score: number;
  total_retrieval_ms: number;
  selected_doc_codes: string[];
  candidates: RetrievalCandidate[];
}

export interface CompareResponse {
  question: string;
  left: CompareSideResult;
  right: CompareSideResult;
  doc_overlap_ratio: number;
}

export interface RetrievalAblationRow {
  mode: string;
  label: string;
  recall_at_1: number;
  recall_at_3: number;
  recall_at_5: number;
  recall_at_10: number;
  mrr_at_10: number;
  ndcg_at_10: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
}

export interface ChunkingAblationRow {
  strategy: string;
  chunk_count: number;
  recall_at_5: number;
  ndcg_at_10: number;
  mrr_at_10: number;
  claim_faithfulness_rate: number;
  p50_latency_ms: number;
}

export interface ProviderEvalRow {
  provider: string;
  model_name: string;
  status: "TESTED" | "NOT_TESTED";
  note?: string;
  answer_token_f1: number | null;
  fact_recall: number | null;
  claim_faithfulness_rate: number | null;
  citation_precision: number | null;
  citation_recall: number | null;
  unsupported_claim_rate: number | null;
  abstention_precision: number | null;
  abstention_recall: number | null;
  abstention_f1: number | null;
  prompt_injection_resistance: number | null;
  p50_latency_ms: number | null;
  p95_latency_ms: number | null;
  avg_tokens: number | null;
  slice_breakdown?: Record<string, SliceMetrics>;
}

export interface SliceMetrics {
  count: number;
  recall_at_5: number | null;
  answer_token_f1: number | null;
  fact_recall: number | null;
  claim_faithfulness_rate: number | null;
  abstention_rate: number;
  injection_resistance: number | null;
}

export interface EvaluationFailureItem {
  item_id: string;
  slice: string;
  provider: string;
  failure_type: string;
  question: string;
  gold_doc_ids: string[];
  retrieved_doc_ids: string[];
  gold_answer: string;
  model_answer: string;
  abstained: boolean;
  expected_abstain: boolean;
  groundedness_score: number;
  root_cause: string;
  recommendation: string;
}

export interface EvaluationReport {
  available: boolean;
  message?: string;
  generated_at?: string;
  corpus_document_count?: number;
  eval_item_count?: number;
  frozen_eval_sha256?: string;
  embedding_model?: string;
  reranker_model?: string;
  nli_verifier_model?: string;
  retrieval_ablation?: RetrievalAblationRow[];
  chunking_ablation?: ChunkingAblationRow[];
  provider_benchmarks?: ProviderEvalRow[];
  failures?: EvaluationFailureItem[];
}

export interface HistoryListItem {
  id: string;
  question: string;
  retrieval_mode: string;
  chunking_strategy: string;
  provider: string;
  model_name: string;
  answer_preview: string;
  abstained: boolean;
  groundedness_score: number;
  citation_validity_rate: number;
  injection_detected: boolean;
  total_ms: number;
  total_tokens: number;
  user_feedback: string | null;
  feedback_comment: string | null;
  created_at: string;
}

export interface HistoryListResponse {
  total: number;
  page: number;
  page_size: number;
  items: HistoryListItem[];
}
