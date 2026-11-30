
import type { ExternalContext } from "@/types/external-rag";

export interface RequestMapping {
  question_field: string;
}

export interface ResponseMapping {
  answer_path: string;
  contexts_path: string | null;
  citations_path: string | null;
  generation_time_path: string | null;
  context_id_field: string;
  context_text_field: string;
  context_score_field: string | null;
}

export interface ExternalConnectionCreate {
  project_id: number;
  name: string;
  description: string | null;
  endpoint_url: string;
  http_method: "POST";
  timeout_seconds: number;
  request_mapping: RequestMapping;
  response_mapping: ResponseMapping;
}

export interface ExternalConnection
  extends ExternalConnectionCreate {
  id: number;
  created_at: string;
  updated_at: string;
}

export interface ExternalConnectionUpdate {
  name?: string;
  description?: string | null;
  endpoint_url?: string;
  timeout_seconds?: number;
  request_mapping?: RequestMapping;
  response_mapping?: ResponseMapping;
}

export interface NormalizedExternalTrace {
  question: string;
  generated_answer: string;
  reference_answer: string | null;
  retrieved_contexts: ExternalContext[] | null;
  citation_ids: string[] | null;
  relevant_context_ids: string[] | null;
  generation_time_seconds: number | null;
  metadata: Record<string, unknown>;
}

export interface ConnectionTestRequest {
  question: string;
}

export interface ConnectionTestResponse {
  success: boolean;
  connection_id: number;
  http_status_code: number | null;
  request_duration_seconds: number | null;
  trace: NormalizedExternalTrace | null;
  error_code: string | null;
  error_message: string | null;
}

export function createDefaultConnection(
  projectId: number
): ExternalConnectionCreate {
  return {
    project_id: projectId,
    name: "",
    description: null,
    endpoint_url: "http://127.0.0.1:9000/ask",
    http_method: "POST",
    timeout_seconds: 30,
    request_mapping: {
      question_field: "question",
    },
    response_mapping: {
      answer_path: "answer",
      contexts_path: "retrieved_contexts",
      citations_path: "citation_ids",
      generation_time_path: null,
      context_id_field: "id",
      context_text_field: "text",
      context_score_field: "score",
    },
  };
}
