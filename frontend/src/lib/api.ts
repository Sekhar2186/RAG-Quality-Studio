import type {
  ExternalRun,
  ExternalRunDetail,
  EvaluationConfiguration,
  ExternalEvaluationResponse,
  ExternalComparisonRequest,
  ExternalComparisonResponse,
} from "@/types/external-rag";

import type {
  ReadinessRequest,
  ReadinessResponse,
} from "@/types/readiness";


import type {
  ExternalConnection,
  ExternalConnectionCreate,
  ExternalConnectionUpdate,
  ConnectionTestRequest,
  ConnectionTestResponse,
} from "@/types/external-connection";

import type {
  ExternalExecution,
  ExternalExecutionCreate,
  ExternalExecutionDetail,
  ExternalExecutionFilters,
} from "@/types/external-execution";

import type {
  ExternalAssessmentCreate,
  ExternalAssessmentOptions,
  ExternalAssessmentResponse,
} from "@/types/external-assessment";



const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ??
  "http://127.0.0.1:8000";

export interface Project {
  id: number;
  name: string;
  description: string | null;
  created_at: string;
}

export interface CreateProjectRequest {
  name: string;
  description?: string;
}

export interface EvaluationExample {
  id: number;
  dataset_id: number;
  question: string;
  reference_answer: string;
  generated_answer: string;
  retrieved_contexts: {
    id: string;
    text: string;
  }[];
  relevant_context_ids: string[];
  citation_ids: string[];
}

export interface Dataset {
  id: number;
  project_id: number;
  name: string;
  description: string | null;
  example_count: number;
  created_at: string;
}

export interface DatasetDetail extends Dataset {
  examples: EvaluationExample[];
}

export interface DatasetImportResponse {
  dataset_id: number;
  imported_count: number;
  message: string;
}

export interface CreateDatasetRequest {
  project_id: number;
  name: string;
  description?: string;
}

export interface MetricSummary {
  precision_at_k: number | null;
  recall_at_k: number | null;
  reciprocal_rank: number | null;
  exact_match: number | null;
  citation_validity: number | null;
}

export interface EvaluationResult {
  id: number;
  run_id: number;
  example_id: number;
  question: string;
  reference_answer: string;
  generated_answer: string;
  retrieved_contexts: {
    id: string;
    text: string;
  }[];
  relevant_context_ids: string[];
  citation_ids: string[];
  precision_at_k: number | null;
  recall_at_k: number | null;
  reciprocal_rank: number | null;
  exact_match: number | null;
  citation_validity: number | null;
}

export interface EvaluationRun {
  id: number;
  dataset_id: number;
  k: number;
  example_count: number;
  summary: MetricSummary;
  created_at: string;
}

export interface EvaluationRunDetail extends EvaluationRun {
  results: EvaluationResult[];
}

export interface RunEvaluationRequest {
  dataset_id: number;
  k: number;
}

export interface DocumentRecord {
  id: number;
  project_id: number;
  filename: string;
  content_hash: string;
  text_length: number;
  chunk_count: number;
  created_at: string;
}

export interface DocumentChunk {
  id: number;
  document_id: number;
  chunk_index: number;
  text: string;
  start_char: number;
  end_char: number;
}

export interface DocumentDetail extends DocumentRecord {
  chunks: DocumentChunk[];
}

export interface SemanticSearchRequest {
  project_id: number;
  question: string;
  top_k: number;
}

export interface SemanticSearchResult {
  vector_id: string;
  chunk_id: number;
  document_id: number;
  chunk_index: number;
  text: string;
  similarity: number;
}

export interface SemanticSearchResponse {
  project_id: number;
  question: string;
  results: SemanticSearchResult[];
}

export interface IndexResponse {
  project_id: number;
  indexed_chunks: number;
}

export interface RAGQuestionRequest {
  project_id: number;
  question: string;
  top_k: number;
}

export interface RAGAnswerResponse {
  project_id: number;
  question: string;
  answer: string;
  model: string;
  retrieved_count: number;
  retrieved_chunks: SemanticSearchResult[];
  citation_ids: string[];
  generation_time_seconds: number;
}

export interface FaithfulnessClaim {
  claim: string;
  verdict:
  | "supported"
  | "contradicted"
  | "not_enough_information";
  reason: string;
}

