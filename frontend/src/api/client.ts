import type {
  ChunkingStrategy,
  CompareResponse,
  DocumentChunkItem,
  DocumentSummary,
  EvaluationFailureItem,
  EvaluationReport,
  HealthResponse,
  HistoryListResponse,
  ProvidersResponse,
  QueryResponse,
  RetrievalDebugResponse,
  RetrievalMode,
  UploadDocumentResponse,
} from "../types/api";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
  });

  if (!response.ok) {
    let detail = `Request failed with HTTP ${response.status}`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload?.detail) detail = payload.detail;
    } catch {
      // keep default error detail
    }
    throw new Error(detail);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  getHealth: () => requestJson<HealthResponse>("/api/health"),

  getProviders: () => requestJson<ProvidersResponse>("/api/providers"),

  listDocuments: (params?: { category?: string; search?: string }) => {
    const q = new URLSearchParams();
    if (params?.category) q.set("category", params.category);
    if (params?.search) q.set("search", params.search);
    const qs = q.toString() ? `?${q.toString()}` : "";
    return requestJson<DocumentSummary[]>(`/api/documents${qs}`);
  },

  uploadDocument: (file: File, strategy: string = "all") => {
    const form = new FormData();
    form.append("file", file);
    form.append("strategy", strategy);
    return requestJson<UploadDocumentResponse>("/api/documents/upload", {
      method: "POST",
      body: form,
    });
  },

  getDocumentChunks: (documentId: string, strategy: ChunkingStrategy) =>
    requestJson<DocumentChunkItem[]>(
      `/api/documents/${encodeURIComponent(documentId)}/chunks?strategy=${encodeURIComponent(strategy)}`
    ),

  reindexDocument: (documentId: string, strategy: ChunkingStrategy) =>
    requestJson<{ document_id: string; strategy: string; chunk_count: number }>(
      `/api/documents/${encodeURIComponent(documentId)}/reindex`,
      {
        method: "POST",
        body: JSON.stringify({ strategy }),
      }
    ),

  deleteDocument: (documentId: string) =>
    requestJson<void>(`/api/documents/${encodeURIComponent(documentId)}`, {
      method: "DELETE",
    }),

  runQuery: (payload: {
    question: string;
    retrieval_mode: RetrievalMode;
    chunking_strategy: ChunkingStrategy;
    provider: string;
    model?: string;
    top_k?: number;
    top_n?: number;
  }) =>
    requestJson<QueryResponse>("/api/query", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  debugRetrieval: (payload: {
    question: string;
    retrieval_mode: RetrievalMode;
    chunking_strategy: ChunkingStrategy;
    top_k?: number;
    top_n?: number;
  }) =>
    requestJson<RetrievalDebugResponse>("/api/query/debug", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  compareConfigs: (payload: {
    question: string;
    left: {
      label: string;
      retrieval_mode: RetrievalMode;
      chunking_strategy: ChunkingStrategy;
      top_n: number;
    };
    right: {
      label: string;
      retrieval_mode: RetrievalMode;
      chunking_strategy: ChunkingStrategy;
      top_n: number;
    };
  }) =>
    requestJson<CompareResponse>("/api/query/compare", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getEvaluationReport: () => requestJson<EvaluationReport>("/api/evaluation/report"),

  getEvaluationFailures: (params?: {
    slice_name?: string;
    failure_type?: string;
    provider?: string;
    search?: string;
  }) => {
    const q = new URLSearchParams();
    if (params?.slice_name) q.set("slice_name", params.slice_name);
    if (params?.failure_type) q.set("failure_type", params.failure_type);
    if (params?.provider) q.set("provider", params.provider);
    if (params?.search) q.set("search", params.search);
    const qs = q.toString() ? `?${q.toString()}` : "";
    return requestJson<{ available: boolean; total: number; failures: EvaluationFailureItem[] }>(
      `/api/evaluation/failures${qs}`
    );
  },

  listHistory: (params?: {
    page?: number;
    page_size?: number;
    search?: string;
    retrieval_mode?: string;
    provider?: string;
    abstained?: string;
    feedback?: string;
  }) => {
    const q = new URLSearchParams();
    if (params?.page) q.set("page", String(params.page));
    if (params?.page_size) q.set("page_size", String(params.page_size));
    if (params?.search) q.set("search", params.search);
    if (params?.retrieval_mode) q.set("retrieval_mode", params.retrieval_mode);
    if (params?.provider) q.set("provider", params.provider);
    if (params?.abstained === "true" || params?.abstained === "false") {
      q.set("abstained", params.abstained);
    }
    if (params?.feedback) q.set("feedback", params.feedback);
    const qs = q.toString() ? `?${q.toString()}` : "";
    return requestJson<HistoryListResponse>(`/api/history${qs}`);
  },

  submitFeedback: (queryId: string, feedback: "up" | "down", comment?: string) =>
    requestJson<{ query_id: string; user_feedback: string; feedback_comment: string | null }>(
      `/api/history/${encodeURIComponent(queryId)}/feedback`,
      {
        method: "POST",
        body: JSON.stringify({ feedback, comment }),
      }
    ),

  exportHistoryUrl: (format: "csv" | "json") =>
    `${API_BASE}/api/history/export?format=${format}`,
};
