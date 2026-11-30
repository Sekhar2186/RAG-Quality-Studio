
import type {
  NormalizedExternalTrace,
} from "@/types/external-connection";

export type ExecutionStatus =
  | "pending"
  | "running"
  | "completed"
  | "partially_completed"
  | "failed";

export type ExecutionResultStatus =
  | "success"
  | "failed";

export interface ExternalExecutionCreate {
  connection_id: number;
  dataset_id: number;
  source_name: string;
  max_questions: number;
}

export interface ExternalExecution {
  id: number;
  project_id: number;
  connection_id: number;
  dataset_id: number;
  external_run_id: number | null;
  status: ExecutionStatus;
  total_count: number;
  completed_count: number;
  successful_count: number;
  failed_count: number;
  configuration_snapshot: Record<string, unknown>;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface ExternalExecutionResult {
  id: number;
  execution_id: number;
  example_id: number;
  question: string;
  status: ExecutionResultStatus;
  http_status_code: number | null;
  request_duration_seconds: number | null;
  normalized_trace: NormalizedExternalTrace | null;
  error_code: string | null;
  error_message: string | null;
  created_at: string;
}

export interface ExternalExecutionDetail
  extends ExternalExecution {
  results: ExternalExecutionResult[];
}

export interface ExternalExecutionFilters {
  project_id?: number;
  connection_id?: number;
  dataset_id?: number;
  status?: ExecutionStatus;
  limit?: number;
  offset?: number;
}
