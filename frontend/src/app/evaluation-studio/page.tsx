"use client";

import Link from "next/link";

import {
  Suspense,
  useEffect,
  useState,
} from "react";

import type { FormEvent } from "react";

import {
  useSearchParams,
} from "next/navigation";

import {
  Play,
  ArrowRight,
  AlertTriangle,
} from "lucide-react";

import {
  api,
  externalApi,
} from "@/lib/api";

import type {
  Project,
} from "@/lib/api";

import type {
  ExternalRun,
  EvaluationConfiguration,
} from "@/types/external-rag";

import {
  DEFAULT_EVALUATION_CONFIG,
  METRIC_NAMES,
  METRIC_LABELS,
  METRIC_DESCRIPTIONS,
} from "@/lib/constants";

import {
  formatMetric,
  formatPercentage,
  getErrorMessage,
} from "@/lib/formatters";

import {
  useAssessments,
} from "@/context/AssessmentContext";

import {
  PageHeader,
  Panel,
  MetricCard,
  StatusBadge,
  CoverageBar,
  LoadingState,
  ErrorState,
  EmptyState,
} from "@/components/ui/StudioUI";

import RunSelector from "@/components/ui/RunSelector";
import EvaluationOptions from "@/components/ui/EvaluationOptions";

function EvaluationStudioContent() {
  const searchParams = useSearchParams();

  const {
    evaluation,
    setEvaluation,
  } = useAssessments();

  const [projects, setProjects] =
    useState<Project[]>([]);

  const [runs, setRuns] =
    useState<ExternalRun[]>([]);

  const [projectId, setProjectId] =
    useState("");

  const [runId, setRunId] = useState(
    searchParams.get("run") ??
      (evaluation
        ? String(evaluation.run_id)
        : "")
  );

  const [config, setConfig] =
    useState<EvaluationConfiguration>({
      ...DEFAULT_EVALUATION_CONFIG,
    });

  const [loading, setLoading] =
    useState(true);

  const [busy, setBusy] =
    useState(false);

  const [error, setError] =
    useState("");

  useEffect(() => {
    let active = true;

    Promise.all([
      api.getProjects(),
      externalApi.getRuns(),
    ])
      .then(([projectData, runData]) => {
        if (!active) return;

        setProjects(projectData);
        setRuns(runData);
      })
      .catch((err) => {
        if (active) {
          setError(getErrorMessage(err));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const selectedRun = runs.find(
    (run) => run.id === Number(runId)
  );

  async function executeEvaluation(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    if (busy || !selectedRun) return;

    setError("");

    if (
      !Number.isInteger(config.k) ||
      config.k < 1 ||
      config.k > 100
    ) {
      setError(
        "Top-K must be an integer between 1 and 100."
      );
      return;
    }

    setBusy(true);

    try {
      const response =
        await externalApi.evaluateRun(
          selectedRun.id,
          config
        );

      setEvaluation(response);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <LoadingState message="Loading evaluation workspace..." />
    );
  }

  return (
    <div className="space-y-7">
      <PageHeader
        title="Evaluation studio"
        description="Measure external RAG quality using deterministic retrieval metrics, semantic similarity and evidence-aware claim verification."
      />

      {error && (
        <ErrorState message={error} />
      )}

      <Panel
        title="Evaluation configuration"
        description="Choose an imported run and configure the evaluation pipeline."
      >
        <form
          onSubmit={executeEvaluation}
          className="space-y-6"
        >
          <RunSelector
            projects={projects}
            runs={runs}
            projectId={projectId}
            runId={runId}
            onProjectChange={setProjectId}
            onRunChange={setRunId}
            disabled={busy}
          />

          {selectedRun && (
            <div className="rounded-lg border border-indigo-100 bg-indigo-50 p-4 text-sm text-indigo-800">
              Selected run:{" "}
              <strong>
                {selectedRun.source_name}
              </strong>
              {" · "}
              {selectedRun.trace_count} traces
            </div>
          )}

          <EvaluationOptions
            config={config}
            onChange={setConfig}
            disabled={busy}
          />

          <div className="flex items-start gap-3 rounded-lg border border-amber-200 bg-amber-50 p-4">
            <AlertTriangle
              size={18}
              className="mt-0.5 shrink-0 text-amber-600"
            />

            <p className="text-xs leading-5 text-amber-800">
              AI-assisted faithfulness judgments are
              provisional. Semantic similarity does not
              establish factual correctness. Missing
              evidence will be reported as unavailable.
            </p>
          </div>

          <button
            type="submit"
            disabled={busy || !selectedRun}
            className="studio-button"
          >
            <Play size={16} />

            {busy
              ? "Evaluation running..."
              : "Execute evaluation"}
          </button>
        </form>
      </Panel>

      {busy && (
        <LoadingState
          message="Evaluating RAG traces..."
          description="The backend is calculating metrics and, when enabled, running local embedding and claim-verification models. Larger runs may take several minutes."
        />
      )}

      {!busy && !evaluation && (
        <EmptyState
          title="No evaluation results"
          description="Select an imported run and execute the evaluation to inspect its quality metrics."
          action={
            <Link
              href="/external-rag"
              className="studio-button-secondary"
            >
              Manage external traces
            </Link>
          }
        />
      )}

      {!busy && evaluation && (
        <>
          <Panel
            title="Evaluation results"
            description={`${evaluation.source_name} · Run #${evaluation.run_id} · ${evaluation.trace_count} traces · Top-K ${evaluation.k}`}
          >
            {Number(runId) !==
              evaluation.run_id && (
              <p className="mb-4 rounded-lg bg-amber-50 p-3 text-xs text-amber-800">
                The results below belong to the last
                completed evaluation, not the currently
                selected run.
              </p>
            )}

            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {METRIC_NAMES.map((metric) => {
                const aggregate =
                  evaluation.summary[metric];

                const value =
                  metric === "faithfulness_score"
                    ? evaluation.faithfulness_summary
                        .diagnostic_mean
                    : aggregate?.mean;

                const evaluatedCount =
                  metric === "faithfulness_score"
                    ? evaluation.faithfulness_summary
                        .diagnostic_evaluated_count
                    : aggregate?.evaluated_count;

                return (
                  <MetricCard
                    key={metric}
                    label={
                      metric === "faithfulness_score"
                        ? "Diagnostic faithfulness"
                        : METRIC_LABELS[metric]
                    }
                    value={formatMetric(
                      metric,
                      value
                    )}
                    description={`${
                      evaluatedCount ?? 0
                    } of ${
                      evaluation.trace_count
                    } traces evaluated`}
                  />
                );
              })}
            </div>
          </Panel>

          <Panel
            title="Metric evidence coverage"
            description="Coverage indicates how much of the imported run contributed usable evidence."
          >
            <div className="overflow-x-auto">
              <table className="studio-table">
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>Value</th>
                    <th>Evidence coverage</th>
                  </tr>
                </thead>

                <tbody>
                  {METRIC_NAMES.map((metric) => {
                    const aggregate =
                      evaluation.summary[metric];

                    const isFaithfulness =
                      metric === "faithfulness_score";

                    const mean = isFaithfulness
                      ? evaluation.faithfulness_summary
                          .diagnostic_mean
                      : aggregate?.mean;

                    const coverage = isFaithfulness
                      ? evaluation.faithfulness_summary
                          .diagnostic_coverage
                      : aggregate?.total_count
                        ? aggregate.evaluated_count /
                          aggregate.total_count
                        : null;

                    return (
                      <tr key={metric}>
                        <td className="max-w-md">
                          <p className="font-medium">
                            {METRIC_LABELS[metric]}
                          </p>

                          <p className="mt-1 text-xs leading-5 text-slate-500">
                            {METRIC_DESCRIPTIONS[metric]}
                          </p>
                        </td>

                        <td className="whitespace-nowrap">
                          {formatMetric(
                            metric,
                            mean
                          )}
                        </td>

                        <td className="min-w-36">
                          <CoverageBar
                            value={coverage}
                          />
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Panel>

          <Panel
            title="Faithfulness reliability"
            description="Raw AI judgments are separated from scores considered usable for diagnosis."
          >
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <MetricCard
                label="Raw mean"
                value={formatPercentage(
                  evaluation.faithfulness_summary
                    .raw_mean
                )}
              />

              <MetricCard
                label="Diagnostic mean"
                value={formatPercentage(
                  evaluation.faithfulness_summary
                    .diagnostic_mean
                )}
              />

              <MetricCard
                label="Excluded scores"
                value={
                  evaluation.faithfulness_summary
                    .excluded_score_count
                }
              />

              <MetricCard
                label="Requires review"
                value={
                  evaluation.faithfulness_summary
                    .requires_review_count
                }
              />
            </div>

            <div className="mt-4 space-y-2">
              {evaluation.faithfulness_summary
                .limitations.map((limitation, index) => (
                  <p
                    key={index}
                    className="text-xs leading-5 text-slate-500"
                  >
                    {limitation}
                  </p>
                ))}
            </div>
          </Panel>

          <Panel
            title="Question-level results"
            description="Inspect the individual traces contributing to aggregate metrics."
          >
            <div className="overflow-x-auto">
              <table className="studio-table">
                <thead>
                  <tr>
                    <th>Question</th>
                    <th>Recall</th>
                    <th>Citation</th>
                    <th>Faithfulness</th>
                    <th>Diagnosis</th>
                    <th>Inspect</th>
                  </tr>
                </thead>

                <tbody>
                  {evaluation.results.map(
                    (result) => (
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
                            result.metrics.recall_at_k
                          )}
                        </td>

                        <td>
                          {formatPercentage(
                            result.metrics
                              .citation_validity
                          )}
                        </td>

                        <td>
                          {formatPercentage(
                            result
                              .faithfulness_reliability
                              ?.diagnostic_score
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
                          ) : (
                            "Not evaluated"
                          )}
                        </td>

                        <td>
                          <Link
                            href={`/trace-inspector?trace=${result.trace_id}`}
                            className="font-medium text-indigo-600"
                          >
                            Inspect
                          </Link>
                        </td>
                      </tr>
                    )
                  )}
                </tbody>
              </table>
            </div>
          </Panel>

          <Panel title="Continue your analysis">
            <div className="flex flex-wrap gap-3">
              <Link
                href="/trace-inspector"
                className="studio-button-secondary"
              >
                Trace inspector
                <ArrowRight size={15} />
              </Link>

              <Link
                href="/failures"
                className="studio-button-secondary"
              >
                Failure intelligence
                <ArrowRight size={15} />
              </Link>

              <Link
                href="/advisor"
                className="studio-button-secondary"
              >
                Improvement advisor
                <ArrowRight size={15} />
              </Link>
            </div>
          </Panel>
        </>
      )}
    </div>
  );
}

export default function EvaluationStudioPage() {
  return (
    <Suspense
      fallback={
        <LoadingState message="Preparing evaluation studio..." />
      }
    >
      <EvaluationStudioContent />
    </Suspense>
  );
}