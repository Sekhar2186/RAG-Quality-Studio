
"use client";

import { useState } from "react";
import Link from "next/link";

import {
  ArrowRight,
  AlertTriangle,
  Search,
  FileText,
  ScanSearch,
  Lightbulb,
  GitCompare,
  ShieldCheck,
  BarChart3,
} from "lucide-react";

import type {
  ExternalAssessmentResponse,
  ExternalAssessmentEvaluation,
} from "@/types/external-assessment";

import type {
  MetricName,
  ExternalEvaluationResult,
} from "@/types/external-rag";

import {
  METRIC_NAMES,
  METRIC_LABELS,
  METRIC_DESCRIPTIONS,
} from "@/lib/constants";

import {
  formatMetric,
  formatPercentage,
  formatLabel,
} from "@/lib/formatters";

import {
  Panel,
  MetricCard,
  CoverageBar,
  StatusBadge,
} from "@/components/ui/StudioUI";

import {
  useAssessments,
} from "@/context/AssessmentContext";

interface AssessmentResultsProps {
  assessment: ExternalAssessmentResponse;
}

type QuestionFilter =
  | "all"
  | "failures"
  | "review"
  | "errors";

function isMetricEnabled(
  evaluation: ExternalAssessmentEvaluation,
  metric: MetricName
): boolean {
  if (metric === "semantic_similarity") {
    return evaluation.include_semantic;
  }

  if (metric === "faithfulness_score") {
    return evaluation.include_faithfulness;
  }

  return true;
}

function displayMetric(
  metric: MetricName,
  value: number | null | undefined,
  enabled = true
): string {
  if (!enabled) {
    return "Not enabled";
  }

  if (
    typeof value !== "number" ||
    !Number.isFinite(value)
  ) {
    return "Unavailable";
  }

  return formatMetric(metric, value);
}

function metricLabel(metric: MetricName) {
  return metric === "faithfulness_score"
    ? "Diagnostic faithfulness"
    : METRIC_LABELS[metric];
}

function getMetricEvidence(
  evaluation: ExternalAssessmentEvaluation,
  metric: MetricName
) {
  const enabled = isMetricEnabled(
    evaluation,
    metric
  );

  if (metric === "faithfulness_score") {
    const summary =
      evaluation.faithfulness_summary;

    return {
      enabled,
      mean: enabled
        ? summary.diagnostic_mean
        : null,
      evaluatedCount: enabled
        ? summary.diagnostic_evaluated_count
        : 0,
      totalCount: summary.total_count,
      coverage: enabled
        ? summary.diagnostic_coverage
        : null,
    };
  }

  const aggregate = evaluation.summary[metric];

  return {
    enabled,
    mean: enabled
      ? aggregate?.mean ?? null
      : null,
    evaluatedCount: enabled
      ? aggregate?.evaluated_count ?? 0
      : 0,
    totalCount:
      aggregate?.total_count ??
      evaluation.trace_count,
    coverage:
      enabled && aggregate?.total_count
        ? aggregate.evaluated_count /
          aggregate.total_count
        : null,
  };
}

function hasDetectedFailure(
  result: ExternalEvaluationResult
) {
  return Boolean(
    result.diagnosis &&
      result.diagnosis.failure_type !==
        "no_detected_failure"
  );
}

function requiresReview(
  result: ExternalEvaluationResult
) {
  return Boolean(
    result.diagnosis?.requires_evaluator_review ||
      result.diagnosis?.answer_status ===
        "review_recommended" ||
      result.faithfulness_reliability
        ?.requires_review ||
      result.improvement_plan
        ?.requires_evaluator_review
  );
}

function displayEvidence(value: unknown): string {
  if (value === null || value === undefined) {
    return "Unavailable";
  }

  if (typeof value === "string") {
    return value;
  }

  if (
    typeof value === "number" ||
    typeof value === "boolean"
  ) {
    return String(value);
  }

  return JSON.stringify(value, null, 2);
}

