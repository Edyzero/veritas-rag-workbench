import type { LatencyBreakdown } from "../types/api";

const SEGMENTS: Array<{
  key: keyof LatencyBreakdown;
  label: string;
  color: string;
}> = [
  { key: "bm25_ms", label: "BM25", color: "bg-sky-500" },
  { key: "embed_ms", label: "Embed", color: "bg-blue-600" },
  { key: "dense_ms", label: "Dense", color: "bg-indigo-500" },
  { key: "rrf_ms", label: "RRF", color: "bg-cyan-500" },
  { key: "rerank_ms", label: "Rerank", color: "bg-teal-600" },
  { key: "generate_ms", label: "Generate", color: "bg-violet-600" },
  { key: "verify_ms", label: "Verify", color: "bg-emerald-600" },
];

export function LatencyBar({ latency }: { latency: LatencyBreakdown }) {
  const sum = SEGMENTS.reduce((acc, s) => acc + Math.max(0, latency[s.key] || 0), 0) || 1;

  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="font-semibold uppercase tracking-wide text-slate-600">
          Pipeline Latency Breakdown
        </span>
        <span className="font-mono font-semibold text-slate-900 tabular-nums">
          Total: {latency.total_ms.toFixed(1)} ms
        </span>
      </div>

      <div
        className="flex h-2.5 w-full overflow-hidden rounded-full bg-slate-200"
        role="img"
        aria-label={`Pipeline latency total ${latency.total_ms.toFixed(1)} milliseconds`}
      >
        {SEGMENTS.map((seg) => {
          const value = Math.max(0, latency[seg.key] || 0);
          if (value <= 0) return null;
          const pct = Math.max(2, (value / sum) * 100);
          return (
            <div
              key={seg.key}
              className={`${seg.color} transition-all`}
              style={{ width: `${pct}%` }}
              title={`${seg.label}: ${value.toFixed(1)} ms`}
            />
          );
        })}
      </div>

      <div className="mt-2.5 flex flex-wrap gap-x-4 gap-y-1.5 text-[11px] text-slate-600">
        {SEGMENTS.map((seg) => (
          <div key={seg.key} className="inline-flex items-center gap-1.5">
            <span className={`h-2 w-2 rounded-full ${seg.color}`} />
            <span>{seg.label}:</span>
            <span className="font-mono font-medium text-slate-800 tabular-nums">
              {(latency[seg.key] || 0).toFixed(1)}ms
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
