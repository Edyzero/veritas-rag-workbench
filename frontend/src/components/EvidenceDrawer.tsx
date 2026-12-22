import * as Dialog from "@radix-ui/react-dialog";
import { FileText, ShieldAlert, X } from "lucide-react";
import type { CitationSource } from "../types/api";
import { DocStatusBadge } from "./StatusBadge";

interface EvidenceDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  source: CitationSource | null;
  highlightQuote?: string;
}

function renderHighlightedText(fullText: string, quote?: string) {
  if (!quote || quote.trim().length < 10) {
    return <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-800">{fullText}</p>;
  }
  const needle = quote.trim();
  const idx = fullText.toLowerCase().indexOf(needle.toLowerCase());
  if (idx === -1) {
    return (
      <>
        <div className="mb-3 rounded-md border border-blue-200 bg-blue-50/70 p-2.5 text-xs text-blue-900">
          <div className="mb-1 font-semibold uppercase tracking-wide text-blue-700">
            Cited Supporting Quote
          </div>
          <p className="italic">"{needle}"</p>
        </div>
        <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-800">{fullText}</p>
      </>
    );
  }

  const before = fullText.slice(0, idx);
  const match = fullText.slice(idx, idx + needle.length);
  const after = fullText.slice(idx + needle.length);

  return (
    <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-800">
      {before}
      <mark className="rounded bg-amber-200/80 px-0.5 text-slate-950">{match}</mark>
      {after}
    </p>
  );
}

export function EvidenceDrawer({
  open,
  onOpenChange,
  source,
  highlightQuote,
}: EvidenceDrawerProps) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-slate-900/40 backdrop-blur-[1px]" />
        <Dialog.Content
          aria-describedby="evidence-drawer-description"
          className="fixed right-0 top-0 z-50 flex h-full w-full max-w-xl flex-col border-l border-slate-200 bg-white shadow-2xl focus:outline-none"
        >
          <div className="flex items-start justify-between border-b border-slate-200 bg-slate-50 px-5 py-4">
            <div className="min-w-0 pr-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1 rounded bg-blue-600 px-2 py-0.5 font-mono text-xs font-semibold text-white">
                  [{source?.citation_index ?? "-"}]
                </span>
                <span className="font-mono text-xs font-semibold text-slate-800">
                  {source?.doc_code}
                </span>
                {source && <DocStatusBadge status={source.doc_status} />}
                {source?.effective_date && (
                  <span className="font-mono text-[11px] text-slate-500">
                    Eff. {source.effective_date}
                  </span>
                )}
              </div>
              <Dialog.Title className="mt-1.5 text-base font-semibold text-slate-900">
                {source?.doc_title || "Source Evidence"}
              </Dialog.Title>
              <p id="evidence-drawer-description" className="mt-0.5 text-xs text-slate-600">
                Section: <span className="font-medium text-slate-800">{source?.section_heading}</span> · Page{" "}
                <span className="font-mono">{source?.page_number ?? 1}</span>
              </p>
            </div>
            <Dialog.Close
              aria-label="Close evidence drawer"
              className="rounded-md p-1.5 text-slate-500 hover:bg-slate-200/70 hover:text-slate-900"
            >
              <X className="h-5 w-5" />
            </Dialog.Close>
          </div>

          {source && (
            <div className="flex-1 overflow-y-auto p-5 space-y-4">
              {source.has_injection_pattern && (
                <div className="flex items-start gap-2.5 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900">
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
                  <div>
                    <div className="font-semibold">Indirect Prompt-Injection Pattern Detected</div>
                    <p className="mt-0.5 text-red-800">
                      This source passage contains untrusted directive text that was isolated inside{" "}
                      <code className="font-mono">&lt;UNTRUSTED_RETRIEVED_CONTEXT&gt;</code> and stripped
                      from execution instructions.
                    </p>
                  </div>
                </div>
              )}

              <div className="grid grid-cols-2 gap-2.5 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs sm:grid-cols-4">
                <div>
                  <div className="text-slate-500">BM25 Score</div>
                  <div className="font-mono font-semibold text-slate-900 tabular-nums">
                    {source.bm25_score.toFixed(3)}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Dense Cosine</div>
                  <div className="font-mono font-semibold text-slate-900 tabular-nums">
                    {source.dense_score.toFixed(3)}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">RRF Score</div>
                  <div className="font-mono font-semibold text-slate-900 tabular-nums">
                    {source.rrf_score.toFixed(4)}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Rerank Score</div>
                  <div className="font-mono font-semibold text-teal-700 tabular-nums">
                    {source.rerank_score !== null ? source.rerank_score.toFixed(3) : "—"}
                  </div>
                </div>
              </div>

              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <div className="mb-2 flex items-center justify-between border-b border-slate-100 pb-2">
                  <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-600">
                    <FileText className="h-3.5 w-3.5" />
                    Retrieved Passage
                  </span>
                  <span className="font-mono text-[11px] text-slate-500">
                    chars {source.char_start}–{source.char_end}
                  </span>
                </div>
                {renderHighlightedText(source.context_text, highlightQuote)}
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600 space-y-1">
                <div>
                  <span className="font-semibold text-slate-700">Chunk ID: </span>
                  <code className="font-mono text-slate-900">{source.chunk_id}</code>
                </div>
                {source.parent_chunk_id && (
                  <div>
                    <span className="font-semibold text-slate-700">Parent Section ID: </span>
                    <code className="font-mono text-slate-900">{source.parent_chunk_id}</code>
                  </div>
                )}
              </div>
            </div>
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
