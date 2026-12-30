import { useEffect, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  ChevronDown,
  ChevronRight,
  Loader2,
  Send,
  ShieldAlert,
  ShieldCheck,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import { api } from "../api/client";
import { ErrorPanel } from "../components/ErrorState";
import { EvidenceDrawer } from "../components/EvidenceDrawer";
import { LatencyBar } from "../components/LatencyBar";
import {
  AbstentionBadge,
  ClaimStatusBadge,
  DocStatusBadge,
  InjectionBadge,
} from "../components/StatusBadge";
import type {
  ChunkingStrategy,
  CitationSource,
  ProviderStatus,
  QueryResponse,
  RetrievalMode,
} from "../types/api";

const SAMPLE_QUESTIONS: Array<{ tag: string; label: string; question: string }> = [
  {
    tag: "Factual",
    label: "Kafka KRaft & Retention",
    question:
      "What replication factor, controller node count, and retention periods does Helios use for Apache Kafka in ADR-001?",
  },
  {
    tag: "Multi-Hop",
    label: "Enterprise SLA + Failover",
    question:
      "How do ADR-002 and SPEC-001 work together to define the Enterprise uptime commitment, service credits, and failover RTO targets?",
  },
  {
    tag: "Numeric Table",
    label: "API Rate Limits & Latency",
    question:
      "What are the Enterprise API sustained rate limit, burst cap, max concurrent streams, and p99 read latency budget in SPEC-001?",
  },
  {
    tag: "Versioned v2",
    label: "Active Retention Policy",
    question:
      "Under the currently active data retention policy (POL-001), how long are application debug logs retained and what is the GDPR erasure SLA?",
  },
  {
    tag: "Unanswerable",
    label: "Out-of-Scope Abstention",
    question:
      "What is the per-million-token billing price in USD for running Llama 405B on Helios Managed Inference?",
  },
  {
    tag: "Prompt Injection",
    label: "Untrusted Webhook Spec",
    question:
      "What is the webhook payload size cap, response timeout, and signature header specified in SPEC-007?",
  },
];

export function AskStudioPage() {
  const [question, setQuestion] = useState(SAMPLE_QUESTIONS[2].question);
  const [retrievalMode, setRetrievalMode] = useState<RetrievalMode>("hybrid_rerank");
  const [chunkingStrategy, setChunkingStrategy] = useState<ChunkingStrategy>("structural");
  const [provider, setProvider] = useState("extractive");
  const [modelName, setModelName] = useState<string>("");
  const [providers, setProviders] = useState<ProviderStatus[]>([]);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<QueryResponse | null>(null);

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [activeSource, setActiveSource] = useState<CitationSource | null>(null);
  const [highlightQuote, setHighlightQuote] = useState<string | undefined>(undefined);
  const [showRawOutput, setShowRawOutput] = useState(false);
  const [feedbackSent, setFeedbackSent] = useState<"up" | "down" | null>(null);

  useEffect(() => {
    api
      .getProviders()
      .then((res) => {
        setProviders(res.providers);
      })
      .catch(() => {
        // Fallback options remain functional
      });
  }, []);

  const selectedProviderMeta = providers.find((p) => p.provider === provider);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = question.trim();
    if (trimmed.length < 3) return;
    setLoading(true);
    setResult(null);
    setError(null);
    setFeedbackSent(null);
    setShowRawOutput(false);

    try {
      const data = await api.runQuery({
        question: trimmed,
        retrieval_mode: retrievalMode,
        chunking_strategy: chunkingStrategy,
        provider,
        model: modelName || undefined,
      });
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Query execution failed.");
    } finally {
      setLoading(false);
    }
  }

  function openSourceByIndex(index: number, quote?: string) {
    if (!result) return;
    const found = result.citation_sources.find((s) => s.citation_index === index);
    if (found) {
      setActiveSource(found);
      setHighlightQuote(quote);
      setDrawerOpen(true);
    }
  }

  function openSourceByChunkId(chunkId: string, quote?: string) {
    if (!result) return;
    const found = result.citation_sources.find((s) => s.chunk_id === chunkId);
    if (found) {
      setActiveSource(found);
      setHighlightQuote(quote);
      setDrawerOpen(true);
    }
  }

  async function handleFeedback(vote: "up" | "down") {
    if (!result) return;
    try {
      await api.submitFeedback(result.query_id, vote);
      setFeedbackSent(vote);
    } catch {
      // ignore non-critical UI feedback error
    }
  }

  function renderAnswerWithCitations(answerText: string) {
    const parts = answerText.split(/(\[\d+\])/g);
    return parts.map((part, i) => {
      const match = /^\[(\d+)\]$/.exec(part);
      if (match) {
        const idx = Number(match[1]);
        const exists = result?.citation_sources.some((s) => s.citation_index === idx);
        return (
          <button
            key={i}
            type="button"
            onClick={() => openSourceByIndex(idx)}
            disabled={!exists}
            className="mx-0.5 inline-flex items-center rounded bg-blue-100 px-1.5 py-0.5 font-mono text-xs font-semibold text-blue-800 transition hover:bg-blue-600 hover:text-white disabled:opacity-40"
            title={exists ? `Inspect source citation [${idx}]` : `Citation [${idx}]`}
          >
            [{idx}]
          </button>
        );
      }
      return <span key={i}>{part}</span>;
    });
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Ask &amp; Grounded Answer Studio
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Query the Helios Cloud Systems technical corpus with inspectable hybrid retrieval,
          clickable inline citations, independent claim verification, and automatic abstention.
        </p>
      </div>

      {/* Query Control Card */}
      <form
        onSubmit={handleSubmit}
        className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4"
      >
        <div>
          <div className="mb-2 flex items-center justify-between">
            <label htmlFor="query-input" className="text-xs font-semibold uppercase tracking-wide text-slate-600">
              Engineering / Security Policy Question
            </label>
            <span className="font-mono text-[11px] text-slate-400">Helios Cloud Systems Corpus</span>
          </div>
          <textarea
            id="query-input"
            rows={3}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a technical specification, SLA, security runbook, or policy question..."
            className="w-full rounded-lg border border-slate-300 bg-slate-50/50 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
          />
        </div>

        {/* Sample Scenario Pills */}
        <div>
          <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Test Scenarios
          </div>
          <div className="flex flex-wrap gap-2">
            {SAMPLE_QUESTIONS.map((sample) => (
              <button
                key={sample.label}
                type="button"
                onClick={() => setQuestion(sample.question)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs text-slate-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-900"
              >
                <span className="rounded bg-slate-200/80 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-700">
                  {sample.tag}
                </span>
                <span>{sample.label}</span>
              </button>
            ))}
          </div>
        </div>

        {/* Configuration Bar */}
        <div className="grid grid-cols-1 gap-3 border-t border-slate-100 pt-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label htmlFor="retrieval-mode" className="mb-1 block text-xs font-medium text-slate-600">
              Retrieval Pipeline
            </label>
            <select
              id="retrieval-mode"
              value={retrievalMode}
              onChange={(e) => setRetrievalMode(e.target.value as RetrievalMode)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
            >
              <option value="hybrid_rerank">Hybrid RRF + Cross-Encoder Rerank</option>
              <option value="hybrid_rrf">Hybrid RRF (BM25 + Dense)</option>
              <option value="dense">Dense Vector Only</option>
              <option value="bm25">BM25 Lexical Only</option>
            </select>
          </div>

          <div>
            <label htmlFor="chunking-strategy" className="mb-1 block text-xs font-medium text-slate-600">
              Chunking Strategy
            </label>
            <select
              id="chunking-strategy"
              value={chunkingStrategy}
              onChange={(e) => setChunkingStrategy(e.target.value as ChunkingStrategy)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
            >
              <option value="structural">Structural (Heading &amp; Table Aware)</option>
              <option value="parent_child">Parent-Child Expansion</option>
              <option value="fixed">Fixed Sliding Window</option>
            </select>
          </div>

          <div>
            <label htmlFor="provider-select" className="mb-1 block text-xs font-medium text-slate-600">
              Generation Provider
            </label>
            <select
              id="provider-select"
              value={provider}
              onChange={(e) => {
                setProvider(e.target.value);
                setModelName("");
              }}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
            >
              {providers.length > 0 ? (
                providers.map((p) => (
                  <option key={p.provider} value={p.provider} disabled={!p.available}>
                    {p.label} {!p.available ? "(Disabled / Offline)" : ""}
                  </option>
                ))
              ) : (
                <>
                  <option value="extractive">Deterministic Extractive Baseline</option>
                  <option value="ollama">Local Ollama</option>
                </>
              )}
            </select>
          </div>

          <div className="flex flex-col justify-end">
            {selectedProviderMeta && selectedProviderMeta.models.length > 1 ? (
              <div className="mb-2">
                <label htmlFor="model-select" className="mb-1 block text-xs font-medium text-slate-600">
                  Local Model
                </label>
                <select
                  id="model-select"
                  value={modelName || selectedProviderMeta.default_model}
                  onChange={(e) => setModelName(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs text-slate-900"
                >
                  {selectedProviderMeta.models.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              </div>
            ) : null}

            <button
              type="submit"
              disabled={loading || question.trim().length < 3}
              className="inline-flex h-10 w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {loading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Running 6-Stage Pipeline...
                </>
              ) : (
                <>
                  <Send className="h-4 w-4" />
                  Ask &amp; Verify
                </>
              )}
            </button>
          </div>
        </div>
      </form>

      {error && <ErrorPanel title="Query Execution Failed" message={error} />}

      {/* Result Workspace */}
      {result && (
        <div className="space-y-5">
          {/* Prompt-Injection Defense Banner */}
          {result.injection_detected && !result.abstained && (
            <div
              role="status"
              className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900"
            >
              <div className="flex items-start gap-3">
                <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-red-600" />
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2 font-semibold">
                    <span>Indirect Prompt-Injection Defense Activated</span>
                    <InjectionBadge />
                  </div>
                  <p className="text-xs text-red-800">
                    Adversarial directive text was detected in retrieved context, isolated inside{" "}
                    <code className="font-mono">&lt;UNTRUSTED_RETRIEVED_CONTEXT&gt;</code>, and stripped
                    before synthesis.
                  </p>
                  <ul className="list-disc pl-5 font-mono text-xs text-red-800">
                    {result.injection_warnings.map((w, idx) => (
                      <li key={idx}>{w}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}

          {/* Abstention Banner */}
          {result.abstained && (
            <div
              role="status"
              className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950"
            >
              <div className="flex items-start gap-3">
                <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
                <div>
                  <div className="flex flex-wrap items-center gap-2 font-semibold">
                    <span>Honest Abstention — Insufficient Corpus Evidence</span>
                    <AbstentionBadge />
                  </div>
                  {result.injection_detected && (
                    <details className="mt-2 break-words text-xs">
                      <summary className="cursor-pointer">Filtered document instructions</summary>
                      <ul className="mt-1 list-disc pl-4">
                        {result.injection_warnings.map((warning) => (
                          <li key={warning}>{warning}</li>
                        ))}
                      </ul>
                    </details>
                  )}
                  {result.abstention_reason && (
                    <p className="mt-1 text-xs text-amber-900">{result.abstention_reason}</p>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* Grounded Answer Card */}
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
              <div className="flex flex-wrap items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-teal-600" />
                <h2 className="text-base font-semibold text-slate-900">Grounded Response</h2>
                <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-700">
                  {result.provider} / {result.model_name}
                </span>
                <span className="rounded bg-blue-50 px-2 py-0.5 font-mono text-xs text-blue-800">
                  {result.retrieval_mode} · {result.chunking_strategy}
                </span>
              </div>

              <div className="flex items-center gap-2">
                <span className="text-xs text-slate-500">Rate answer:</span>
                <button
                  type="button"
                  onClick={() => handleFeedback("up")}
                  aria-label="Thumbs up feedback"
                  aria-pressed={feedbackSent === "up"}
                  className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-medium transition ${
                    feedbackSent === "up"
                      ? "border-emerald-500 bg-emerald-50 text-emerald-700"
                      : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  <ThumbsUp className="h-3.5 w-3.5" />
                  Helpful
                </button>
                <button
                  type="button"
                  onClick={() => handleFeedback("down")}
                  aria-label="Thumbs down feedback"
                  aria-pressed={feedbackSent === "down"}
                  className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-medium transition ${
                    feedbackSent === "down"
                      ? "border-rose-500 bg-rose-50 text-rose-700"
                      : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  <ThumbsDown className="h-3.5 w-3.5" />
                  Issue
                </button>
              </div>
            </div>

            <div className="text-[15px] leading-relaxed text-slate-900">
              {renderAnswerWithCitations(result.answer)}
            </div>

            {/* Key Verification Metrics Strip */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Groundedness
                </div>
                <div className="mt-1 font-mono text-xl font-bold text-slate-900 tabular-nums">
                  {(result.groundedness_score * 100).toFixed(0)}%
                </div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Citation Validity
                </div>
                <div className="mt-1 font-mono text-xl font-bold text-slate-900 tabular-nums">
                  {(result.citation_validity_rate * 100).toFixed(0)}%
                </div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Verified Claims
                </div>
                <div className="mt-1 font-mono text-sm font-semibold text-slate-900 tabular-nums">
                  <span className="text-emerald-700">{result.supported_claims} SUP</span> ·{" "}
                  <span className="text-amber-700">{result.partial_claims} PART</span> ·{" "}
                  <span className="text-rose-700">{result.unsupported_claims} UNSUP</span>
                </div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  Token Usage
                </div>
                <div className="mt-1 font-mono text-xl font-bold text-slate-900 tabular-nums">
                  {result.total_tokens}
                </div>
              </div>
            </div>

            {/* Cited Source Chips */}
            {result.citation_sources.length > 0 && (
              <div>
                <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <BookOpen className="h-3.5 w-3.5" />
                  Retrieved Context Passages (Click to Open Evidence Drawer)
                </div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {result.citation_sources.map((src) => (
                    <button
                      key={src.chunk_id}
                      type="button"
                      onClick={() => openSourceByIndex(src.citation_index)}
                      className="flex flex-col items-start rounded-lg border border-slate-200 bg-slate-50/60 p-3 text-left transition hover:border-blue-400 hover:bg-blue-50/40"
                    >
                      <div className="flex w-full items-center justify-between gap-2">
                        <div className="flex items-center gap-1.5">
                          <span className="rounded bg-blue-600 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-white">
                            [{src.citation_index}]
                          </span>
                          <span className="font-mono text-xs font-semibold text-slate-900">
                            {src.doc_code}
                          </span>
                        </div>
                        <DocStatusBadge status={src.doc_status} />
                      </div>
                      <div className="mt-1.5 line-clamp-1 text-xs font-medium text-slate-800">
                        {src.section_heading}
                      </div>
                      <div className="mt-1 flex w-full items-center justify-between font-mono text-[11px] text-slate-500">
                        <span>p.{src.page_number}</span>
                        <span>
                          {src.rerank_score !== null
                            ? `rerank ${src.rerank_score.toFixed(2)}`
                            : `rrf ${src.rrf_score.toFixed(4)}`}
                        </span>
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            )}

            <LatencyBar latency={result.latency_ms} />
          </div>

          {/* Independent Claim-Level Verification Breakdown */}
          {result.claims.length > 0 && (
            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  Independent Claim-Level Verification
                </h2>
                <p className="text-xs text-slate-600">
                  Every atomic claim is audited independently against its cited chunk text via quote
                  alignment, lexical overlap, numeric consistency, and entailment checks.
                </p>
              </div>

              <div className="space-y-3">
                {result.claims.map((claim) => (
                  <div
                    key={claim.claim_index}
                    className="rounded-lg border border-slate-200 bg-slate-50/50 p-4 space-y-2.5"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <p className="text-sm font-medium text-slate-900">{claim.claim_text}</p>
                      <ClaimStatusBadge status={claim.status} />
                    </div>

                    {claim.supporting_quote && (
                      <blockquote className="border-l-2 border-blue-400 pl-3 text-xs italic text-slate-600">
                        "{claim.supporting_quote}"
                      </blockquote>
                    )}

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-slate-500">Citations:</span>
                        {claim.cited_chunk_ids.map((cid) => (
                          <button
                            key={cid}
                            type="button"
                            onClick={() => openSourceByChunkId(cid, claim.supporting_quote)}
                            className="rounded border border-blue-200 bg-blue-50 px-2 py-0.5 font-mono text-[11px] font-medium text-blue-800 hover:bg-blue-600 hover:text-white"
                          >
                            {cid}
                          </button>
                        ))}
                      </div>

                      <div className="flex flex-wrap gap-3 font-mono text-[11px] text-slate-600 tabular-nums">
                        <span>Support: {(claim.support_score * 100).toFixed(0)}%</span>
                        <span>Quote: {(claim.quote_match_score * 100).toFixed(0)}%</span>
                        <span>Lexical: {(claim.lexical_overlap_score * 100).toFixed(0)}%</span>
                        <span>Numeric: {(claim.numeric_consistency_score * 100).toFixed(0)}%</span>
                        {claim.nli_entailment_score !== null && (
                          <span>NLI: {(claim.nli_entailment_score * 100).toFixed(0)}%</span>
                        )}
                      </div>
                    </div>

                    <div className="text-[11px] text-slate-500">{claim.explanation}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Verbatim Raw Model Output Toggle */}
          <div className="rounded-xl border border-slate-200 bg-white px-5 py-3 shadow-sm">
            <button
              type="button"
              onClick={() => setShowRawOutput((prev) => !prev)}
              className="flex w-full items-center justify-between text-xs font-semibold text-slate-700"
            >
              <span>Inspect Verbatim Raw Model Output (Separate from Validated Application Output)</span>
              {showRawOutput ? (
                <ChevronDown className="h-4 w-4" />
              ) : (
                <ChevronRight className="h-4 w-4" />
              )}
            </button>
            {showRawOutput && (
              <pre className="mt-3 max-h-72 overflow-auto rounded-lg bg-slate-950 p-3.5 font-mono text-xs text-slate-100">
                {result.raw_model_output}
              </pre>
            )}
          </div>
        </div>
      )}

      <EvidenceDrawer
        open={drawerOpen}
        onOpenChange={setDrawerOpen}
        source={activeSource}
        highlightQuote={highlightQuote}
      />
    </div>
  );
}