function StructuredEvidence({
  title,
  data,
}: {
  title: string;
  data: unknown;
}) {
  if (data === null || data === undefined) {
    return null;
  }

  return (
    <details className="rounded-lg border border-slate-200">
      <summary className="cursor-pointer px-4 py-3 text-sm font-medium text-slate-700">
        {title}
      </summary>

      <pre className="max-h-96 overflow-auto border-t border-slate-200 bg-slate-50 p-4 text-xs leading-5 text-slate-700">
        {displayEvidence(data)}
      </pre>
    </details>
  );
}

function RecommendationCard({
  recommendation,
  index,
}: {
  recommendation: Record<string, unknown>;
  index: number;
}) {
  const title =
    typeof recommendation.title === "string"
      ? recommendation.title
      : typeof recommendation.action === "string"
        ? recommendation.action
        : `Recommendation ${index + 1}`;

  const description =
    typeof recommendation.description === "string"
      ? recommendation.description
      : typeof recommendation.reason === "string"
        ? recommendation.reason
        : null;

  return (
    <article className="space-y-3 rounded-lg border border-slate-200 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-2">
          <Lightbulb className="mt-0.5 h-4 w-4 shrink-0 text-slate-900" />

          <p className="break-words text-sm font-semibold text-slate-900">
            {title}
          </p>
        </div>

        {typeof recommendation.priority ===
          "string" && (
          <StatusBadge
            status={recommendation.priority}
          />
        )}
      </div>

      {description && (
        <p className="text-sm leading-6 text-slate-600">
          {description}
        </p>
      )}

      <StructuredEvidence
        title="Recommendation evidence and validation"
        data={recommendation}
      />
    </article>
  );
}

