export type MetricName =
  | "precision_at_k"
  | "recall_at_k"
  | "reciprocal_rank"
  | "exact_match"
  | "citation_validity"
  | "semantic_similarity"
  | "faithfulness_score"
  | "generation_time_seconds";

export type MetricValues = Record<
  MetricName,
  number | null
>;

export interface ExternalContext {
  id: string;
  text: string;
  score: number | null;
  metadata: Record<string, unknown>;
}

export interface ExternalTrace {
  id: number;
  run_id: number;
  question: string;
  generated_answer: string;
  reference_answer: string | null;
  retrieved_contexts: ExternalContext[] | null;
  citation_ids: string[] | null;
  relevant_context_ids: string[] | null;
  generation_time_seconds: number | null;
  metadata: Record<string, unknown>;
}

export interface ExternalRun {
  id: number;
  project_id: number;
  source_name: string;
  source_type: string;
  trace_count: number;
  source_metadata: Record<string, unknown>;
  created_at: string;
}

export interface ExternalRunDetail extends ExternalRun {
  traces: ExternalTrace[];
}

export interface EvaluationConfiguration {
  k: number;
  include_semantic: boolean;
  include_faithfulness: boolean;
  include_diagnosis: boolean;
  include_advice: boolean;
}

export interface MetricAggregate {
  mean: number | null;
  evaluated_count: number;
  total_count: number;
}

export interface EvaluationError {
  metric: string;
  reason: string;
}

export interface FaithfulnessClaim {
  claim: string;
  verdict:
    | "supported"
    | "contradicted"
    | "not_enough_information";
  reason?: string;
}

export interface FaithfulnessDetails {
  method: string;
  faithfulness_score: number | null;
  total_claims: number;
  supported_claims: number;
  contradicted_claims: number;
  unverifiable_claims: number;
  claims: FaithfulnessClaim[];
  question_aware?: boolean;
  requires_review?: boolean;
  numerical_audit?: Record<string, unknown>;
  extraction_integrity?: Record<string, unknown>;
}

export interface FaithfulnessReliability {
  status: string;
  raw_score: number | null;
  diagnostic_score: number | null;
  usable_for_diagnosis: boolean;
  requires_review: boolean;
  reason?: string;
}

export interface DiagnosisFinding {
  code: string;
  severity?: string;
  category?: string;
  message?: string;
  evidence?: unknown;
  [key: string]: unknown;
}

export interface ExternalDiagnosis {
  failure_type: string;
  retrieval_status: string;
  answer_status: string;
  explanation: string;
  findings: DiagnosisFinding[];
  faithfulness_used_for_diagnosis: boolean;
  requires_evaluator_review: boolean;
  signals?: string[];
  recommendations?: string[];
}

export interface ImprovementPlan {
  method: string;
  failure_type: string;
  recommendation_count: number;
  recommendations: Record<string, unknown>[];
  unavailable_metrics: string[];
  unhandled_findings: string[];
  requires_evaluator_review: boolean;
  missing_input_count: number;
  execution_error_count: number;
  limitations: string[];
}

export interface ExternalEvaluationResult {
  trace_id: number;
  question: string;
  metrics: MetricValues;
  faithfulness_details: FaithfulnessDetails | null;
  faithfulness_reliability:
    | FaithfulnessReliability
    | null;
  evaluation_errors: EvaluationError[];
  diagnosis?: ExternalDiagnosis;
  improvement_plan?: ImprovementPlan;
}

export interface FaithfulnessSummary {
  raw_mean: number | null;
  diagnostic_mean: number | null;
  total_count: number;
  raw_evaluated_count: number;
  diagnostic_evaluated_count: number;
  excluded_score_count: number;
  requires_review_count: number;
  raw_coverage: number;
  diagnostic_coverage: number;
  review_rate: number;
  status_counts: Record<string, number>;
  limitations: string[];
}

export interface ExternalEvaluationResponse {
  report_id?: number;
  run_id: number;
  project_id: number;
  source_name: string;
  k: number;
  trace_count: number;
  include_semantic: boolean;
  include_faithfulness: boolean;
  include_diagnosis: boolean;
  include_advice: boolean;
  summary: Record<MetricName, MetricAggregate>;
  faithfulness_summary: FaithfulnessSummary;
  results: ExternalEvaluationResult[];
  diagnosis_summary?: Record<string, unknown>;
  run_improvement_plan?: Record<string, unknown>;
}

export interface ExternalComparisonRequest {
  baseline_run_id: number;
  optimized_run_id: number;
  k: number;
  include_semantic: boolean;
  include_faithfulness: boolean;
}

export interface OptimizationVerdict {
  method: string;
  verdict: string;
  explanation: string;
  evidence_sufficient: boolean;
  blocking_reasons: string[];
  warnings: string[];
  next_actions: unknown[];
  limitations: string[];
  statistical_significance_established: boolean;
  optimization_causation_established: boolean;
  deployment_readiness_assessed: boolean;
}

export interface ExternalComparisonResponse {
  method: string;
  project_id: number;
  baseline_run_id: number;
  optimized_run_id: number;
  configuration: Record<string, unknown>;
  configuration_compatibility: Record<string, unknown>;
  matching: Record<string, unknown>;
  eligibility: {
    summary: Record<string, unknown>;
    assessments: Record<string, unknown>[];
  };
  baseline_evaluation: Record<string, unknown>;
  optimized_evaluation: Record<string, unknown>;
  metric_comparison: {
    summary: Record<string, unknown>;
    pairs: Record<string, unknown>[];
  };
  failure_resolution: {
    summary: Record<string, unknown>;
    pairs: Record<string, unknown>[];
  };
  recommendation_validation: Record<string, unknown>;
  optimization_verdict: OptimizationVerdict;
  comparison_execution_seconds: number;
  deployment_readiness_assessed: boolean;
  limitations: string[];
}