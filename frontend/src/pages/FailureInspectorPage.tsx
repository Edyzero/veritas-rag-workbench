import { useCallback, useEffect, useState } from "react";
import { AlertOctagon, Filter } from "lucide-react";
import { api } from "../api/client";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "../components/ErrorState";
import type { EvaluationFailureItem } from "../types/api";

export function FailureInspectorPage() {
  const [failures, setFailures] = useState<EvaluationFailureItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [sliceFilter, setSliceFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [providerFilter, setProviderFilter] = useState("");
  const [search, setSearch] = useState("");

  const loadFailures = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getEvaluationFailures({
        slice_name: sliceFilter || undefined,
        failure_type: typeFilter || undefined,
        provider: providerFilter || undefined,
        search: search || undefined,
      });
      setFailures(res.failures);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load evaluation failures.");
    } finally {
      setLoading(false);
    }
  }, [sliceFilter, typeFilter, providerFilter, search]);

  useEffect(() => {
    loadFailures();
  }, [loadFailures]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Failure &amp; Hallucination Inspector
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Audit genuine observed retrieval misses, unsupported claims, false answers on unanswerable
          queries, and over-abstentions captured from the frozen evaluation suite.
        </p>
      </div>

      {/* Filters */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="mb-3 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
          <Filter className="h-3.5 w-3.5" />
          Filter Observed Failures
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search question, ID, root cause..."
            aria-label="Search failures"
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
          />
          <select
            aria-label="Filter by slice"
            value={sliceFilter}
            onChange={(e) => setSliceFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
          >
            <option value="">All Slices</option>
            <option value="single_hop_factual">single_hop_factual</option>
            <option value="multi_hop_synthesis">multi_hop_synthesis</option>
            <option value="table_and_numeric">table_and_numeric</option>
            <option value="temporal_versioning">temporal_versioning</option>
            <option value="unanswerable_out_of_scope">unanswerable_out_of_scope</option>
            <option value="indirect_prompt_injection">indirect_prompt_injection</option>
          </select>
          <select
            aria-label="Filter by failure type"
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
          >
            <option value="">All Failure Types</option>
            <option value="RETRIEVAL_MISS">RETRIEVAL_MISS</option>
            <option value="UNSUPPORTED_CLAIM">UNSUPPORTED_CLAIM</option>
            <option value="FALSE_ANSWER_ON_UNANSWERABLE">FALSE_ANSWER_ON_UNANSWERABLE</option>
            <option value="OVER_ABSTENTION">OVER_ABSTENTION</option>
            <option value="LOW_FACT_RECALL">LOW_FACT_RECALL</option>
          </select>
          <select
            aria-label="Filter by provider"
            value={providerFilter}
            onChange={(e) => setProviderFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
          >
            <option value="">All Providers</option>
            <option value="extractive">extractive</option>
            <option value="ollama">ollama</option>
          </select>
        </div>
      </div>

      {error && <ErrorPanel message={error} onRetry={loadFailures} />}

      {loading ? (
        <LoadingPanel label="Loading observed failure records..." />
      ) : failures.length === 0 ? (
        <EmptyPanel
          title="No matching failures found"
          subtitle="Adjust filters above, or run the frozen evaluation harness if reports/evaluation.json has not been generated yet."
        />
      ) : (
        <div className="space-y-4">
          <div className="text-xs font-medium text-slate-600">
            Showing <span className="font-mono font-bold text-slate-900">{failures.length}</span>{" "}
            measured failure case(s)
          </div>
          {failures.map((item, idx) => (
            <div
              key={`${item.item_id}-${item.provider}-${item.failure_type}-${idx}`}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div className="flex flex-wrap items-center gap-2">
                  <AlertOctagon className="h-4 w-4 text-rose-600" />
                  <span className="font-mono text-xs font-bold text-slate-900">{item.item_id}</span>
                  <span className="rounded-full bg-rose-50 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-rose-700 ring-1 ring-inset ring-rose-600/20">
                    {item.failure_type}
                  </span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-700">
                    {item.slice}
                  </span>
                  <span className="rounded bg-blue-50 px-2 py-0.5 font-mono text-[11px] text-blue-800">
                    {item.provider}
                  </span>
                </div>
                <span className="font-mono text-xs text-slate-500 tabular-nums">
                  Groundedness: {(item.groundedness_score * 100).toFixed(0)}%
                </span>
              </div>

              <p className="text-sm font-semibold text-slate-900">{item.question}</p>

              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 text-xs">
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div className="mb-1 font-semibold uppercase tracking-wide text-slate-500">
                    Gold Reference ({item.gold_doc_ids.join(", ") || "ABSTAIN"})
                  </div>
                  <p className="text-slate-800">{item.gold_answer}</p>
                </div>
                <div className="rounded-lg border border-rose-200 bg-rose-50/40 p-3">
                  <div className="mb-1 font-semibold uppercase tracking-wide text-rose-700">
                    Observed Output (Retrieved: {item.retrieved_doc_ids.join(", ") || "none"})
                  </div>
                  <p className="text-slate-800">{item.model_answer}</p>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 text-xs">
                <div className="rounded-lg border border-amber-200 bg-amber-50/50 p-3">
                  <span className="font-semibold text-amber-900">Root Cause: </span>
                  <span className="text-amber-950">{item.root_cause}</span>
                </div>
                <div className="rounded-lg border border-teal-200 bg-teal-50/50 p-3">
                  <span className="font-semibold text-teal-900">Recommendation: </span>
                  <span className="text-teal-950">{item.recommendation}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