export interface RAGDiagnosis {
  failure_type: string;
  retrieval_status: string;
  answer_status: string;
  explanation: string;
  signals: string[];
  recommendations: string[];
  thresholds: {
    recall_at_k: number;
    semantic_similarity: number;
    faithfulness: number;
  };
}

export interface AdvancedMetricSummary extends MetricSummary {
  semantic_similarity?: number | null;
  faithfulness_score?: number | null;
  diagnosis_counts?: Record<string, number>;
}

export interface LiveEvaluationRequest {
  dataset_id: number;
  k: number;
  relevant_chunk_ids?: Record<string, string[]>;
}

export interface LiveRetrievedContext {
  id?: string;
  vector_id?: string;
  chunk_id?: number;
  document_id?: number;
  chunk_index?: number;
  text: string;
  similarity?: number;
}

export interface LiveEvaluationResult {
  id: number;
  run_id: number;
  example_id: number;
  question: string;
  reference_answer: string;
  generated_answer: string;
  retrieved_contexts: LiveRetrievedContext[];
  relevant_context_ids: string[];
  citation_ids: string[];
  precision_at_k: number | null;
  recall_at_k: number | null;
  reciprocal_rank: number | null;
  exact_match: number | null;
  citation_validity: number | null;
  generation_time_seconds: number;
  semantic_similarity?: number | null;
  faithfulness_score?: number | null;
  supported_claims?: number | null;
  contradicted_claims?: number | null;
  unverifiable_claims?: number | null;
  faithfulness_claims?: FaithfulnessClaim[];
  diagnosis?: RAGDiagnosis | null;
}

export interface LiveEvaluationRun {
  id: number;
  dataset_id: number;
  project_id: number;
  k: number;
  model: string;
  example_count: number;
  summary: AdvancedMetricSummary;
  created_at: string;
}

export interface LiveEvaluationRunDetail extends LiveEvaluationRun {
  results: LiveEvaluationResult[];
}

export interface RelevanceChunk {
  vector_id: string;
  chunk_id: number;
  document_id: number;
  chunk_index: number;
  text: string;
}

export interface RelevanceLabelingExample {
  example_id: number;
  question: string;
  reference_answer: string;
  chunks: RelevanceChunk[];
  relevant_chunk_ids: string[];
  labels_current: boolean;
  labels_saved: boolean;
}

export interface RelevanceLabelingDataset {
  dataset_id: number;
  project_id: number;
  examples: RelevanceLabelingExample[];
}

export interface SaveRelevanceLabelsRequest {
  relevant_chunk_ids: string[];
  reviewed_chunk_ids: string[];
}

export interface RelevanceLabelResponse {
  id: number;
  example_id: number;
  project_id: number;
  relevant_chunk_ids: string[];
  reviewed_chunk_ids: string[];
  updated_at: string;
}

export interface FaithfulnessRequest {
  generated_answer: string;
  retrieved_contexts: {
    id?: string;
    vector_id?: string;
    text: string;
  }[];
}

export interface FaithfulnessResponse {
  faithfulness_score: number | null;
  supported_claims: number;
  contradicted_claims: number;
  unverifiable_claims: number;
  total_claims: number;
  claims: FaithfulnessClaim[];
}

export interface OptimizationMetrics {
  precision_at_k: number | null;
  recall_at_k: number | null;
  reciprocal_rank: number | null;
  exact_match: number | null;
  citation_validity: number | null;
  semantic_similarity: number | null;
  faithfulness_score: number | null;
}

export interface OptimizationRun {
  run_id: number;
  dataset_id: number;
  project_id: number;
  model: string;
  k: number;
  example_count: number;
  metrics: OptimizationMetrics;
  quality_score: number | null;
  metric_coverage: number;
  available_metrics: string[];
  missing_metrics: string[];
}

export interface OptimizationRecommendation {
  run_id: number;
  k: number;
  quality_score: number;
  status: string;
  reason: string;
}

export interface OptimizationComparison {
  dataset_id: number;
  run_count: number;
  comparable: boolean;
  weights: Record<string, number>;
  runs: OptimizationRun[];
  recommendation: OptimizationRecommendation | null;
  warnings: string[];
}