function QuestionDetails({
  result,
  evaluation,
}: {
  result: ExternalEvaluationResult;
  evaluation: ExternalAssessmentEvaluation;
}) {
  return (
    <div className="space-y-5">
      <div>
        <p className="text-xs text-slate-500">
          Trace #{result.trace_id}
        </p>

        <h3 className="mt-2 font-semibold text-slate-900">
          {result.question}
        </h3>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {METRIC_NAMES.map((metric) => {
          const value =
            metric === "faithfulness_score"
              ? result.faithfulness_reliability
                  ?.diagnostic_score
              : result.metrics[metric];

          return (
            <MetricCard
              key={metric}
              label={metricLabel(metric)}
              value={displayMetric(
                metric,
                value,
                isMetricEnabled(
                  evaluation,
                  metric
                )
              )}
            />
          );
        })}
      </div>

      <section className="space-y-3">
        <h4 className="text-sm font-semibold text-slate-900">
          Failure diagnosis
        </h4>

        {!evaluation.include_diagnosis ? (
          <p className="text-sm text-slate-500">
            Diagnosis was not enabled.
          </p>
        ) : !result.diagnosis ? (
          <p className="text-sm text-slate-500">
            Diagnosis unavailable.
          </p>
        ) : (
          <>
            <div className="flex flex-wrap gap-2">
              <StatusBadge
                status={
                  result.diagnosis.failure_type
                }
              />

              {result.diagnosis
                .requires_evaluator_review && (
                <StatusBadge status="requires_review" />
              )}
            </div>

            <p className="text-sm leading-6 text-slate-600">
              {result.diagnosis.explanation}
            </p>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-lg bg-slate-50 p-3">
                <p className="text-xs text-slate-500">
                  Retrieval status
                </p>

                <p className="mt-1 text-sm font-medium">
                  {formatLabel(
                    result.diagnosis
                      .retrieval_status
                  )}
                </p>
              </div>

              <div className="rounded-lg bg-slate-50 p-3">
                <p className="text-xs text-slate-500">
                  Answer status
                </p>

                <p className="mt-1 text-sm font-medium">
                  {formatLabel(
                    result.diagnosis.answer_status
                  )}
                </p>
              </div>
            </div>

            {result.diagnosis.findings.map(
              (finding, index) => (
                <article
                  key={`${finding.code}-${index}`}
                  className="space-y-2 rounded-lg border border-slate-200 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-semibold">
                      {formatLabel(finding.code)}
                    </p>

                    {finding.severity && (
                      <StatusBadge
                        status={finding.severity}
                      />
                    )}
                  </div>

                  {finding.message && (
                    <p className="text-sm leading-6 text-slate-600">
                      {finding.message}
                    </p>
                  )}

                  <StructuredEvidence
                    title="Supporting evidence"
                    data={finding.evidence}
                  />
                </article>
              )
            )}
          </>
        )}
      </section>

      <section className="space-y-3">
        <h4 className="text-sm font-semibold text-slate-900">
          Improvement recommendations
        </h4>

        {!evaluation.include_advice ? (
          <p className="text-sm text-slate-500">
            Improvement advisor was not enabled.
          </p>
        ) : !result.improvement_plan ? (
          <p className="text-sm text-slate-500">
            Improvement plan unavailable.
          </p>
        ) : (
          <>
            <p className="text-sm text-slate-500">
              {
                result.improvement_plan
                  .recommendation_count
              }{" "}
              recommendations reported.
            </p>

            {result.improvement_plan
              .recommendations.map(
                (recommendation, index) => (
                  <RecommendationCard
                    key={index}
                    recommendation={
                      recommendation
                    }
                    index={index}
                  />
                )
              )}

            <StructuredEvidence
              title="Complete improvement plan"
              data={result.improvement_plan}
            />
          </>
        )}
      </section>

      {evaluation.include_faithfulness && (
        <section className="space-y-3">
          <h4 className="text-sm font-semibold text-slate-900">
            Faithfulness evidence
          </h4>

          <div className="grid gap-3 sm:grid-cols-2">
            <MetricCard
              label="Raw faithfulness"
              value={displayMetric(
                "faithfulness_score",
                result.faithfulness_reliability
                  ?.raw_score
              )}
            />

            <MetricCard
              label="Diagnostic faithfulness"
              value={displayMetric(
                "faithfulness_score",
                result.faithfulness_reliability
                  ?.diagnostic_score
              )}
            />
          </div>

          {result.faithfulness_reliability && (
            <div className="space-y-2 rounded-lg border border-slate-200 p-4">
              <StatusBadge
                status={
                  result.faithfulness_reliability
                    .status
                }
              />

              {result.faithfulness_reliability
                .reason && (
                <p className="text-sm text-slate-600">
                  {
                    result.faithfulness_reliability
                      .reason
                  }
                </p>
              )}

              <p className="text-xs text-slate-500">
                Usable for diagnosis:{" "}
                {result.faithfulness_reliability
                  .usable_for_diagnosis
                  ? "Yes"
                  : "No"}
              </p>
            </div>
          )}

          {result.faithfulness_details
            ?.claims.map((claim, index) => (
              <article
                key={index}
                className="space-y-2 rounded-lg border border-slate-200 p-4"
              >
                <StatusBadge
                  status={claim.verdict}
                />

                <p className="text-sm font-medium">
                  {claim.claim}
                </p>

                {claim.reason && (
                  <p className="text-sm text-slate-500">
                    {claim.reason}
                  </p>
                )}
              </article>
            ))}

          <StructuredEvidence
            title="Complete faithfulness evidence"
            data={result.faithfulness_details}
          />
        </section>
      )}

      {result.evaluation_errors.length > 0 && (
        <section className="space-y-3 rounded-lg border border-amber-200 bg-amber-50 p-4">
          <h4 className="flex items-center gap-2 text-sm font-semibold text-amber-900">
            <AlertTriangle className="h-4 w-4" />
            Evaluation errors
          </h4>

          {result.evaluation_errors.map(
            (error, index) => (
              <div
                key={index}
                className="text-sm text-amber-800"
              >
                <p className="font-medium">
                  {formatLabel(error.metric)}
                </p>

                <p className="mt-1">
                  {error.reason}
                </p>
              </div>
            )
          )}
        </section>
      )}

      <StructuredEvidence
        title="Complete question evaluation"
        data={result}
      />
    </div>
  );
}

