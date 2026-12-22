import { useCallback, useEffect, useState } from "react";
import {
  FileText,
  Layers,
  Loader2,
  RefreshCw,
  ShieldAlert,
  Trash2,
  Upload,
} from "lucide-react";
import { api } from "../api/client";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "../components/ErrorState";
import { DocStatusBadge } from "../components/StatusBadge";
import type { ChunkingStrategy, DocumentChunkItem, DocumentSummary } from "../types/api";

export function CorpusExplorerPage() {
  const [docs, setDocs] = useState<DocumentSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");

  const [selectedDoc, setSelectedDoc] = useState<DocumentSummary | null>(null);
  const [strategy, setStrategy] = useState<ChunkingStrategy>("structural");
  const [chunks, setChunks] = useState<DocumentChunkItem[]>([]);
  const [chunksLoading, setChunksLoading] = useState(false);

  // Upload state
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadStrategy, setUploadStrategy] = useState<string>("all");
  const [uploading, setUploading] = useState(false);
  const [uploadNotice, setUploadNotice] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.listDocuments({ search: search || undefined });
      setDocs(list);
      setSelectedDoc((prev) => {
        if (prev && list.some((d) => d.id === prev.id)) return prev;
        return list[0] ?? null;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load corpus documents.");
    } finally {
      setLoading(false);
    }
  }, [search]);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  useEffect(() => {
    if (!selectedDoc) {
      setChunks([]);
      return;
    }
    setChunksLoading(true);
    api
      .getDocumentChunks(selectedDoc.id, strategy)
      .then((res) => setChunks(res))
      .catch(() => setChunks([]))
      .finally(() => setChunksLoading(false));
  }, [selectedDoc, strategy]);

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!uploadFile) return;
    setUploading(true);
    setUploadNotice(null);
    setUploadError(null);
    try {
      const res = await api.uploadDocument(uploadFile, uploadStrategy);
      setUploadNotice(res.message);
      setUploadFile(null);
      await loadDocuments();
      setSelectedDoc(res.document);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  }

  async function handleReindex(doc: DocumentSummary) {
    try {
      await api.reindexDocument(doc.id, strategy);
      const updated = await api.getDocumentChunks(doc.id, strategy);
      setChunks(updated);
      await loadDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reindex failed.");
    }
  }

  async function handleDelete(doc: DocumentSummary) {
    try {
      await api.deleteDocument(doc.id);
      if (selectedDoc?.id === doc.id) setSelectedDoc(null);
      await loadDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Corpus &amp; Chunk Explorer
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Ingest PDF, Markdown, or TXT documents with magic-byte validation and inspect exact chunk
          boundaries, character offsets, token counts, and parent-child expansion links.
        </p>
      </div>

      {/* Upload Bar */}
      <form
        onSubmit={handleUpload}
        className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="inline-flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Upload className="h-4 w-4 text-blue-600" />
            Upload &amp; Index Document (.pdf, .md, .txt)
          </h2>
          <span className="font-mono text-[11px] text-slate-500">
            Magic-byte checked · SHA-256 deduplicated · Path-traversal protected
          </span>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <div className="sm:col-span-2">
            <label htmlFor="doc-upload-input" className="sr-only">
              Select PDF, Markdown, or TXT file
            </label>
            <input
              id="doc-upload-input"
              type="file"
              accept=".pdf,.md,.txt"
              onChange={(e) => setUploadFile(e.target.files?.[0] ?? null)}
              className="block w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs text-slate-700 file:mr-3 file:rounded file:border-0 file:bg-slate-900 file:px-3 file:py-1 file:text-xs file:font-semibold file:text-white"
            />
          </div>
          <div>
            <select
              aria-label="Indexing strategy"
              value={uploadStrategy}
              onChange={(e) => setUploadStrategy(e.target.value)}
              className="h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-xs"
            >
              <option value="all">Index All 3 Strategies</option>
              <option value="structural">Structural Only</option>
              <option value="parent_child">Parent-Child Only</option>
              <option value="fixed">Fixed Window Only</option>
            </select>
          </div>
          <div>
            <button
              type="submit"
              disabled={!uploadFile || uploading}
              className="inline-flex h-9 w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {uploading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
              Ingest &amp; Index
            </button>
          </div>
        </div>

        {uploadNotice && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-xs text-emerald-800">
            {uploadNotice}
          </div>
        )}
        {uploadError && <ErrorPanel title="Upload Validation Failed" message={uploadError} />}
      </form>

      {error && <ErrorPanel message={error} onRetry={loadDocuments} />}

      {loading ? (
        <LoadingPanel label="Loading indexed corpus..." />
      ) : docs.length === 0 ? (
        <EmptyPanel
          title="No documents indexed"
          subtitle="Upload a PDF, Markdown, or plain-text file above to index your first document."
        />
      ) : (
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
          {/* Document List */}
          <div className="xl:col-span-5 rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden flex flex-col">
            <div className="border-b border-slate-200 bg-slate-50 p-3.5 flex items-center justify-between gap-2">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                Indexed Documents ({docs.length})
              </span>
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter docs..."
                aria-label="Filter corpus documents"
                className="w-40 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs focus:border-blue-500 focus:outline-none"
              />
            </div>

            <div className="divide-y divide-slate-100 max-h-[680px] overflow-y-auto">
              {docs.map((doc) => {
                const isSelected = selectedDoc?.id === doc.id;
                return (
                  <div
                    key={doc.id}
                    onClick={() => setSelectedDoc(doc)}
                    className={`cursor-pointer p-3.5 transition hover:bg-slate-50 ${
                      isSelected ? "bg-blue-50/70 border-l-2 border-l-blue-600" : ""
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-mono text-xs font-bold text-slate-900">
                            {doc.doc_code}
                          </span>
                          <span className="rounded bg-slate-200/70 px-1.5 py-0.5 font-mono text-[10px] uppercase text-slate-700">
                            {doc.file_format}
                          </span>
                          <DocStatusBadge status={doc.status} />
                          {doc.has_prompt_injection_flag && (
                            <span title="Document contains untrusted prompt-injection pattern">
                              <ShieldAlert className="h-3.5 w-3.5 text-red-600" />
                            </span>
                          )}
                        </div>
                        <div className="mt-1 line-clamp-1 text-xs font-medium text-slate-800">
                          {doc.title}
                        </div>
                        <div className="mt-1 flex flex-wrap gap-2 font-mono text-[10px] text-slate-500 tabular-nums">
                          <span>{doc.page_count}p</span>
                          <span>{(doc.size_bytes / 1024).toFixed(1)} KB</span>
                          <span>sha:{doc.sha256.slice(0, 8)}</span>
                          <span>
                            chunks F:{doc.chunk_counts.fixed ?? 0} / S:{doc.chunk_counts.structural ?? 0} / PC:{doc.chunk_counts.parent_child ?? 0}
                          </span>
                        </div>
                      </div>

                      <button
                        type="button"
                        onClick={(ev) => {
                          ev.stopPropagation();
                          handleDelete(doc);
                        }}
                        aria-label={`Delete ${doc.doc_code}`}
                        className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Chunk Boundary Inspector */}
          <div className="xl:col-span-7 rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden flex flex-col">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-slate-50 px-4 py-3">
              <div className="flex items-center gap-2">
                <Layers className="h-4 w-4 text-teal-600" />
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-700">
                  Chunk Boundary Inspector {selectedDoc ? `— ${selectedDoc.doc_code}` : ""}
                </span>
              </div>

              <div className="flex items-center gap-2">
                <div className="inline-flex rounded-md border border-slate-200 bg-white p-0.5 text-xs">
                  {(["structural", "parent_child", "fixed"] as ChunkingStrategy[]).map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => setStrategy(s)}
                      className={`rounded px-2.5 py-1 font-medium transition ${
                        strategy === s
                          ? "bg-slate-900 text-white"
                          : "text-slate-600 hover:text-slate-900"
                      }`}
                    >
                      {s}
                    </button>
                  ))}
                </div>
                {selectedDoc && (
                  <button
                    type="button"
                    onClick={() => handleReindex(selectedDoc)}
                    title="Re-run chunker for selected strategy"
                    className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                  >
                    <RefreshCw className="h-3 w-3" />
                    Reindex
                  </button>
                )}
              </div>
            </div>

            <div className="flex-1 p-4 space-y-3 max-h-[680px] overflow-y-auto">
              {chunksLoading ? (
                <LoadingPanel label="Loading chunks..." />
              ) : chunks.length === 0 ? (
                <EmptyPanel
                  title="No chunks for this strategy"
                  subtitle="Click Reindex above to generate chunks for this document under the selected strategy."
                />
              ) : (
                chunks.map((chunk) => (
                  <div
                    key={chunk.id}
                    className="rounded-lg border border-slate-200 bg-slate-50/50 p-3.5 space-y-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="inline-flex items-center gap-1 rounded bg-slate-900 px-2 py-0.5 font-mono font-semibold text-white">
                          <FileText className="h-3 w-3" />#{chunk.chunk_index}
                        </span>
                        <span className="font-semibold text-slate-800">{chunk.section_heading}</span>
                        {chunk.has_injection_pattern && (
                          <span className="inline-flex items-center gap-1 rounded bg-red-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-red-700">
                            <ShieldAlert className="h-3 w-3" />
                            INJECTION TEXT
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-2 font-mono text-slate-500 tabular-nums">
                        <span>p.{chunk.page_number}</span>
                        <span>
                          chars {chunk.char_start}–{chunk.char_end}
                        </span>
                        <span>{chunk.token_count} tok</span>
                      </div>
                    </div>

                    <p className="whitespace-pre-wrap rounded border border-slate-200/80 bg-white p-3 text-xs leading-relaxed text-slate-800">
                      {chunk.text}
                    </p>

                    {chunk.parent_chunk_id && chunk.parent_text && (
                      <details className="rounded border border-teal-200 bg-teal-50/40 px-3 py-2 text-xs">
                        <summary className="cursor-pointer font-mono text-[11px] font-semibold text-teal-800">
                          Parent Expansion Link ({chunk.parent_chunk_id}) —{" "}
                          {chunk.parent_text.length} chars expanded at generation time
                        </summary>
                        <p className="mt-2 whitespace-pre-wrap text-slate-700">
                          {chunk.parent_text}
                        </p>
                      </details>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