export interface TopKConfiguration {
  k: number;
  run_count: number;
  run_ids: number[];
}

export interface TopKSummary {
  dataset_id: number;
  total_runs: number;
  configurations: TopKConfiguration[];
}

async function request<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await fetch(
    `${API_BASE_URL}${endpoint}`,
    {
      ...options,
      cache: "no-store",
    }
  );

  if (!response.ok) {
    let errorMessage = `API request failed: ${response.status}`;

    try {
      const errorData = await response.json();

      if (typeof errorData.detail === "string") {
        errorMessage = errorData.detail;
      } else if (Array.isArray(errorData.detail)) {
        errorMessage = errorData.detail
          .map(
            (item: { msg?: string }) =>
              item.msg ?? "Validation error"
          )
          .join(", ");
      } else if (
        typeof errorData.message === "string"
      ) {
        errorMessage = errorData.message;
      }
    } catch {
      // Non-JSON API response
    }

    throw new Error(errorMessage);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const api = {
  getProjects: () =>
    request<Project[]>("/api/projects/"),

  getProject: (projectId: number) =>
    request<Project>(`/api/projects/${projectId}`),

  createProject: (data: CreateProjectRequest) =>
    request<Project>("/api/projects/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    }),

  deleteProject: (projectId: number) =>
    request<void>(`/api/projects/${projectId}`, {
      method: "DELETE",
    }),

  getDatasets: () =>
    request<Dataset[]>("/api/datasets/"),

  getDataset: (datasetId: number) =>
    request<DatasetDetail>(
      `/api/datasets/${datasetId}`
    ),

  createDataset: (data: CreateDatasetRequest) =>
    request<Dataset>("/api/datasets/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    }),

  importDataset: (datasetId: number, file: File) => {
    const formData = new FormData();
    formData.append("file", file);

    return request<DatasetImportResponse>(
      `/api/datasets/${datasetId}/import`,
      {
        method: "POST",
        body: formData,
      }
    );
  },

  deleteDataset: (datasetId: number) =>
    request<void>(`/api/datasets/${datasetId}`, {
      method: "DELETE",
    }),

  getEvaluations: () =>
    request<EvaluationRun[]>("/api/evaluations/"),

  getEvaluation: (runId: number) =>
    request<EvaluationRunDetail>(
      `/api/evaluations/${runId}`
    ),

  runEvaluation: (
    dataOrDatasetId: RunEvaluationRequest | number,
    k?: number
  ) => {
    const data =
      typeof dataOrDatasetId === "number"
        ? {
          dataset_id: dataOrDatasetId,
          k: k ?? 3,
        }
        : dataOrDatasetId;

    return request<EvaluationRun>(
      "/api/evaluations/run",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
      }
    );
  },

  deleteEvaluation: (runId: number) =>
    request<void>(
      `/api/evaluations/${runId}`,
      { method: "DELETE" }
    ),

  getDocuments: (projectId?: number) =>
    request<DocumentRecord[]>(
      `/api/documents/${projectId !== undefined
        ? `?project_id=${projectId}`
        : ""
      }`
    ),

  getDocument: (documentId: number) =>
    request<DocumentDetail>(
      `/api/documents/${documentId}`
    ),

  uploadDocument: (projectId: number, file: File) => {
    const formData = new FormData();
    formData.append("file", file);

    return request<DocumentRecord>(
      `/api/documents/upload?project_id=${projectId}`,
      {
        method: "POST",
        body: formData,
      }
    );
  },

  deleteDocument: (documentId: number) =>
    request<void>(
      `/api/documents/${documentId}`,
      { method: "DELETE" }
    ),

  indexProject: (projectId: number) =>
    request<IndexResponse>(
      `/api/retrieval/index/${projectId}`,
      { method: "POST" }
    ),

  semanticSearch: (data: SemanticSearchRequest) =>
    request<SemanticSearchResponse>(
      "/api/retrieval/search",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
      }
    ),

  askRAG: (data: RAGQuestionRequest) =>
    request<RAGAnswerResponse>("/api/rag/ask", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data),
    }),

  getLiveEvaluations: () =>
    request<LiveEvaluationRun[]>(
      "/api/live-evaluations/"
    ),

  getLiveEvaluation: (runId: number) =>
    request<LiveEvaluationRunDetail>(
      `/api/live-evaluations/${runId}`
    ),

  runLiveEvaluation: (data: LiveEvaluationRequest) =>
    request<LiveEvaluationRun>(
      "/api/live-evaluations/run",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          ...data,
          relevant_chunk_ids:
            data.relevant_chunk_ids ?? {},
        }),
      }
    ),

  deleteLiveEvaluation: (runId: number) =>
    request<void>(
      `/api/live-evaluations/${runId}`,
      { method: "DELETE" }
    ),

  getRelevanceDataset: (datasetId: number) =>
    request<RelevanceLabelingDataset>(
      `/api/relevance/datasets/${datasetId}`
    ),

  saveRelevanceLabels: (
    exampleId: number,
    data: SaveRelevanceLabelsRequest
  ) =>
    request<RelevanceLabelResponse>(
      `/api/relevance/examples/${exampleId}`,
      {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
      }
    ),

  evaluateFaithfulness: (data: FaithfulnessRequest) =>
    request<FaithfulnessResponse>(
      "/api/faithfulness/evaluate",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
      }
    ),

  compareOptimizationRuns: (
    datasetId: number,
    runIds?: number[]
  ) => {
    const params = new URLSearchParams({
      dataset_id: String(datasetId),
    });

    runIds?.forEach((id) => {
      params.append("run_ids", String(id));
    });

    return request<OptimizationComparison>(
      `/api/optimization/compare?${params.toString()}`
    );
  },

  getTopKSummary: (datasetId: number) =>
    request<TopKSummary>(
      `/api/optimization/top-k-summary?dataset_id=${datasetId}`
    ),
};

