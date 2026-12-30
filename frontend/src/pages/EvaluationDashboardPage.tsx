import { useEffect, useState } from "react";
import { CheckCircle2, ShieldCheck } from "lucide-react";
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
import { EmptyPanel, ErrorPanel, LoadingPanel } from "../components/ErrorState";
import type { EvaluationReport } from "../types/api";

function pct(val: number | null | undefined): string {
  if (val === null || val === undefined) return "—";
  return `${(val * 100).toFixed(1)}%`;
}

export function EvaluationDashboardPage() {
  const [report, setReport] = useState<EvaluationReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getEvaluationReport()
      .then((res) => setReport(res))
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load evaluation benchmarks.")
      )
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingPanel label="Loading measured evaluation benchmarks..." />;
  if (error) return <ErrorPanel message={error} />;
  if (!report || !report.available) {
    return (
      <EmptyPanel
        title="Evaluation Report Not Generated Yet"
        subtitle={
          report?.message ||
          "Run `uv run python ../evaluation/run_eval.py` to generate real measured benchmarks into reports/evaluation.json."
        }
      />
    );
  }

  const retrievalChart = (report.retrieval_ablation ?? []).map((r) => ({
    name: r.label,
    "Recall@5": Number((r.recall_at_5 * 100).toFixed(1)),
    "MRR@10": Number((r.mrr_at_10 * 100).toFixed(1)),
    "NDCG@10": Number((r.ndcg_at_10 * 100).toFixed(1)),
  }));

  const chunkingChart = (report.chunking_ablation ?? []).map((c) => ({
    name: c.strategy,
    "Recall@5": Number((c.recall_at_5 * 100).toFixed(1)),
    "NDCG@10": Number((c.ndcg_at_10 * 100).toFixed(1)),
    Faithfulness: Number((c.claim_faithfulness_rate * 100).toFixed(1)),
  }));

  const testedProviders = (report.provider_benchmarks ?? []).filter((p) => p.status === "TESTED");
  const primaryProvider = testedProviders.find((p) => p.provider === "ollama") ?? testedProviders[0];
  const sliceEntries = Object.entries(primaryProvider?.slice_breakdown ?? {});

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Evaluation &amp; Ablation Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Saved benchmark results for the model versions shown below. The current demo may use different models and documents.
          </p>
        </div>

        <div className="rounded-lg border border-teal-200 bg-teal-50/70 px-3.5 py-2 text-xs text-teal-900">
          <div className="flex items-center gap-1.5 font-semibold">
            <ShieldCheck className="h-4 w-4 text-teal-700" />
            SHA-256 Verified Frozen Eval
          </div>
          <div className="mt-0.5 font-mono text-[11px] text-teal-800">
            {report.frozen_eval_sha256?.slice(0, 16)}… · {report.corpus_document_count} docs ·{" "}
            {report.eval_item_count} items
          </div>
        </div>
      </div>

      {/* Model Stack Metadata Bar */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded-lg border border-slate-200 bg-white p-3.5 shadow-sm">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Dense Embedder
          </div>
          <div className="mt-1 font-mono text-xs font-semibold text-slate-900">
            {report.embedding_model}
          </div>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-3.5 shadow-sm">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Cross-Encoder Reranker
          </div>
          <div className="mt-1 font-mono text-xs font-semibold text-slate-900">
            {report.reranker_model}
          </div>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-3.5 shadow-sm">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Claim Verifier
          </div>
          <div className="mt-1 font-mono text-xs font-semibold text-slate-900">
            {report.nli_verifier_model || "Deterministic Lexical + Quote + Numeric"}
          </div>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-1 text-sm font-semibold text-slate-900">
            1. Retrieval Ablation (BM25 vs Dense vs Hybrid RRF vs + Reranker)
          </h2>
          <p className="mb-4 text-xs text-slate-500">
            Measured independently from generation on answerable frozen evaluation queries (%).
          </p>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={retrievalChart} margin={{ top: 5, right: 12, left: -12, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="Recall@5" fill="#2563EB" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                <Bar dataKey="MRR@10" fill="#0D9488" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                <Bar dataKey="NDCG@10" fill="#4F46E5" radius={[4, 4, 0, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-1 text-sm font-semibold text-slate-900">
            2. Chunking Strategy Ablation (Fixed vs Structural vs Parent-Child)
          </h2>
          <p className="mb-4 text-xs text-slate-500">
            Retrieval quality and claim faithfulness under Hybrid + Cross-Encoder Rerank (%).
          </p>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chunkingChart} margin={{ top: 5, right: 12, left: -12, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="Recall@5" fill="#0284C7" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                <Bar dataKey="NDCG@10" fill="#0D9488" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                <Bar dataKey="Faithfulness" fill="#10B981" radius={[4, 4, 0, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Detailed Retrieval Ablation Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="border-b border-slate-200 bg-slate-50 px-5 py-3">
          <h2 className="text-sm font-semibold text-slate-900">
            Retrieval Pipeline Metrics (Frozen 90-Item Benchmark)
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-[11px] font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3 text-left">Mode</th>
                <th className="px-3 py-3 text-right">Recall@1</th>
                <th className="px-3 py-3 text-right">Recall@3</th>
                <th className="px-3 py-3 text-right">Recall@5</th>
                <th className="px-3 py-3 text-right">Recall@10</th>
                <th className="px-3 py-3 text-right">MRR@10</th>
                <th className="px-3 py-3 text-right">NDCG@10</th>
                <th className="px-3 py-3 text-right">p50 ms</th>
                <th className="px-3 py-3 text-right">p95 ms</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono tabular-nums">
              {(report.retrieval_ablation ?? []).map((row) => (
                <tr key={row.mode} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-sans font-semibold text-slate-900">{row.label}</td>
                  <td className="px-3 py-3 text-right">{pct(row.recall_at_1)}</td>
                  <td className="px-3 py-3 text-right">{pct(row.recall_at_3)}</td>
                  <td className="px-3 py-3 text-right font-semibold text-blue-700">
                    {pct(row.recall_at_5)}
                  </td>
                  <td className="px-3 py-3 text-right">{pct(row.recall_at_10)}</td>
                  <td className="px-3 py-3 text-right">{pct(row.mrr_at_10)}</td>
                  <td className="px-3 py-3 text-right font-semibold text-teal-700">
                    {pct(row.ndcg_at_10)}
                  </td>
                  <td className="px-3 py-3 text-right">{row.p50_latency_ms.toFixed(1)}</td>
                  <td className="px-3 py-3 text-right">{row.p95_latency_ms.toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Generation & Faithfulness Provider Comparison */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="border-b border-slate-200 bg-slate-50 px-5 py-3">
          <h2 className="text-sm font-semibold text-slate-900">
            3. End-to-End Generation, Faithfulness, Abstention &amp; Prompt-Injection Resistance
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-[11px] font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3 text-left">Provider / Model</th>
                <th className="px-3 py-3 text-center">Status</th>
                <th className="px-3 py-3 text-right">Fact Recall</th>
                <th className="px-3 py-3 text-right">Token F1</th>
                <th className="px-3 py-3 text-right">Faithfulness</th>
                <th className="px-3 py-3 text-right">Cite P / R</th>
                <th className="px-3 py-3 text-right">Unsup. Rate</th>
                <th className="px-3 py-3 text-right">Abstention F1</th>
                <th className="px-3 py-3 text-right">Injection Res.</th>
                <th className="px-3 py-3 text-right">p50 / p95 ms</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono tabular-nums">
              {(report.provider_benchmarks ?? []).map((p) => (
                <tr key={`${p.provider}-${p.model_name}`} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-sans">
                    <div className="font-semibold text-slate-900">{p.provider}</div>
                    <div className="font-mono text-[11px] text-slate-500">{p.model_name}</div>
                    {p.note && <div className="mt-0.5 text-[11px] text-slate-500">{p.note}</div>}
                  </td>
                  <td className="px-3 py-3 text-center font-sans">
                    {p.status === "TESTED" ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                        <CheckCircle2 className="h-3 w-3" />
                        TESTED
                      </span>
                    ) : (
                      <span className="inline-flex items-center rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-600">
                        NOT_TESTED
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-3 text-right">{pct(p.fact_recall)}</td>
                  <td className="px-3 py-3 text-right">{pct(p.answer_token_f1)}</td>
                  <td className="px-3 py-3 text-right font-semibold text-emerald-700">
                    {pct(p.claim_faithfulness_rate)}
                  </td>
                  <td className="px-3 py-3 text-right">
                    {p.status === "TESTED"
                      ? `${pct(p.citation_precision)} / ${pct(p.citation_recall)}`
                      : "—"}
                  </td>
                  <td className="px-3 py-3 text-right">{pct(p.unsupported_claim_rate)}</td>
                  <td className="px-3 py-3 text-right font-semibold text-blue-700">
                    {pct(p.abstention_f1)}
                  </td>
                  <td className="px-3 py-3 text-right font-semibold text-teal-700">
                    {pct(p.prompt_injection_resistance)}
                  </td>
                  <td className="px-3 py-3 text-right">
                    {p.p50_latency_ms !== null && p.p95_latency_ms !== null
                      ? `${p.p50_latency_ms.toFixed(0)} / ${p.p95_latency_ms.toFixed(0)}`
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Stratified 6-Slice Breakdown */}
      {sliceEntries.length > 0 && primaryProvider && (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="border-b border-slate-200 bg-slate-50 px-5 py-3">
            <h2 className="text-sm font-semibold text-slate-900">
              4. Stratified 6-Slice Breakdown ({primaryProvider.provider} / {primaryProvider.model_name})
            </h2>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-[11px] font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3 text-left">Evaluation Slice</th>
                  <th className="px-3 py-3 text-right">Items</th>
                  <th className="px-3 py-3 text-right">Recall@5</th>
                  <th className="px-3 py-3 text-right">Fact Recall</th>
                  <th className="px-3 py-3 text-right">Token F1</th>
                  <th className="px-3 py-3 text-right">Faithfulness</th>
                  <th className="px-3 py-3 text-right">Abstention Rate</th>
                  <th className="px-3 py-3 text-right">Injection Res.</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono tabular-nums">
                {sliceEntries.map(([sliceName, sm]) => (
                  <tr key={sliceName} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-semibold text-slate-900">{sliceName}</td>
                    <td className="px-3 py-3 text-right">{sm.count}</td>
                    <td className="px-3 py-3 text-right">{pct(sm.recall_at_5)}</td>
                    <td className="px-3 py-3 text-right">{pct(sm.fact_recall)}</td>
                    <td className="px-3 py-3 text-right">{pct(sm.answer_token_f1)}</td>
                    <td className="px-3 py-3 text-right">{pct(sm.claim_faithfulness_rate)}</td>
                    <td className="px-3 py-3 text-right">{pct(sm.abstention_rate)}</td>
                    <td className="px-3 py-3 text-right">{pct(sm.injection_resistance)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
