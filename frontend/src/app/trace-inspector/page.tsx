"use client";

import Link from "next/link";

import {
  Suspense,
  useEffect,
  useState,
} from "react";

import {
  useSearchParams,
} from "next/navigation";

import {
  externalApi,
} from "@/lib/api";
import GroundingHighlighter from "@/components/ui/GroundingHighlighter";

import type {
  ExternalRunDetail,
} from "@/types/external-rag";

import {
  useAssessments,
} from "@/context/AssessmentContext";

import {
  METRIC_NAMES,
  METRIC_LABELS,
} from "@/lib/constants";

import {
  formatMetric,
  formatLabel,
  getErrorMessage,
} from "@/lib/formatters";

import {
  PageHeader,
  Panel,
  MetricCard,
  StatusBadge,
  LoadingState,
  ErrorState,
  EmptyState,
} from "@/components/ui/StudioUI";

function TraceInspectorContent() {
  const searchParams = useSearchParams();

  const { evaluation } = useAssessments();

  const [traceId, setTraceId] = useState(
    searchParams.get("trace") ?? ""
  );

  const [runDetail, setRunDetail] =
    useState<ExternalRunDetail | null>(null);

  const [error, setError] =
    useState("");

  const [loadedRunId, setLoadedRunId] =
    useState<number | null>(null);

  const runId = evaluation?.run_id;

  useEffect(() => {
    if (!runId) return;

    let active = true;

    externalApi
      .getRun(runId)
      .then((data) => {
        if (!active) return;

        setRunDetail(data);
        setLoadedRunId(runId);
        setError("");
      })
      .catch((err) => {
        if (!active) return;

        setError(getErrorMessage(err));
        setLoadedRunId(runId);
      });

    return () => {
      active = false;
    };
  }, [runId]);

  if (!evaluation) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Trace inspector"
          description="Inspect question-level evaluation evidence."
        />

        <EmptyState
          title="No active evaluation"
          description="Run an external evaluation first. Assessment results are available during the current browser session."
          action={
            <Link
              href="/evaluation-studio"
              className="studio-button"
            >
              Open evaluation studio
            </Link>
          }
        />
      </div>
    );
  }

  if (loadedRunId !== evaluation.run_id) {
    return (
      <LoadingState message="Loading trace evidence..." />
    );
  }

  if (error) {
    return <ErrorState message={error} />;
  }

  const result =
    evaluation.results.find(
      (item) =>
        item.trace_id === Number(traceId)
    ) ?? evaluation.results[0];

  if (!result) {
    return (
      <EmptyState
        title="No trace results"
        description="The current evaluation does not contain question-level results."
      />
    );
  }

  const trace = runDetail?.traces.find(
    (item) => item.id === result.trace_id
  );

  const reliability =
    result.faithfulness_reliability;

  const faithfulness =
    result.faithfulness_details;

  return (
    <div className="space-y-7">
      <PageHeader
        title="Trace inspector"
        description="Examine generated answers, reference answers, retrieved evidence, metric scores and individual claim judgments."
      />

      <Panel
        title="Select evaluated trace"
        description={`${evaluation.source_name} · Run #${evaluation.run_id}`}
      >
        <select
          aria-label="Select evaluated trace"
          className="studio-input"
          value={result.trace_id}
          onChange={(event) =>
            setTraceId(event.target.value)
          }
        >
          {evaluation.results.map((item) => (
            <option
              key={item.trace_id}
              value={item.trace_id}
            >
              #{item.trace_id} — {item.question}
            </option>
          ))}
        </select>
      </Panel>

      <Panel title="Question and answers">
        <p className="text-lg font-semibold">
          {result.question}
        </p>

        <div className="mt-5 grid gap-4 md:grid-cols-2">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Generated answer
            </p>

            <p className="mt-3 whitespace-pre-wrap text-sm leading-7">
              {trace
                ? trace.generated_answer ||
                  "Empty answer"
                : "Trace unavailable"}
            </p>
          </div>

          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Reference answer
            </p>

            <p className="mt-3 whitespace-pre-wrap text-sm leading-7">
              {trace?.reference_answer ??
                "Not provided"}
            </p>
          </div>
        </div>
      </Panel>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {METRIC_NAMES.map((metric) => (
          <MetricCard
            key={metric}
            label={
              metric === "faithfulness_score"
                ? "Diagnostic faithfulness"
                : METRIC_LABELS[metric]
            }
            value={formatMetric(
              metric,
              metric === "faithfulness_score"
                ? reliability?.diagnostic_score
                : result.metrics[metric]
            )}
          />
        ))}
      </div>

      {trace && (
        <GroundingHighlighter
          answer={trace.generated_answer ?? ""}
          contexts={(trace.retrieved_contexts ?? []).map(
            (ctx, idx) => ({
              title: ctx.id || `Chunk ${idx + 1}`,
              text: ctx.text ?? "",
              score: ctx.score,
            })
          )}
          claims={faithfulness?.claims}
          verificationReliable={
            reliability
              ? reliability.usable_for_diagnosis === true &&
                reliability.requires_review !== true
              : Boolean(faithfulness?.claims?.length)
          }
          semanticSimilarity={result.metrics.semantic_similarity}
          faithfulnessScore={
            reliability?.diagnostic_score ??
            result.metrics.faithfulness_score
          }
        />
      )}

      <Panel
        title="Retrieved evidence"
        description="Context identifiers, retrieval order, relevance labels and citations from the imported trace."
      >
        {!trace?.retrieved_contexts?.length ? (
          <EmptyState
            title="No retrieved evidence"
            description="Claim verification and retrieval evaluation may be unavailable."
          />
        ) : (
          <div className="space-y-3">
            {trace.retrieved_contexts.map(
              (context, index) => {
                const cited =
                  trace.citation_ids?.includes(
                    context.id
                  );

                const relevant =
                  trace.relevant_context_ids
                    ?.length
                    ? trace.relevant_context_ids.includes(
                        context.id
                      )
                    : null;

                return (
                  <div
                    key={context.id}
                    className="rounded-lg border border-slate-200 p-4"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-md bg-slate-100 px-2 py-1 text-xs font-medium">
                        Rank {index + 1}
                      </span>

                      <span className="break-all text-xs font-medium text-slate-900">
                        {context.id}
                      </span>

                      {cited && (
                        <StatusBadge status="cited" />
                      )}

                      {relevant !== null && (
                        <StatusBadge
                          status={
                            relevant
                              ? "relevant"
                              : "not_in_relevance_labels"
                          }
                        />
                      )}
                    </div>

                    <p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-slate-700">
                      {context.text}
                    </p>

                    {context.score != null && (
                      <p className="mt-2 text-xs text-slate-500">
                        Source retrieval score:{" "}
                        {context.score}
                      </p>
                    )}
                  </div>
                );
              }
            )}
          </div>
        )}

        <div className="mt-5 space-y-2 text-sm">
          <p className="wrap-break-word">
            <strong>Citation IDs: </strong>

            {trace?.citation_ids?.join(", ") ||
              "None provided"}
          </p>

          <p className="wrap-break-word">
            <strong>Relevant context IDs: </strong>

            {trace?.relevant_context_ids?.join(
              ", "
            ) || "None provided"}
          </p>
        </div>
      </Panel>

      <Panel
        title="Faithfulness and claim verification"
        description="Provisional AI-assisted judgments based on retrieved evidence."
      >
        {reliability && (
          <div className="mb-5 rounded-lg border border-slate-200 bg-slate-50 p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-sm font-medium">
                Evaluator reliability
              </p>

              <StatusBadge
                status={reliability.status}
              />
            </div>

            <p className="mt-2 text-sm text-slate-600">
              {reliability.reason ??
                "No additional explanation provided."}
            </p>

            <div className="mt-4 grid gap-3 md:grid-cols-2">
              <MetricCard
                label="Raw faithfulness"
                value={formatMetric(
                  "faithfulness_score",
                  reliability.raw_score
                )}
              />

              <MetricCard
                label="Diagnostic faithfulness"
                value={formatMetric(
                  "faithfulness_score",
                  reliability.diagnostic_score
                )}
              />
            </div>
          </div>
        )}

        {!faithfulness ? (
          <EmptyState
            title="Claim verification unavailable"
            description="Faithfulness evaluation was disabled, lacked evidence or could not complete."
          />
        ) : (
          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <MetricCard
                label="Total claims"
                value={faithfulness.total_claims}
              />

              <MetricCard
                label="Supported"
                value={faithfulness.supported_claims}
              />

              <MetricCard
                label="Contradicted"
                value={faithfulness.contradicted_claims}
              />

              <MetricCard
                label="Unverifiable"
                value={faithfulness.unverifiable_claims}
              />
            </div>

            {faithfulness.claims.map(
              (claim, index) => (
                <div
                  key={index}
                  className="rounded-lg border border-slate-200 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-xs font-medium text-slate-500">
                      Claim {index + 1}
                    </p>

                    <StatusBadge
                      status={claim.verdict}
                    />
                  </div>

                  <p className="mt-3 font-medium">
                    {claim.claim}
                  </p>

                  {claim.reason && (
                    <p className="mt-2 text-sm leading-6 text-slate-600">
                      {claim.reason}
                    </p>
                  )}
                </div>
              )
            )}

            {faithfulness.extraction_integrity && (
              <details className="rounded-lg border border-slate-200 p-4">
                <summary className="cursor-pointer text-sm font-medium">
                  Extraction integrity audit
                </summary>

                <pre className="mt-4 max-h-96 overflow-auto rounded-lg bg-slate-950 p-4 text-xs text-slate-200">
                  {JSON.stringify(
                    faithfulness.extraction_integrity,
                    null,
                    2
                  )}
                </pre>
              </details>
            )}

            {faithfulness.numerical_audit && (
              <details className="rounded-lg border border-slate-200 p-4">
                <summary className="cursor-pointer text-sm font-medium">
                  Numerical consistency audit
                </summary>

                <pre className="mt-4 max-h-96 overflow-auto rounded-lg bg-slate-950 p-4 text-xs text-slate-200">
                  {JSON.stringify(
                    faithfulness.numerical_audit,
                    null,
                    2
                  )}
                </pre>
              </details>
            )}
          </div>
        )}
      </Panel>

      <Panel title="Failure diagnosis">
        {!result.diagnosis ? (
          <p className="text-sm text-slate-500">
            Diagnosis was not evaluated.
          </p>
        ) : (
          <div className="space-y-4">
            <StatusBadge
              status={
                result.diagnosis.failure_type
              }
            />

            <p className="text-sm leading-6 text-slate-700">
              {result.diagnosis.explanation}
            </p>

            <div className="grid gap-3 md:grid-cols-2">
              <MetricCard
                label="Retrieval status"
                value={formatLabel(
                  result.diagnosis.retrieval_status
                )}
              />

              <MetricCard
                label="Answer status"
                value={formatLabel(
                  result.diagnosis.answer_status
                )}
              />
            </div>

            {(() => {
              const assessment = (
                result.diagnosis as unknown as {
                  retrieval_assessment?: {
                    coverage_status?: string;
                    required_relevant_count?: number | null;
                    retrieved_relevant_count?: number | null;
                    missing_relevant_ids?: string[];
                    recall_score?: number | null;
                    recall_threshold?: number | null;
                    threshold_passed?: boolean | null;
                  };
                }
              ).retrieval_assessment;

              if (!assessment) return null;

              return (
                <div className="grid gap-3 rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs sm:grid-cols-2 lg:grid-cols-4">
                  <div>
                    <p className="text-slate-500">Evidence coverage</p>
                    <p className="mt-1 font-semibold text-slate-900">
                      {formatLabel(assessment.coverage_status ?? "unknown")}
                    </p>
                  </div>
                  <div>
                    <p className="text-slate-500">Required / Retrieved</p>
                    <p className="mt-1 font-semibold text-slate-900">
                      {assessment.required_relevant_count ?? "N/A"} /{" "}
                      {assessment.retrieved_relevant_count ?? "N/A"}
                    </p>
                  </div>
                  <div>
                    <p className="text-slate-500">Recall vs Threshold</p>
                    <p className="mt-1 font-semibold text-slate-900">
                      {assessment.recall_score !== null &&
                      assessment.recall_score !== undefined
                        ? `${Math.round(assessment.recall_score * 100)}%`
                        : "N/A"}{" "}
                      (min{" "}
                      {assessment.recall_threshold !== null &&
                      assessment.recall_threshold !== undefined
                        ? `${Math.round(assessment.recall_threshold * 100)}%`
                        : "N/A"}
                      {" · "}
                      {assessment.threshold_passed === true
                        ? "Pass"
                        : assessment.threshold_passed === false
                          ? "Fail"
                          : "N/A"}
                      )
                    </p>
                  </div>
                  <div>
                    <p className="text-slate-500">Missing relevant IDs</p>
                    <p className="mt-1 break-all font-semibold text-slate-900">
                      {assessment.missing_relevant_ids?.length
                        ? assessment.missing_relevant_ids.join(", ")
                        : "None"}
                    </p>
                  </div>
                </div>
              );
            })()}

            {result.diagnosis.findings.map(
              (finding, index) => (
                <div
                  key={index}
                  className="rounded-lg border border-slate-200 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-medium">
                      {formatLabel(finding.code)}
                    </p>

                    {finding.severity && (
                      <StatusBadge
                        status={finding.severity}
                      />
                    )}
                  </div>

                  {finding.message && (
                    <p className="mt-2 text-sm text-slate-600">
                      {finding.message}
                    </p>
                  )}

                  <details className="mt-3">
                    <summary className="cursor-pointer text-xs text-slate-900">
                      Inspect finding evidence
                    </summary>

                    <pre className="mt-2 max-h-72 overflow-auto rounded-lg bg-slate-950 p-3 text-xs text-slate-200">
                      {JSON.stringify(
                        finding,
                        null,
                        2
                      )}
                    </pre>
                  </details>
                </div>
              )
            )}
          </div>
        )}
      </Panel>

      {result.evaluation_errors.length > 0 && (
        <Panel title="Evaluation limitations and errors">
          <div className="space-y-3">
            {result.evaluation_errors.map(
              (item, index) => (
                <div
                  key={index}
                  className="rounded-lg border border-amber-200 bg-amber-50 p-4"
                >
                  <p className="text-sm font-medium text-amber-800">
                    {formatLabel(item.metric)}
                  </p>

                  <p className="mt-1 text-xs text-amber-700">
                    {item.reason}
                  </p>
                </div>
              )
            )}
          </div>
        </Panel>
      )}

      <div className="flex flex-wrap gap-3">
        <Link
          href="/evaluation-studio"
          className="studio-button-secondary"
        >
          Back to evaluation
        </Link>

        <Link
          href="/failures"
          className="studio-button"
        >
          Open failure intelligence
        </Link>
      </div>
    </div>
  );
}

export default function TraceInspectorPage() {
  return (
    <Suspense
      fallback={
        <LoadingState message="Preparing trace inspector..." />
      }
    >
      <TraceInspectorContent />
    </Suspense>
  );
}