export const externalApi = {
  getRuns: (projectId?: number) => {
    const query =
      projectId === undefined
        ? ""
        : `?project_id=${projectId}`;

    return request<ExternalRun[]>(
      `/api/external-rag/runs${query}`
    );
  },

  getRun: (runId: number) =>
    request<ExternalRunDetail>(
      `/api/external-rag/runs/${runId}`
    ),

  importRun: (
    projectId: number,
    file: File
  ) => {
    const formData = new FormData();

    formData.append("file", file);

    return request<ExternalRun>(
      `/api/external-rag/runs/import?project_id=${projectId}`,
      {
        method: "POST",
        body: formData,
      }
    );
  },

  evaluateRun: (
    runId: number,
    config: EvaluationConfiguration
  ) => {
    const params = new URLSearchParams({
      k: String(config.k),
      include_semantic: String(
        config.include_semantic
      ),
      include_faithfulness: String(
        config.include_faithfulness
      ),
      include_diagnosis: String(
        config.include_diagnosis
      ),
      include_advice: String(
        config.include_advice
      ),
    });

    return request<ExternalEvaluationResponse>(
      `/api/external-rag/runs/${runId}/evaluate?${params.toString()}`,
      {
        method: "POST",
      }
    );
  },

  compareRuns: (
    config: ExternalComparisonRequest
  ) =>
    request<ExternalComparisonResponse>(
      "/api/external-rag/compare",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(config),
      }
    ),

  assessReadiness: (
    runId: number,
    config: ReadinessRequest
  ) =>
    request<ReadinessResponse>(
      `/api/external-rag/runs/${runId}/readiness`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(config),
      }
    ),

  checkHealth: () =>
    request<Record<string, unknown>>(
      "/health"
    ),
};
export const reportsApi = {
  list: (
    projectId?: number,
    reportType?: import("@/types/reports").ReportType,
    offset = 0,
  ) => {
    const params = new URLSearchParams({
      limit: "50",
      offset: String(offset),
    });

    if (projectId !== undefined) {
      params.set("project_id", String(projectId));
    }

    if (reportType) {
      params.set("report_type", reportType);
    }

    return request<
      import("@/types/reports").AssessmentReportSummary[]
    >(`/api/reports/?${params.toString()}`);
  },

  get: (reportId: number) =>
    request<
      import("@/types/reports").AssessmentReportDetail
    >(`/api/reports/${reportId}`),

  verify: (reportId: number) =>
    request<
      import("@/types/reports").ReportIntegrity
    >(`/api/reports/${reportId}/verify`),

  remove: async (reportId: number) => {
    const base =
      process.env.NEXT_PUBLIC_API_URL ||
      "http://127.0.0.1:8000";

    const response = await fetch(
      `${base}/api/reports/${reportId}`,
      { method: "DELETE" },
    );

    if (!response.ok) {
      throw new Error("Failed to delete report.");
    }
  },

  download: async (
    reportId: number,
    reportType: import("@/types/reports").ReportType,
    format: import("@/types/reports").ExportFormat,
  ) => {
    const base =
      process.env.NEXT_PUBLIC_API_URL ||
      "http://127.0.0.1:8000";

    const response = await fetch(
      `${base}/api/reports/${reportId}/download?format=${format}`,
      { cache: "no-store" },
    );

    if (!response.ok) {
      const error = await response
        .json()
        .catch(() => null);

      throw new Error(
        typeof error?.detail === "string"
          ? error.detail
          : "Report download failed.",
      );
    }

    const blob = await response.blob();
    const url = URL.createObjectURL(blob);

    const anchor = document.createElement("a");

    anchor.href = url;
    anchor.download =
      `rag-quality-${reportType}-${reportId}.${format}`;

    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();

    window.setTimeout(
      () => URL.revokeObjectURL(url),
      1000,
    );
  },
};


