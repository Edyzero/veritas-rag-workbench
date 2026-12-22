import { useCallback, useEffect, useState } from "react";
import { Download, ThumbsDown, ThumbsUp } from "lucide-react";
import { api } from "../api/client";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "../components/ErrorState";
import { AbstentionBadge, InjectionBadge } from "../components/StatusBadge";
import type { HistoryListItem } from "../types/api";

export function QueryHistoryPage() {
  const [items, setItems] = useState<HistoryListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 15;

  const [search, setSearch] = useState("");
  const [retrievalMode, setRetrievalMode] = useState("");
  const [provider, setProvider] = useState("");
  const [abstained, setAbstained] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listHistory({
        page,
        page_size: pageSize,
        search: search || undefined,
        retrieval_mode: retrievalMode || undefined,
        provider: provider || undefined,
        abstained: abstained || undefined,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load query history.");
    } finally {
      setLoading(false);
    }
  }, [page, search, retrievalMode, provider, abstained]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  async function handleFeedback(id: string, vote: "up" | "down") {
    try {
      await api.submitFeedback(id, vote);
      setItems((prev) =>
        prev.map((row) => (row.id === id ? { ...row, user_feedback: vote } : row))
      );
    } catch {
      // ignore
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Query History &amp; Audit Log
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Search, filter, review telemetry and user feedback, and export formula-safe CSV or JSON
            audit records.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <a
            href={api.exportHistoryUrl("csv")}
            download="veritas-query-history.csv"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-800 shadow-sm hover:bg-slate-50"
          >
            <Download className="h-3.5 w-3.5 text-teal-600" />
            Export CSV
          </a>
          <a
            href={api.exportHistoryUrl("json")}
            download="veritas-query-history.json"
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-slate-800"
          >
            <Download className="h-3.5 w-3.5 text-blue-400" />
            Export JSON
          </a>
        </div>
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4">
        <input
          type="search"
          value={search}
          onChange={(e) => {
            setPage(1);
            setSearch(e.target.value);
          }}
          placeholder="Search questions or answers..."
          aria-label="Search query history"
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
        />
        <select
          aria-label="Filter by retrieval mode"
          value={retrievalMode}
          onChange={(e) => {
            setPage(1);
            setRetrievalMode(e.target.value);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
        >
          <option value="">All Retrieval Modes</option>
          <option value="hybrid_rerank">hybrid_rerank</option>
          <option value="hybrid_rrf">hybrid_rrf</option>
          <option value="dense">dense</option>
          <option value="bm25">bm25</option>
        </select>
        <select
          aria-label="Filter by provider"
          value={provider}
          onChange={(e) => {
            setPage(1);
            setProvider(e.target.value);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
        >
          <option value="">All Providers</option>
          <option value="extractive">extractive</option>
          <option value="ollama">ollama</option>
          <option value="gemini">gemini</option>
        </select>
        <select
          aria-label="Filter by abstention status"
          value={abstained}
          onChange={(e) => {
            setPage(1);
            setAbstained(e.target.value);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
        >
          <option value="">All Outcomes</option>
          <option value="false">Answered</option>
          <option value="true">Abstained Only</option>
        </select>
      </div>

      {error && <ErrorPanel message={error} onRetry={loadHistory} />}

      {loading ? (
        <LoadingPanel label="Loading query audit log..." />
      ) : items.length === 0 ? (
        <EmptyPanel
          title="No queries recorded yet"
          subtitle="Run a question in Ask & Grounded Answer Studio to populate the persistent audit log."
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
              <thead className="bg-slate-50 text-[11px] font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Question &amp; Answer Preview</th>
                  <th className="px-3 py-3">Config</th>
                  <th className="px-3 py-3 text-right">Groundedness</th>
                  <th className="px-3 py-3 text-right">Latency / Tok</th>
                  <th className="px-3 py-3 text-center">Feedback</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-50/70">
                    <td className="max-w-md px-4 py-3">
                      <div className="font-semibold text-slate-900">{row.question}</div>
                      <p className="mt-1 line-clamp-2 text-slate-600">{row.answer_preview}</p>
                      <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                        <span className="font-mono text-[10px] text-slate-400">
                          {new Date(row.created_at).toLocaleString()}
                        </span>
                        {row.abstained && <AbstentionBadge />}
                        {row.injection_detected && <InjectionBadge />}
                      </div>
                    </td>
                    <td className="px-3 py-3 font-mono text-[11px] text-slate-700">
                      <div>{row.provider}</div>
                      <div className="text-slate-500">{row.retrieval_mode}</div>
                      <div className="text-slate-400">{row.chunking_strategy}</div>
                    </td>
                    <td className="px-3 py-3 text-right font-mono tabular-nums">
                      <div className="font-semibold text-slate-900">
                        {(row.groundedness_score * 100).toFixed(0)}%
                      </div>
                      <div className="text-[10px] text-slate-500">
                        cite {(row.citation_validity_rate * 100).toFixed(0)}%
                      </div>
                    </td>
                    <td className="px-3 py-3 text-right font-mono tabular-nums">
                      <div className="text-slate-900">{row.total_ms.toFixed(0)} ms</div>
                      <div className="text-[10px] text-slate-500">{row.total_tokens} tok</div>
                    </td>
                    <td className="px-3 py-3 text-center">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => handleFeedback(row.id, "up")}
                          aria-label="Mark helpful"
                          className={`rounded p-1.5 ${
                            row.user_feedback === "up"
                              ? "bg-emerald-100 text-emerald-700"
                              : "text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                          }`}
                        >
                          <ThumbsUp className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleFeedback(row.id, "down")}
                          aria-label="Mark issue"
                          className={`rounded p-1.5 ${
                            row.user_feedback === "down"
                              ? "bg-rose-100 text-rose-700"
                              : "text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                          }`}
                        >
                          <ThumbsDown className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-600">
            <span className="font-mono tabular-nums">
              Page {page} of {totalPages} ({total} total queries)
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded border border-slate-300 bg-white px-3 py-1 font-medium text-slate-700 disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="rounded border border-slate-300 bg-white px-3 py-1 font-medium text-slate-700 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
