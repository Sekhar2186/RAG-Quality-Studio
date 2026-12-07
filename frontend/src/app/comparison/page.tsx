"use client";

import {
  useEffect,
  useState,
  type FormEvent,
} from "react";

import Link from "next/link";

import {
  api,
  externalApi,
  type Project,
} from "@/lib/api";

import type {
  ExternalRun,
  ExternalComparisonRequest,
} from "@/types/external-rag";

import {
  useAssessments,
} from "@/context/AssessmentContext";
import { useToast } from "@/context/ToastContext";

import RunSelector from "@/components/ui/RunSelector";

import {
  PageHeader,
  Panel,
  MetricCard,
  StatusBadge,
  LoadingState,
  ErrorState,
  CoverageBar,
} from "@/components/ui/StudioUI";

import {
  asRecord,
  display,
  percentage,
  label,
  errorMessage,
  EvidenceDetails,
  EvidenceList,
  downloadJSON,
} from "@/components/ui/AssessmentUI";

export default function ComparisonPage() {
  const { comparison, setComparison } =
    useAssessments();
  const toast = useToast();

  const [projects, setProjects] =
    useState<Project[]>([]);

  const [runs, setRuns] =
    useState<ExternalRun[]>([]);

  const [projectId, setProjectId] = useState("");
  const [baselineId, setBaselineId] = useState("");
  const [optimizedId, setOptimizedId] = useState("");

  const [k, setK] = useState(3);
  const [semantic, setSemantic] = useState(true);
  const [faithfulness, setFaithfulness] =
    useState(true);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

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
      .catch((err: unknown) => {
        if (active) setError(errorMessage(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  async function execute(event: FormEvent) {
    event.preventDefault();

    if (!baselineId || !optimizedId) {
      setError("Select both external runs.");
      return;
    }

    if (baselineId === optimizedId) {
      setError("Select two different runs.");
      return;
    }

    const baseline = runs.find(
      (run) => run.id === Number(baselineId)
    );

    const optimized = runs.find(
      (run) => run.id === Number(optimizedId)
    );

    if (
      !baseline ||
      !optimized ||
      baseline.project_id !== optimized.project_id
    ) {
      setError("Both runs must belong to the same project.");
      return;
    }

    const request: ExternalComparisonRequest = {
      baseline_run_id: Number(baselineId),
      optimized_run_id: Number(optimizedId),
      k,
      include_semantic: semantic,
      include_faithfulness: faithfulness,
    };

    setError("");
    setBusy(true);

    try {
      const response =
        await externalApi.compareRuns(request);

      setComparison(response);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  const selectedBaseline = runs.find(
    (run) => run.id === Number(baselineId)
  );

  const optimizedRuns = runs.filter(
    (run) =>
      run.id !== Number(baselineId) &&
      (!selectedBaseline ||
        run.project_id === selectedBaseline.project_id) &&
      (!projectId ||
        run.project_id === Number(projectId))
  );

  const metricSummary = asRecord(
    comparison?.metric_comparison.summary.metrics
  );

  const verdict = comparison?.optimization_verdict;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Version comparison"
        description="Compare baseline and optimized RAG versions using matched questions and compatible evaluation evidence."
      />

      {error && <ErrorState message={error} />}

      {loading ? (
        <LoadingState message="Loading external runs..." />
      ) : (
        <Panel title="Comparison configuration">
          <form
            onSubmit={execute}
            className="space-y-5"
          >
            <fieldset
              disabled={busy}
              className="space-y-4"
            >
              <RunSelector
                projects={projects}
                runs={runs}
                projectId={projectId}
                runId={baselineId}
                label="Baseline run"
                onProjectChange={(value) => {
                  setProjectId(value);
                  setOptimizedId("");
                }}
                onRunChange={(value) => {
                  setBaselineId(value);
                  setOptimizedId("");
                }}
              />

              <label className="block">
                <span className="studio-label">
                  Optimized run
                </span>

                <select
                  required
                  value={optimizedId}
                  className="studio-input"
                  onChange={(event) =>
                    setOptimizedId(event.target.value)
                  }
                >
                  <option value="">
                    Select optimized run
                  </option>

                  {optimizedRuns.map((run) => (
                    <option
                      key={run.id}
                      value={run.id}
                    >
                      #{run.id} — {run.source_name}
                    </option>
                  ))}
                </select>
              </label>

              <label className="block max-w-xs">
                <span className="studio-label">
                  Retrieval Top-K
                </span>

                <input
                  type="number"
                  required
                  min={1}
                  max={100}
                  value={k}
                  className="studio-input"
                  onChange={(event) =>
                    setK(Number(event.target.value))
                  }
                />
              </label>

              <label className="flex items-center gap-3 text-sm">
                <input
                  type="checkbox"
                  checked={semantic}
                  onChange={(event) =>
                    setSemantic(event.target.checked)
                  }
                />
                Include semantic similarity
              </label>

              <label className="flex items-center gap-3 text-sm">
                <input
                  type="checkbox"
                  checked={faithfulness}
                  onChange={(event) =>
                    setFaithfulness(event.target.checked)
                  }
                />
                Include faithfulness evaluation
              </label>
            </fieldset>

            <button
              type="submit"
              disabled={busy || !baselineId || !optimizedId}
              className="studio-button-primary"
            >
              {busy
                ? "Comparing versions..."
                : "Execute comparison"}
            </button>
          </form>
        </Panel>
      )}

      {busy && (
        <LoadingState
          message="Evaluating both RAG versions"
          description="The local evaluator is processing both runs. This may take several minutes for larger benchmarks."
        />
      )}

      {comparison && verdict && (() => {
        const regressions = Object.entries(metricSummary)
          .map(([metric, raw]) => {
            const data = asRecord(raw);
            const baseline =
              data.baseline_mean ?? data.baseline_value;
            const optimized =
              data.optimized_mean ?? data.optimized_value;
            if (
              metric === "generation_time_seconds" ||
              typeof baseline !== "number" ||
              typeof optimized !== "number"
            ) {
              return null;
            }
            const delta = optimized - baseline;
            if (delta < -0.05) {
              return { metric, baseline, optimized, delta };
            }
            return null;
          })
          .filter((item): item is NonNullable<typeof item> => item !== null);

        async function copyComparisonMarkdown() {
          if (!comparison || !verdict) return;
          const lines = [
            `# Version Comparison: Baseline #${comparison.baseline_run_id} → Optimized #${comparison.optimized_run_id}`,
            `- **Verdict:** ${verdict.verdict}`,
            `- **Matched pairs:** ${comparison.matching.matched_count}`,
            `- **Explanation:** ${verdict.explanation}`,
            "",
            ...(regressions.length > 0
              ? [
                  "## Regression Alerts (>5% drop)",
                  ...regressions.map(
                    (r) =>
                      `- **${label(r.metric)}:** ${percentage(r.baseline)} → ${percentage(r.optimized)} (${percentage(r.delta)})`
                  ),
                  "",
                ]
              : []),
            "## Metric Comparison",
            ...Object.entries(metricSummary).map(([m, raw]) => {
              const data = asRecord(raw);
              const b = data.baseline_mean ?? data.baseline_value;
              const o = data.optimized_mean ?? data.optimized_value;
              return `- **${label(m)}:** ${typeof b === "number" ? b.toFixed(3) : "-"} → ${typeof o === "number" ? o.toFixed(3) : "-"}`;
            }),
          ];
          try {
            await navigator.clipboard.writeText(lines.join("\n"));
            toast.success("Comparison summary copied as Markdown.");
          } catch {
            toast.error("Unable to copy to clipboard.");
          }
        }

        return (
        <>
          {regressions.length > 0 && (
            <div
              role="alert"
              className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900"
            >
              <p className="font-semibold">
                Regression Alert: {regressions.length}{" "}
                {regressions.length === 1 ? "metric" : "metrics"} dropped by
                more than 5%
              </p>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-amber-800">
                {regressions.map((r) => (
                  <li key={r.metric}>
                    <span className="font-medium">{label(r.metric)}</span>:{" "}
                    {percentage(r.baseline)} → {percentage(r.optimized)} (
                    {percentage(r.delta)})
                  </li>
                ))}
              </ul>
            </div>
          )}
          <Panel
            title="Optimization verdict"
            description={`Baseline #${comparison.baseline_run_id} → Optimized #${comparison.optimized_run_id}`}
          >
            <div className="space-y-4">
              <StatusBadge status={verdict.verdict} />

              <p className="text-sm leading-6 text-slate-700">
                {verdict.explanation}
              </p>

              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                <MetricCard
                  label="Matched pairs"
                  value={display(
                    comparison.matching.matched_count
                  )}
                />

                <MetricCard
                  label="Baseline matching coverage"
                  value={percentage(
                    comparison.matching
                      .baseline_matching_coverage
                  )}
                />

                <MetricCard
                  label="Optimized matching coverage"
                  value={percentage(
                    comparison.matching
                      .optimized_matching_coverage
                  )}
                />

                <MetricCard
                  label="Assessment duration"
                  value={`${comparison.comparison_execution_seconds.toFixed(1)} s`}
                />
              </div>

              <h3 className="font-medium">
                Blocking reasons
              </h3>
              <EvidenceList
                values={verdict.blocking_reasons}
              />

              <h3 className="font-medium">Warnings</h3>
              <EvidenceList values={verdict.warnings} />

              <h3 className="font-medium">
                Recommended next actions
              </h3>
              <EvidenceList values={verdict.next_actions} />
            </div>
          </Panel>

          <Panel title="Paired metric comparison">
            <div className="space-y-5">
              {Object.entries(metricSummary).map(
                ([metric, raw]) => {
                  const data = asRecord(raw);

                  const baseline =
                    data.baseline_mean ??
                    data.baseline_value;

                  const optimized =
                    data.optimized_mean ??
                    data.optimized_value;

                  const latency =
                    metric === "generation_time_seconds";

                  const format = (value: unknown) =>
                    latency
                      ? typeof value === "number"
                        ? `${value.toFixed(3)} s`
                        : "Not evaluated"
                      : percentage(value);

                  return (
                    <article
                      key={metric}
                      className="space-y-3 rounded-lg border border-slate-200 p-4"
                    >
                      <div className="flex justify-between gap-3">
                        <h3 className="font-medium">
                          {label(metric)}
                        </h3>

                        <StatusBadge
                          status={String(
                            data.direction ??
                              data.status ??
                              "unavailable"
                          )}
                        />
                      </div>

                      <div className="grid gap-3 md:grid-cols-2">
                        {[
                          {
                            title: "Baseline",
                            value: baseline,
                            color: "bg-slate-400",
                          },
                          {
                            title: "Optimized",
                            value: optimized,
                            color: "bg-slate-900",
                          },
                        ].map((item) => (
                          <div key={item.title}>
                            <div className="mb-2 flex justify-between text-sm">
                              <span>{item.title}</span>
                              <strong>
                                {format(item.value)}
                              </strong>
                            </div>

                            {!latency &&
                              typeof item.value === "number" && (
                                <div className="h-3 overflow-hidden rounded-full bg-slate-100">
                                  <div
                                    className={`h-full rounded-full ${item.color}`}
                                    style={{
                                      width: `${
                                        Math.max(
                                          0,
                                          Math.min(1, item.value)
                                        ) * 100
                                      }%`,
                                    }}
                                  />
                                </div>
                              )}
                          </div>
                        ))}
                      </div>

                      <div className="grid gap-3 text-sm md:grid-cols-2">
                        <p>
                          Absolute change:{" "}
                          {display(data.absolute_change)}
                        </p>

                        <p>
                          Comparable pairs:{" "}
                          {display(
                            data.comparable_count ??
                              data.comparable_pair_count
                          )}
                        </p>
                      </div>

                      {typeof data.coverage === "number" && (
                        <CoverageBar value={data.coverage} />
                      )}

                      <EvidenceDetails
                        title="Metric comparison evidence"
                        data={data}
                      />
                    </article>
                  );
                }
              )}
            </div>
          </Panel>

          <Panel title="Failure resolution">
            <EvidenceDetails
              title="Failure resolution summary"
              data={comparison.failure_resolution.summary}
            />

            <div className="mt-4 space-y-3">
              {comparison.failure_resolution.pairs.map(
                (pair, index) => (
                  <div
                    key={index}
                    className="rounded-lg border border-slate-200 p-4"
                  >
                    <h3 className="font-medium">
                      {display(pair.question)}
                    </h3>

                    <div className="mt-3 flex flex-wrap gap-4 text-sm">
                      <span>
                        Resolved:{" "}
                        {display(pair.resolved_count)}
                      </span>

                      <span>
                        Persistent:{" "}
                        {display(pair.persistent_count)}
                      </span>

                      <span>
                        Newly introduced:{" "}
                        {display(pair.newly_introduced_count)}
                      </span>
                    </div>

                    <div className="mt-3">
                      <EvidenceDetails
                        title="Failure transitions"
                        data={pair}
                      />
                    </div>
                  </div>
                )
              )}
            </div>
          </Panel>

          <Panel title="Recommendation validation">
            <EvidenceDetails
              title="Validation targets and outcomes"
              data={comparison.recommendation_validation}
            />
          </Panel>

          <Panel title="Comparison integrity">
            <div className="space-y-3">
              <EvidenceDetails
                title="Trace matching"
                data={comparison.matching}
              />

              <EvidenceDetails
                title="Metric eligibility"
                data={comparison.eligibility}
              />

              <EvidenceDetails
                title="Evaluation configuration"
                data={comparison.configuration}
              />

              <EvidenceDetails
                title="Configuration compatibility"
                data={comparison.configuration_compatibility}
              />

              <EvidenceList
                values={comparison.limitations}
              />
            </div>
          </Panel>

          <Panel title="Next steps">
            <div className="flex flex-wrap gap-3">
              <button
                className="studio-button-secondary"
                onClick={() =>
                  downloadJSON(
                    `comparison-${comparison.baseline_run_id}-${comparison.optimized_run_id}.json`,
                    comparison
                  )
                }
              >
                Export comparison
              </button>

              <button
                type="button"
                className="studio-button-secondary"
                onClick={() => void copyComparisonMarkdown()}
              >
                Copy Markdown summary
              </button>

              <Link
                href="/readiness"
                className="studio-button-primary"
              >
                Assess deployment readiness →
              </Link>
            </div>
          </Panel>
        </>
        );
      })()}
    </div>
  );
}