export const externalConnectionsApi = {
  list: (projectId?: number) => {
    const params = new URLSearchParams();

    if (projectId !== undefined) {
      params.set("project_id", String(projectId));
    }

    const query = params.toString();

    return request<ExternalConnection[]>(
      `/api/external-connections/${query ? `?${query}` : ""}`
    );
  },

  get: (connectionId: number) =>
    request<ExternalConnection>(
      `/api/external-connections/${connectionId}`
    ),

  create: (data: ExternalConnectionCreate) =>
    request<ExternalConnection>(
      "/api/external-connections/",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
      }
    ),

  update: (
    connectionId: number,
    data: ExternalConnectionUpdate
  ) =>
    request<ExternalConnection>(
      `/api/external-connections/${connectionId}`,
      {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
      }
    ),

  remove: (connectionId: number) =>
    request<void>(
      `/api/external-connections/${connectionId}`,
      {
        method: "DELETE",
      }
    ),

  test: (
    connectionId: number,
    data: ConnectionTestRequest
  ) =>
    request<ConnectionTestResponse>(
      `/api/external-connections/${connectionId}/test`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
      }
    ),
};


export const externalExecutionsApi = {
  list: (filters: ExternalExecutionFilters = {}) => {
    const params = new URLSearchParams();

    if (filters.project_id !== undefined) {
      params.set(
        "project_id",
        String(filters.project_id)
      );
    }

    if (filters.connection_id !== undefined) {
      params.set(
        "connection_id",
        String(filters.connection_id)
      );
    }

    if (filters.dataset_id !== undefined) {
      params.set(
        "dataset_id",
        String(filters.dataset_id)
      );
    }

    if (filters.status !== undefined) {
      params.set("status", filters.status);
    }

    params.set(
      "limit",
      String(filters.limit ?? 50)
    );

    params.set(
      "offset",
      String(filters.offset ?? 0)
    );

    return request<ExternalExecution[]>(
      `/api/external-executions/?${params.toString()}`
    );
  },

  get: (executionId: number) =>
    request<ExternalExecutionDetail>(
      `/api/external-executions/${executionId}`
    ),

  create: (data: ExternalExecutionCreate) =>
    request<ExternalExecutionDetail>(
      "/api/external-executions/",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
      }
    ),

  persist: (executionId: number) =>
    request<ExternalExecutionDetail>(
      `/api/external-executions/${executionId}/persist`,
      {
        method: "POST",
      }
    ),
};


export const externalAssessmentsApi = {
  create: (data: ExternalAssessmentCreate) =>
    request<ExternalAssessmentResponse>(
      "/api/external-assessments/",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
      }
    ),

  evaluate: (
    executionId: number,
    options: ExternalAssessmentOptions
  ) =>
    request<ExternalAssessmentResponse>(
      `/api/external-assessments/${executionId}/evaluate`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(options),
      }
    ),
};