export default function AssessmentResults({
  assessment,
}: AssessmentResultsProps) {
  const {
    setEvaluation,
  } = useAssessments();

  const [search, setSearch] =
    useState("");

  const [filter, setFilter] =
    useState<QuestionFilter>("all");

  const [selectedTraceId, setSelectedTraceId] =
    useState<number | null>(null);

  const evaluation = assessment.evaluation;

  if (
    assessment.assessment_status !==
      "completed" ||
    assessment.evaluation_status !==
      "completed" ||
    !evaluation
  ) {
    return (
      <Panel title="Quality evaluation results">
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-5">
          <p className="text-sm font-semibold text-slate-800">
            Quality metrics unavailable
          </p>

          <p className="mt-2 text-sm leading-6 text-slate-500">
            A completed quality evaluation is
            required before retrieval, answer
            quality and grounding metrics can
            be displayed. Execution failure is
            not equivalent to a zero quality score.
          </p>
        </div>
      </Panel>
    );
  }

  if (
    evaluation.run_id !==
      assessment.external_run_id ||
    evaluation.project_id !==
      assessment.project_id ||
    evaluation.report_id !==
      assessment.report_id
  ) {
    return (
      <Panel title="Evaluation provenance">
        <p
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800"
        >
          The evaluation identifiers do not match
          the assessment response. Results cannot
          be safely associated with this execution.
        </p>
      </Panel>
    );
  }

  const faithfulness =
    evaluation.faithfulness_summary;

  const failureCount =
    evaluation.results.filter(
      hasDetectedFailure
    ).length;

  const diagnosedCount =
    evaluation.results.filter(
      (result) => Boolean(result.diagnosis)
    ).length;

  const reviewCount =
    evaluation.results.filter(
      requiresReview
    ).length;

  const errorCount =
    evaluation.results.filter(
      (result) =>
        result.evaluation_errors.length > 0
    ).length;

  const recommendationCount =
    evaluation.results.reduce(
      (total, result) =>
        total +
        (result.improvement_plan
          ?.recommendation_count ?? 0),
      0
    );

  const filteredResults =
    evaluation.results.filter((result) => {
      const matchesSearch =
        result.question
          .toLowerCase()
          .includes(
            search.trim().toLowerCase()
          ) ||
        String(result.trace_id).includes(
          search.trim()
        );

      if (!matchesSearch) return false;

      if (filter === "failures") {
        return hasDetectedFailure(result);
      }

      if (filter === "review") {
        return requiresReview(result);
      }

      if (filter === "errors") {
        return (
          result.evaluation_errors.length > 0
        );
      }

      return true;
    });

  const selectedResult =
    evaluation.results.find(
      (result) =>
        result.trace_id === selectedTraceId
    );

  function publishEvaluation() {
    setEvaluation(evaluation);
  }

  const navigation = [
    {
      title: "Evaluation Studio",
      description:
        "Open the existing evaluation workspace.",
      href:
        `/evaluation-studio?run=${evaluation.run_id}`,
      icon: BarChart3,
    },
    {
      title: "Trace Inspector",
      description:
        "Inspect answers and retrieved evidence.",
      href: "/trace-inspector",
      icon: ScanSearch,
    },
    {
      title: "Failure Intelligence",
      description:
        "Investigate detected quality failures.",
      href: "/failures",
      icon: AlertTriangle,
    },
    {
      title: "Improvement Advisor",
      description:
        "Explore improvement recommendations.",
      href: "/advisor",
      icon: Lightbulb,
    },
    {
      title: "Version Comparison",
      description:
        "Compare this run with another version.",
      href: "/comparison",
      icon: GitCompare,
    },
    {
      title: "Deployment Readiness",
      description:
        "Configure and assess quality policies.",
      href: "/readiness",
      icon: ShieldCheck,
    },
    {
      title: "Saved Reports",
      description:
        `Open report history. Report #${assessment.report_id}.`,
      href: "/reports",
      icon: FileText,
    },
  ];

  return (
    <section className="space-y-6">
      <Panel
        title="Quality evaluation results"
        description={`${evaluation.source_name} · Run #${evaluation.run_id} · ${evaluation.trace_count} traces · Top-K ${evaluation.k}`}
      >
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {METRIC_NAMES.map((metric) => {
            const evidence =
              getMetricEvidence(
                evaluation,
                metric
              );

            return (
              <MetricCard
                key={metric}
                label={metricLabel(metric)}
                value={displayMetric(
                  metric,
                  evidence.mean,
                  evidence.enabled
                )}
                description={
                  evidence.enabled
                    ? `${evidence.evaluatedCount} of ${evidence.totalCount} traces evaluated`
                    : "Disabled in evaluation configuration"
                }
              />
            );
          })}
        </div>

        <p className="mt-4 text-xs leading-5 text-slate-500">
          Scores describe the selected benchmark.
          They do not establish statistical
          significance or production readiness.
          Generation latency is reported by the
          external application, not measured
          HTTP request duration.
        </p>
      </Panel>

      <Panel
        title="Quality metric overview"
        description="Available aggregate scores. Missing metrics are not plotted as zero."
      >
        <div className="space-y-5">
          {METRIC_NAMES.filter(
            (metric) =>
              metric !==
              "generation_time_seconds"
          ).map((metric) => {
            const evidence =
              getMetricEvidence(
                evaluation,
                metric
              );

            const value = evidence.mean;

            const validBar =
              evidence.enabled &&
              typeof value === "number" &&
              Number.isFinite(value) &&
              value >= 0 &&
              value <= 1;

            return (
              <div
                key={metric}
                className="space-y-2"
              >
                <div className="flex items-center justify-between gap-3 text-sm">
                  <span className="font-medium text-slate-700">
                    {metricLabel(metric)}
                  </span>

                  <span className="text-slate-600">
                    {displayMetric(
                      metric,
                      value,
                      evidence.enabled
                    )}
                  </span>
                </div>

                {validBar && (
                  <div
                    role="progressbar"
                    aria-label={metricLabel(metric)}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={value * 100}
                    className="h-2.5 overflow-hidden rounded-full bg-slate-100"
                  >
                    <div
                      className="h-full rounded-full bg-slate-900"
                      style={{
                        width: `${value * 100}%`,
                      }}
                    />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </Panel>

      <Panel
        title="Metric evidence coverage"
        description="Coverage measures the proportion of traces contributing to each metric, not the quality score itself."
      >
        <div className="overflow-x-auto">
          <table className="studio-table">
            <thead>
              <tr>
                <th>Metric</th>
                <th>Value</th>
                <th>Evaluated traces</th>
                <th>Coverage</th>
              </tr>
            </thead>

            <tbody>
              {METRIC_NAMES.map((metric) => {
                const evidence =
                  getMetricEvidence(
                    evaluation,
                    metric
                  );

                return (
                  <tr key={metric}>
                    <td className="min-w-56">
                      <p className="font-medium">
                        {metricLabel(metric)}
                      </p>

                      <p className="mt-1 max-w-md text-xs leading-5 text-slate-500">
                        {
                          METRIC_DESCRIPTIONS[
                            metric
                          ]
                        }
                      </p>
                    </td>

                    <td className="whitespace-nowrap">
                      {displayMetric(
                        metric,
                        evidence.mean,
                        evidence.enabled
                      )}
                    </td>

                    <td className="whitespace-nowrap">
                      {evidence.enabled
                        ? `${evidence.evaluatedCount} / ${evidence.totalCount}`
                        : "Not enabled"}
                    </td>

                    <td className="min-w-40">
                      {evidence.enabled ? (
                        <CoverageBar
                          value={evidence.coverage}
                        />
                      ) : (
                        <span className="text-xs text-slate-500">
                          Not enabled
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        <p className="mt-4 text-xs leading-5 text-slate-500">
          Retrieval metric availability does not
          establish the correctness or completeness
          of benchmark relevance labels.
        </p>
      </Panel>

      <Panel
        title="Faithfulness reliability"
        description="Separate raw model judgments from scores accepted for diagnostic use."
      >
        {!evaluation.include_faithfulness ? (
          <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-500">
            Faithfulness evaluation was not enabled
            for this assessment.
          </p>
        ) : (
          <div className="space-y-5">
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <MetricCard
                label="Raw mean"
                value={displayMetric(
                  "faithfulness_score",
                  faithfulness.raw_mean
                )}
              />

              <MetricCard
                label="Diagnostic mean"
                value={displayMetric(
                  "faithfulness_score",
                  faithfulness.diagnostic_mean
                )}
              />

              <MetricCard
                label="Excluded scores"
                value={
                  faithfulness.excluded_score_count
                }
              />

              <MetricCard
                label="Requires review"
                value={
                  faithfulness.requires_review_count
                }
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <p className="text-sm font-medium">
                  Raw coverage
                </p>

                <CoverageBar
                  value={faithfulness.raw_coverage}
                />
              </div>

              <div className="space-y-2">
                <p className="text-sm font-medium">
                  Diagnostic coverage
                </p>

                <CoverageBar
                  value={
                    faithfulness.diagnostic_coverage
                  }
                />
              </div>
            </div>

            <div className="space-y-2 rounded-lg border border-amber-200 bg-amber-50 p-4">
              <p className="text-sm font-semibold text-amber-900">
                Provisional evaluator judgments
              </p>

              {faithfulness.limitations.map(
                (limitation, index) => (
                  <p
                    key={index}
                    className="text-xs leading-5 text-amber-800"
                  >
                    {limitation}
                  </p>
                )
              )}
            </div>

            <StructuredEvidence
              title="Faithfulness status distribution"
              data={faithfulness.status_counts}
            />
          </div>
        )}
      </Panel>

      <Panel title="Failure intelligence overview">
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard
            label="Diagnosed traces"
            value={
              evaluation.include_diagnosis
                ? `${diagnosedCount} / ${evaluation.trace_count}`
                : "Not enabled"
            }
          />

          <MetricCard
            label="Detected failures"
            value={
              evaluation.include_diagnosis
                ? diagnosedCount > 0
                  ? failureCount
                  : "Unavailable"
                : "Not enabled"
            }
          />

          <MetricCard
            label="Flagged for review"
            value={
              evaluation.include_diagnosis ||
              evaluation.include_faithfulness ||
              evaluation.include_advice
                ? reviewCount
                : "Not assessed"
            }
          />

          <MetricCard
            label="Traces with evaluation errors"
            value={errorCount}
          />
        </div>

        <div className="mt-4">
          <StructuredEvidence
            title="Run-level diagnosis summary"
            data={evaluation.diagnosis_summary}
          />
        </div>
      </Panel>

      <Panel
        title="Improvement advisor overview"
        description="Recommendations are derived from backend diagnostic findings."
      >
        {!evaluation.include_advice ? (
          <p className="text-sm text-slate-500">
            Improvement advisor was not enabled.
          </p>
        ) : (
          <div className="space-y-4">
            <MetricCard
              label="Question-level recommendations"
              value={
                evaluation.results.some(
                  (result) =>
                    Boolean(
                      result.improvement_plan
                    )
                )
                  ? recommendationCount
                  : "Unavailable"
              }
              description="Includes recommendations reported across individual traces; duplicates may occur."
            />

            <StructuredEvidence
              title="Run-level improvement plan"
              data={
                evaluation.run_improvement_plan
              }
            />

            <Link
              href="/advisor"
              onClick={publishEvaluation}
              className="studio-button-secondary"
            >
              <Lightbulb className="h-4 w-4" />
              Open improvement advisor
            </Link>
          </div>
        )}
      </Panel>

      <Panel
        title="Question-level analysis"
        description="Search and inspect individual benchmark evaluation results."
      >
        <div className="mb-5 grid gap-3 md:grid-cols-[minmax(0,1fr)_220px]">
          <label className="block">
            <span className="studio-label">
              Search questions
            </span>

            <div className="relative">
              <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" />

              <input
                className="studio-input pl-9"
                placeholder="Search question or trace ID"
                value={search}
                onChange={(event) =>
                  setSearch(event.target.value)
                }
              />
            </div>
          </label>

          <label className="block">
            <span className="studio-label">
              Filter results
            </span>

            <select
              className="studio-input"
              value={filter}
              onChange={(event) =>
                setFilter(
                  event.target
                    .value as QuestionFilter
                )
              }
            >
              <option value="all">
                All questions
              </option>

              <option value="failures">
                Detected failures
              </option>

              <option value="review">
                Flagged for review
              </option>

              <option value="errors">
                Evaluation errors
              </option>
            </select>
          </label>
        </div>

        <p className="mb-3 text-xs text-slate-500">
          Showing {filteredResults.length} of{" "}
          {evaluation.results.length} results
        </p>

        <div className="overflow-x-auto">
          <table className="studio-table">
            <thead>
              <tr>
                <th>Question</th>
                <th>Precision</th>
                <th>Recall</th>
                <th>Exact match</th>
                <th>Citation</th>
                <th>Faithfulness</th>
                <th>Diagnosis</th>
                <th>Details</th>
              </tr>
            </thead>

            <tbody>
              {filteredResults.map((result) => (
                <tr key={result.trace_id}>
                  <td className="min-w-56">
                    <p className="text-xs text-slate-400">
                      Trace #{result.trace_id}
                    </p>

                    <p className="mt-1 font-medium">
                      {result.question}
                    </p>
                  </td>

                  <td>
                    {formatPercentage(
                      result.metrics.precision_at_k
                    )}
                  </td>

                  <td>
                    {formatPercentage(
                      result.metrics.recall_at_k
                    )}
                  </td>

                  <td>
                    {formatPercentage(
                      result.metrics.exact_match
                    )}
                  </td>

                  <td>
                    {formatPercentage(
                      result.metrics.citation_validity
                    )}
                  </td>

                  <td>
                    {displayMetric(
                      "faithfulness_score",
                      result.faithfulness_reliability
                        ?.diagnostic_score,
                      evaluation.include_faithfulness
                    )}
                  </td>

                  <td>
                    {result.diagnosis ? (
                      <StatusBadge
                        status={
                          result.diagnosis
                            .failure_type
                        }
                      />
                    ) : evaluation.include_diagnosis ? (
                      "Unavailable"
                    ) : (
                      "Not enabled"
                    )}
                  </td>

                  <td>
                    <button
                      type="button"
                      className="text-sm font-medium text-slate-900"
                      onClick={() =>
                        setSelectedTraceId(
                          result.trace_id
                        )
                      }
                    >
                      Inspect
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {filteredResults.length === 0 && (
            <p className="py-8 text-center text-sm text-slate-500">
              No results match the current filters.
            </p>
          )}
        </div>
      </Panel>

      {selectedResult && (
        <Panel title="Selected question evidence">
          <div className="mb-5 flex flex-wrap justify-end gap-3">
            <Link
              href={`/trace-inspector?trace=${selectedResult.trace_id}`}
              onClick={publishEvaluation}
              className="studio-button-secondary"
            >
              Open trace inspector
              <ArrowRight className="h-4 w-4" />
            </Link>

            <button
              type="button"
              className="studio-button-secondary"
              onClick={() =>
                setSelectedTraceId(null)
              }
            >
              Close details
            </button>
          </div>

          <QuestionDetails
            result={selectedResult}
            evaluation={evaluation}
          />
        </Panel>
      )}

      <Panel
        title="Continue your analysis"
        description="Open existing analysis workflows using this assessment's evaluation context."
      >
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {navigation.map((item) => {
            const Icon = item.icon;

            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={publishEvaluation}
                className="group rounded-lg border border-slate-200 p-4 transition-colors hover:border-slate-300 hover:bg-slate-50"
              >
                <div className="flex items-center gap-3">
                  <div className="rounded-lg bg-slate-100 p-2 text-slate-900">
                    <Icon className="h-5 w-5" />
                  </div>

                  <p className="flex-1 text-sm font-semibold text-slate-900">
                    {item.title}
                  </p>

                  <ArrowRight className="h-4 w-4 text-slate-400 group-hover:text-slate-900" />
                </div>

                <p className="mt-3 text-xs leading-5 text-slate-500">
                  {item.description}
                </p>
              </Link>
            );
          })}
        </div>

        <p className="mt-4 text-xs leading-5 text-slate-500">
          Opening these pages does not itself
          execute another benchmark. Comparison
          and readiness require their own
          configurations and assessment actions.
        </p>
      </Panel>
    </section>
  );
}
