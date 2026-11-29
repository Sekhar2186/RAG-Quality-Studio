import type {
  MetricName,
  EvaluationConfiguration,
} from "@/types/external-rag";

import type {
  ReadinessPolicy,
} from "@/types/readiness";

export const METRIC_NAMES: MetricName[] = [
  "precision_at_k",
  "recall_at_k",
  "reciprocal_rank",
  "exact_match",
  "citation_validity",
  "semantic_similarity",
  "faithfulness_score",
  "generation_time_seconds",
];

export const METRIC_LABELS: Record<
  MetricName,
  string
> = {
  precision_at_k: "Precision@K",
  recall_at_k: "Recall@K",
  reciprocal_rank: "Reciprocal Rank",
  exact_match: "Exact Match",
  citation_validity: "Citation Validity",
  semantic_similarity: "Semantic Similarity",
  faithfulness_score: "Faithfulness",
  generation_time_seconds: "Generation Latency",
};

export const METRIC_DESCRIPTIONS: Record<
  MetricName,
  string
> = {
  precision_at_k:
    "Proportion of the top K retrieval positions containing relevant evidence.",

  recall_at_k:
    "Proportion of known relevant contexts retrieved within the top K results.",

  reciprocal_rank:
    "Inverse rank of the first relevant retrieved context.",

  exact_match:
    "Whether the normalized generated answer matches the reference answer.",

  citation_validity:
    "Proportion of cited context identifiers present in the retrieved evidence.",

  semantic_similarity:
    "Embedding-based similarity to the reference answer. This does not establish factual correctness.",

  faithfulness_score:
    "Proportion of extracted claims supported by retrieved evidence. AI-assisted judgments are provisional.",

  generation_time_seconds:
    "Reported time taken by the external application to generate its answer.",
};

export const DEFAULT_EVALUATION_CONFIG:
  EvaluationConfiguration = {
    k: 3,
    include_semantic: true,
    include_faithfulness: true,
    include_diagnosis: true,
    include_advice: true,
  };

export function createDefaultReadinessPolicy():
  ReadinessPolicy {
  return {
    policy_name: "Standard RAG Quality Policy",
    risk_profile: "general",
    minimum_trace_count: 50,
    minimum_unique_questions: 50,
    minimum_diagnosis_coverage: 0.9,
    minimum_critical_failure_coverage: 0.9,
    maximum_critical_failure_rate: 0,
    maximum_evaluator_review_rate: 0,
    maximum_execution_error_rate: 0,
    require_human_review: true,

    metric_requirements: [
      {
        metric: "recall_at_k",
        threshold: 0.9,
        minimum_coverage: 0.9,
        mandatory: true,
      },
      {
        metric: "citation_validity",
        threshold: 1,
        minimum_coverage: 0.9,
        mandatory: true,
      },
      {
        metric: "semantic_similarity",
        threshold: 0.8,
        minimum_coverage: 0.9,
        mandatory: true,
      },
      {
        metric: "faithfulness_score",
        threshold: 0.9,
        minimum_coverage: 0.9,
        mandatory: true,
      },
    ],
  };
}