
import type {
  EvaluationConfiguration,
  ExternalEvaluationResponse,
} from "@/types/external-rag";

import type {
  ExecutionStatus,
  ExternalExecutionCreate,
} from "@/types/external-execution";

export type AssessmentStatus =
  | "completed"
  | "blocked"
  | "failed";

export type PersistenceStatus =
  | "completed"
  | "blocked"
  | "failed"
  | "skipped";

export type EvaluationStatus =
  | "completed"
  | "failed"
  | "skipped";

export type ExternalAssessmentOptions =
  EvaluationConfiguration;

export interface ExternalAssessmentCreate
  extends ExternalExecutionCreate {
  evaluation: ExternalAssessmentOptions;
}

export interface ExternalAssessmentEvaluation
  extends ExternalEvaluationResponse {
  assessment_metadata?: Record<string, unknown>;
}

export interface ExternalAssessmentResponse {
  assessment_status: AssessmentStatus;

  execution_id: number;
  project_id: number;
  connection_id: number;
  dataset_id: number;

  external_run_id: number | null;
  report_id: number | null;

  execution_status: ExecutionStatus;
  persistence_status: PersistenceStatus;
  evaluation_status: EvaluationStatus;

  total_count: number;
  completed_count: number;
  successful_count: number;
  failed_count: number;

  execution_coverage: number;

  evaluation_options: ExternalAssessmentOptions;

  evaluation: ExternalAssessmentEvaluation | null;

  warnings: string[];

  error_code: string | null;
  error_message: string | null;
}

export const DEFAULT_ASSESSMENT_OPTIONS:
  ExternalAssessmentOptions = {
    k: 3,
    include_semantic: false,
    include_faithfulness: false,
    include_diagnosis: true,
    include_advice: true,
  };
