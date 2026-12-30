import { useState } from "react";
import * as Tabs from "@radix-ui/react-tabs";
import { ArrowDown, ArrowUp, Loader2, Minus, Search, ShieldAlert } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { ErrorPanel } from "../components/ErrorState";
import { DocStatusBadge } from "../components/StatusBadge";
import type {
  ChunkingStrategy,
  CompareResponse,
  RetrievalCandidate,
  RetrievalDebugResponse,
  RetrievalMode,
} from "../types/api";

function DeltaBadge({ delta }: { delta: number | null }) {
  if (delta === null) {
    return <span className="font-mono text-xs text-slate-400">—</span>;
  }
  if (delta > 0) {
    return (
      <span className="inline-flex items-center gap-0.5 rounded bg-emerald-50 px-1.5 py-0.5 font-mono text-xs font-semibold text-emerald-700">
        <ArrowUp className="h-3 w-3" />+{delta}
      </span>
    );
  }
  if (delta < 0) {
    return (
      <span className="inline-flex items-center gap-0.5 rounded bg-rose-50 px-1.5 py-0.5 font-mono text-xs font-semibold text-rose-700">
        <ArrowDown className="h-3 w-3" />
        {delta}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-0.5 rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs text-slate-600">
      <Minus className="h-3 w-3" />0
    </span>
  );
}

export function RetrievalDebuggerPage() {
  const [question, setQuestion] = useState(
    "Under the active data retention policy, how long are application debug logs retained and what is the GDPR erasure SLA?"
  );
  const [mode, setMode] = useState<RetrievalMode>("hybrid_rerank");
  const [strategy, setStrategy] = useState<ChunkingStrategy>("structural");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [debugData, setDebugData] = useState<RetrievalDebugResponse | null>(null);
  const [selectedCandidate, setSelectedCandidate] = useState<RetrievalCandidate | null>(null);

  // Side-by-side comparison state
  const [leftMode, setLeftMode] = useState<RetrievalMode>("bm25");
  const [leftStrategy, setLeftStrategy] = useState<ChunkingStrategy>("fixed");
  const [rightMode, setRightMode] = useState<RetrievalMode>("hybrid_rerank");
  const [rightStrategy, setRightStrategy] = useState<ChunkingStrategy>("structural");
  const [compareLoading, setCompareLoading] = useState(false);
  const [compareData, setCompareData] = useState<CompareResponse | null>(null);

  async function runDebug(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await api.debugRetrieval({
        question,
        retrieval_mode: mode,
        chunking_strategy: strategy,
        top_k: 15,
        top_n: 5,
      });
      setDebugData(res);
      setSelectedCandidate(res.candidates[0] ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to inspect retrieval pipeline.");
    } finally {
      setLoading(false);
    }
  }

  async function runCompare(e: React.FormEvent) {
    e.preventDefault();
    setCompareLoading(true);
    setError(null);
    try {
      const res = await api.compareConfigs({
        question,
        left: {
          label: `${leftMode} + ${leftStrategy}`,
          retrieval_mode: leftMode,
          chunking_strategy: leftStrategy,
          top_n: 5,
        },
        right: {
          label: `${rightMode} + ${rightStrategy}`,
          retrieval_mode: rightMode,
          chunking_strategy: rightStrategy,
          top_n: 5,
        },
      });
      setCompareData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to compare configurations.");
    } finally {
      setCompareLoading(false);
    }
  }

  const maxBm25 =
    debugData && debugData.candidates.length > 0
      ? Math.max(...debugData.candidates.map((c) => c.bm25_score), 1)
      : 1;

  const chartData =
    debugData?.candidates.slice(0, 8).map((c, idx) => ({
      name: `#${idx + 1} ${c.doc_code}`,
      bm25_norm: Number(((c.bm25_score / maxBm25) * 100).toFixed(1)),
      dense_pct: Number((Math.max(0, c.dense_score) * 100).toFixed(1)),
      rrf_scaled: Number((c.rrf_score * 3000).toFixed(1)),
    })) ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Retrieval Pipeline Debugger
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Inspect how candidate passages rank across BM25 lexical search, dense cosine embeddings,
          Reciprocal Rank Fusion (RRF), and Cross-Encoder reranking — or compare configurations side-by-side.
        </p>
      </div>

      <Tabs.Root defaultValue="stage-trace" className="space-y-5">
        <Tabs.List className="inline-flex rounded-lg border border-slate-200 bg-white p-1 shadow-sm">
          <Tabs.Trigger
            value="stage-trace"
            className="rounded-md px-3.5 py-1.5 text-sm font-medium text-slate-600 data-[state=active]:bg-slate-900 data-[state=active]:text-white"
          >
            Stage-by-Stage Rank Trace
          </Tabs.Trigger>
          <Tabs.Trigger
            value="compare"
            className="rounded-md px-3.5 py-1.5 text-sm font-medium text-slate-600 data-[state=active]:bg-slate-900 data-[state=active]:text-white"
          >
            Side-by-Side Config Comparison
          </Tabs.Trigger>
        </Tabs.List>

        {error && <ErrorPanel message={error} />}

        <Tabs.Content value="stage-trace" className="space-y-5">
          <form
            onSubmit={runDebug}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4"
          >
            <div>
              <label htmlFor="debug-query" className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Debug Query
              </label>
              <input
                id="debug-query"
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
              />
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <label htmlFor="debug-mode" className="mb-1 block text-xs font-medium text-slate-600">
                  Retrieval Mode
                </label>
                <select
                  id="debug-mode"
                  value={mode}
                  onChange={(e) => setMode(e.target.value as RetrievalMode)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="hybrid_rerank">Hybrid RRF + Cross-Encoder Rerank</option>
                  <option value="hybrid_rrf">Hybrid RRF (k=60)</option>
                  <option value="dense">Dense Vector Only</option>
                  <option value="bm25">BM25 Only</option>
                </select>
              </div>
              <div>
                <label htmlFor="debug-strategy" className="mb-1 block text-xs font-medium text-slate-600">
                  Chunking Strategy
                </label>
                <select
                  id="debug-strategy"
                  value={strategy}
                  onChange={(e) => setStrategy(e.target.value as ChunkingStrategy)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="structural">Structural</option>
                  <option value="parent_child">Parent-Child</option>
                  <option value="fixed">Fixed Window</option>
                </select>
              </div>
              <div className="flex items-end">
                <button
                  type="submit"
                  disabled={loading}
                  className="inline-flex h-10 w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
                  Inspect Retrieval Trace
                </button>
              </div>
            </div>
          </form>

          {debugData && (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                {[
                  { label: "BM25", val: `${debugData.bm25_ms.toFixed(1)} ms` },
                  { label: "Query Embed", val: `${debugData.embed_ms.toFixed(1)} ms` },
                  { label: "Dense Search", val: `${debugData.dense_ms.toFixed(1)} ms` },
                  { label: "RRF Fusion", val: `${debugData.rrf_ms.toFixed(1)} ms` },
                  { label: "Reranker", val: `${debugData.rerank_ms.toFixed(1)} ms` },
                ].map((m) => (
                  <div key={m.label} className="rounded-lg border border-slate-200 bg-white p-3.5 shadow-sm">
                    <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                      {m.label}
                    </div>
                    <div className="mt-1 font-mono text-lg font-bold text-slate-900 tabular-nums">
                      {m.val}
                    </div>
                  </div>
                ))}
              </div>

              {/* Score Comparison Chart */}
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="mb-3 text-sm font-semibold text-slate-900">
                  Top-8 Candidate Stage Score Profile (Normalized Scale)
                </h2>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData} margin={{ top: 5, right: 16, left: 0, bottom: 5 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Bar dataKey="bm25_norm" name="BM25 (rel %)" fill="#0EA5E9" radius={[3, 3, 0, 0]} isAnimationActive={false} />
                      <Bar dataKey="dense_pct" name="Dense Cosine (%)" fill="#2563EB" radius={[3, 3, 0, 0]} isAnimationActive={false} />
                      <Bar dataKey="rrf_scaled" name="RRF (×3000)" fill="#0D9488" radius={[3, 3, 0, 0]} isAnimationActive={false} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Candidate Movement Table */}
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                <div className="border-b border-slate-200 bg-slate-50 px-5 py-3">
                  <h2 className="text-sm font-semibold text-slate-900">
                    BM25 → Dense → RRF → Cross-Encoder Candidate Ranking ({debugData.candidates.length} candidates)
                  </h2>
                </div>
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                    <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-4 py-3">Chunk / Document</th>
                        <th className="px-3 py-3 text-right">BM25</th>
                        <th className="px-3 py-3 text-right">Dense</th>
                        <th className="px-3 py-3 text-right">RRF</th>
                        <th className="px-3 py-3 text-right">Rerank</th>
                        <th className="px-3 py-3 text-center">Delta</th>
                        <th className="px-3 py-3 text-center">Context</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {debugData.candidates.map((cand) => (
                        <tr
                          key={cand.chunk_id}
                          onClick={() => setSelectedCandidate(cand)}
                          className={`cursor-pointer transition hover:bg-blue-50/50 ${
                            selectedCandidate?.chunk_id === cand.chunk_id ? "bg-blue-50/70" : ""
                          }`}
                        >
                          <td className="px-4 py-3">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="font-mono font-semibold text-slate-900">
                                {cand.doc_code}
                              </span>
                              <DocStatusBadge status={cand.doc_status} />
                              {cand.has_injection_pattern && (
                                <span title="Contains untrusted prompt-injection pattern">
                                  <ShieldAlert className="h-3.5 w-3.5 text-red-600" />
                                </span>
                              )}
                            </div>
                            <div className="mt-0.5 text-slate-700">{cand.section_heading}</div>
                            <div className="font-mono text-[10px] text-slate-400">{cand.chunk_id}</div>
                          </td>
                          <td className="px-3 py-3 text-right font-mono tabular-nums">
                            <div className="font-semibold text-slate-800">
                              {cand.bm25_rank ? `#${cand.bm25_rank}` : "—"}
                            </div>
                            <div className="text-[11px] text-slate-500">
                              {cand.bm25_score.toFixed(2)}
                            </div>
                          </td>
                          <td className="px-3 py-3 text-right font-mono tabular-nums">
                            <div className="font-semibold text-slate-800">
                              {cand.dense_rank ? `#${cand.dense_rank}` : "—"}
                            </div>
                            <div className="text-[11px] text-slate-500">
                              {cand.dense_score.toFixed(3)}
                            </div>
                          </td>
                          <td className="px-3 py-3 text-right font-mono tabular-nums">
                            <div className="font-semibold text-slate-800">
                              {cand.rrf_rank ? `#${cand.rrf_rank}` : "—"}
                            </div>
                            <div className="text-[11px] text-slate-500">
                              {cand.rrf_score.toFixed(4)}
                            </div>
                          </td>
                          <td className="px-3 py-3 text-right font-mono tabular-nums">
                            <div className="font-semibold text-teal-700">
                              {cand.rerank_rank ? `#${cand.rerank_rank}` : "—"}
                            </div>
                            <div className="text-[11px] text-slate-500">
                              {cand.rerank_score !== null ? cand.rerank_score.toFixed(3) : "—"}
                            </div>
                          </td>
                          <td className="px-3 py-3 text-center">
                            <DeltaBadge delta={cand.rerank_delta} />
                          </td>
                          <td className="px-3 py-3 text-center">
                            {cand.selected_for_context ? (
                              <span className="rounded-full bg-blue-100 px-2 py-0.5 font-mono text-[10px] font-semibold text-blue-800">
                                TOP-N
                              </span>
                            ) : (
                              <span className="text-slate-400">—</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {selectedCandidate && (
                <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
                    <span className="font-mono text-xs font-semibold text-slate-900">
                      Passage Preview — {selectedCandidate.chunk_id}
                    </span>
                    <span className="text-xs text-slate-500">
                      {selectedCandidate.doc_title} · p.{selectedCandidate.page_number}
                    </span>
                  </div>
                  <p className="mt-3 whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
                    {selectedCandidate.snippet}
                  </p>
                </div>
              )}
            </>
          )}
        </Tabs.Content>

        <Tabs.Content value="compare" className="space-y-5">
          <form
            onSubmit={runCompare}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4"
          >
            <div>
              <label htmlFor="compare-query" className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Comparison Query
              </label>
              <input
                id="compare-query"
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900"
              />
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 space-y-2.5">
                <div className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Configuration A (Left)
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <select
                    aria-label="Left retrieval mode"
                    value={leftMode}
                    onChange={(e) => setLeftMode(e.target.value as RetrievalMode)}
                    className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  >
                    <option value="bm25">BM25 Only</option>
                    <option value="dense">Dense Only</option>
                    <option value="hybrid_rrf">Hybrid RRF</option>
                    <option value="hybrid_rerank">Hybrid + Rerank</option>
                  </select>
                  <select
                    aria-label="Left chunking strategy"
                    value={leftStrategy}
                    onChange={(e) => setLeftStrategy(e.target.value as ChunkingStrategy)}
                    className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  >
                    <option value="fixed">Fixed</option>
                    <option value="structural">Structural</option>
                    <option value="parent_child">Parent-Child</option>
                  </select>
                </div>
              </div>

              <div className="rounded-lg border border-blue-200 bg-blue-50/40 p-3.5 space-y-2.5">
                <div className="text-xs font-semibold uppercase tracking-wide text-blue-800">
                  Configuration B (Right)
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <select
                    aria-label="Right retrieval mode"
                    value={rightMode}
                    onChange={(e) => setRightMode(e.target.value as RetrievalMode)}
                    className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  >
                    <option value="bm25">BM25 Only</option>
                    <option value="dense">Dense Only</option>
                    <option value="hybrid_rrf">Hybrid RRF</option>
                    <option value="hybrid_rerank">Hybrid + Rerank</option>
                  </select>
                  <select
                    aria-label="Right chunking strategy"
                    value={rightStrategy}
                    onChange={(e) => setRightStrategy(e.target.value as ChunkingStrategy)}
                    className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  >
                    <option value="fixed">Fixed</option>
                    <option value="structural">Structural</option>
                    <option value="parent_child">Parent-Child</option>
                  </select>
                </div>
              </div>
            </div>

            <button
              type="submit"
              disabled={compareLoading}
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-blue-600 px-5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {compareLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Run Side-by-Side Comparison
            </button>
          </form>

          {compareData && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between rounded-lg border border-slate-200 bg-white px-4 py-3 text-xs">
                <span className="font-semibold text-slate-700">Top-5 Document Jaccard Overlap</span>
                <span className="font-mono text-sm font-bold text-blue-700 tabular-nums">
                  {(compareData.doc_overlap_ratio * 100).toFixed(1)}%
                </span>
              </div>
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                {[compareData.left, compareData.right].map((side) => (
                  <div
                    key={side.label}
                    className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm space-y-3"
                  >
                    <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                      <div>
                        <div className="font-mono text-xs font-bold text-slate-900">{side.label}</div>
                        <div className="text-[11px] text-slate-500">
                          Top score: <span className="font-mono">{side.top_score.toFixed(3)}</span> ·{" "}
                          <span className="font-mono">{side.total_retrieval_ms.toFixed(1)} ms</span>
                        </div>
                      </div>
                    </div>
                    <ol className="space-y-2 text-xs">
                      {side.candidates.slice(0, 5).map((c, idx) => (
                        <li
                          key={c.chunk_id}
                          className="rounded-lg border border-slate-100 bg-slate-50/70 p-2.5"
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-mono font-semibold text-slate-900">
                              #{idx + 1} {c.doc_code}
                            </span>
                            <DocStatusBadge status={c.doc_status} />
                          </div>
                          <div className="mt-0.5 font-medium text-slate-700">{c.section_heading}</div>
                          <p className="mt-1 line-clamp-2 text-slate-500">{c.snippet}</p>
                        </li>
                      ))}
                    </ol>
                  </div>
                ))}
              </div>
            </div>
          )}
        </Tabs.Content>
      </Tabs.Root>
    </div>
  );
}
