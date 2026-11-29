import type { MetricName } from "./external-rag";

export type RiskProfile =
  | "general"
  | "elevated"
  | "high_stakes";

export type ReadinessStatus =
  | "not_ready"
  | "insufficient_evidence"
  | "conditionally_ready"
  | "ready_under_assessed_policy";

export interface MetricRequirement {
  metric: MetricName;
  threshold: number;
  minimum_coverage: number;
  mandatory: boolean;
}

export interface ReadinessPolicy {
  policy_name: string;
  risk_profile: RiskProfile;
  minimum_trace_count: number;
  minimum_unique_questions: number;
  minimum_diagnosis_coverage: number;
  minimum_critical_failure_coverage: number;
  maximum_critical_failure_rate: number;
  maximum_evaluator_review_rate: number;
  maximum_execution_error_rate: number;
  require_human_review: boolean;
  metric_requirements: MetricRequirement[];
}

export interface ReadinessRequest {
  k: number;
  include_semantic: boolean;
  include_faithfulness: boolean;
  policy: ReadinessPolicy;
}

export interface QualityGate {
  metric: MetricName;
  status:
    | "passed"
    | "failed"
    | "insufficient_evidence";
  mandatory: boolean;
  threshold: number;
  direction: string;
  actual_mean: number | null;
  minimum_coverage: number;
  coverage: number;
  coverage_sufficient: boolean;
  threshold_satisfied: boolean | null;
  evaluated_count: number;
  total_count: number;
  unavailable_count: number;
  unavailable_trace_ids: number[];
  below_threshold_trace_count: number;
  below_threshold_trace_ids: number[];
  limitations: string[];
}

export interface QualityGateSummary {
  gate_count: number;
  mandatory_gate_count: number;
  passed_gate_count: number;
  failed_gate_count: number;
  insufficient_gate_count: number;
  all_mandatory_gates_passed: boolean;
  failed_mandatory_metrics: MetricName[];
  insufficient_mandatory_metrics: MetricName[];
  optional_metric_warnings: unknown[];
  gates: QualityGate[];
}

export interface EvidenceSufficiency {
  evidence_sufficient: boolean;
  trace_count: number;
  minimum_trace_count: number;
  additional_traces_required: number;
  unique_question_count: number;
  minimum_unique_questions: number;
  additional_unique_questions_required: number;
  diagnosed_trace_count: number;
  diagnosis_coverage: number;
  minimum_diagnosis_coverage: number;
  blocking_reasons: string[];
  benchmark_representativeness_verified: boolean;
  benchmark_independence_verified: boolean;
  statistical_confidence_established: boolean;
  limitations: string[];
}

export interface TraceRisk {
  trace_id: number;
  question: string;
  severity: string;
  critical_failures: string[];
  risks: string[];
  citation_assessed: boolean;
  claim_verification_assessed: boolean;
  critical_failure_assessment_complete: boolean;
  requires_evaluator_review: boolean;
  execution_error_count: number;
}

export interface RiskAssessment {
  risk_profile: RiskProfile;
  trace_count: number;
  critical_failure_trace_count: number;
  critical_failure_trace_ids: number[];
  critical_failure_counts: Record<string, number>;
  critical_failure_rate: number | null;
  critical_failure_coverage: number;
  fully_assessed_trace_count: number;
  unassessed_trace_count: number;
  evaluator_review_trace_count: number;
  evaluator_review_trace_ids: number[];
  evaluator_review_rate: number | null;
  execution_error_trace_count: number;
  execution_error_rate: number | null;
  unresolved_risk_trace_count: number;
  blocking_reasons: string[];
  evidence_gaps: string[];
  trace_assessments: TraceRisk[];
  limitations: string[];
}

export interface ReadinessVerdict {
  method: string;
  readiness_verdict: ReadinessStatus;
  explanation: string;
  quality_gates_passed: boolean;
  evidence_sufficient: boolean;
  blocking_reasons: string[];
  evidence_blocking_reasons: string[];
  remaining_conditions: string[];
  recommended_actions: unknown[];
  human_review_verified: boolean;
  deployment_authorized: boolean;
  production_safety_certified: boolean;
  limitations: string[];
}

export interface ReadinessResponse {
  method: string;
  run_id: number;
  project_id: number;
  source_name: string;
  trace_count: number;
  configuration: {
    k: number;
    include_semantic: boolean;
    include_faithfulness: boolean;
  };
  policy: ReadinessPolicy;
  quality_gates: QualityGateSummary;
  evidence_sufficiency: EvidenceSufficiency;
  risk_assessment: RiskAssessment;
  verdict: ReadinessVerdict;
  evaluation: Record<string, unknown>;
  assessment_execution_seconds: number;
}