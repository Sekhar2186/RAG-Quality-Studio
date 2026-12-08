"use client";

import {
  useEffect,
  useState,
  type FormEvent,
} from "react";

import {
  api,
  externalApi,
  type Project,
} from "@/lib/api";

import type {
  ExternalRun,
  MetricName,
} from "@/types/external-rag";

import type {
  ReadinessPolicy,
  ReadinessRequest,
  RiskProfile,
} from "@/types/readiness";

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
  CoverageBar,
  ErrorState,
  LoadingState,
} from "@/components/ui/StudioUI";

import {
  label,
  percentage,
  errorMessage,
  EvidenceDetails,
  EvidenceList,
  downloadJSON,
} from "@/components/ui/AssessmentUI";

const defaultPolicy: ReadinessPolicy = {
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

const availableMetrics: MetricName[] = [
  "precision_at_k",
  "recall_at_k",
  "reciprocal_rank",
  "exact_match",
  "citation_validity",
  "semantic_similarity",
  "faithfulness_score",
  "generation_time_seconds",
];

export default function ReadinessPage() {
  const { readiness, setReadiness } =
    useAssessments();

  const toast = useToast();
  const [projects, setProjects] =
    useState<Project[]>([]);

  const [runs, setRuns] =
    useState<ExternalRun[]>([]);

  const [projectId, setProjectId] = useState("");
  const [runId, setRunId] = useState("");

  const [policy, setPolicy] =
    useState<ReadinessPolicy>(
      structuredClone(defaultPolicy)
    );

  const [k, setK] = useState(3);
  const [semantic, setSemantic] = useState(true);
  const [faithfulness, setFaithfulness] =
    useState(true);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [customProfiles, setCustomProfiles] = useState<
    ReadinessPolicy[]
  >(() => {
    if (typeof window === "undefined") return [];
    try {
      const raw = window.localStorage.getItem(
        "rag_readiness_profiles"
      );
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed)) {
          return parsed;
        }
      }
    } catch {
      // Ignore malformed localStorage
    }
    return [];
  });

  function saveCustomProfile() {
    const next = [
      ...customProfiles.filter(
        (p) => p.policy_name !== policy.policy_name
      ),
      structuredClone(policy),
    ];
    setCustomProfiles(next);
    try {
      window.localStorage.setItem(
        "rag_readiness_profiles",
        JSON.stringify(next)
      );
    } catch {
      // Ignore quota errors
    }
    toast.success(`Saved profile "${policy.policy_name}"`);
  }

  async function copyReadinessMarkdown() {
    if (!readiness) return;
    const lines = [
      `# Deployment Readiness: ${readiness.policy.policy_name}`,
      `- **Run ID:** ${readiness.run_id}`,
      `- **Verdict:** ${readiness.verdict.readiness_verdict.toUpperCase()}`,
      `- **Production Safety Certified:** ${readiness.verdict.production_safety_certified ? "Yes" : "No"}`,
      `- **Summary:** ${readiness.verdict.explanation}`,
      "",
      "## Quality Gates",
      ...readiness.quality_gates.gates.map(
        (gate) =>
          `- **${label(gate.metric)}:** ${percentage(gate.actual_mean)} (threshold ${percentage(gate.threshold)}) — ${gate.status.toUpperCase()}`
      ),
    ];
    try {
      await navigator.clipboard.writeText(lines.join("\n"));
      toast.success("Readiness summary copied as Markdown.");
    } catch {
      toast.error("Unable to copy to clipboard.");
    }
  }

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

  function updatePolicy<K extends keyof ReadinessPolicy>(
    key: K,
    value: ReadinessPolicy[K]
  ) {
    setPolicy((current) => ({
      ...current,
      [key]: value,
    }));
  }

  async function execute(event: FormEvent) {
    event.preventDefault();

    if (!runId) {
      setError("Select an external run.");
      return;
    }

    if (
      !policy.metric_requirements.some(
        (requirement) => requirement.mandatory
      )
    ) {
      setError("At least one metric must be mandatory.");
      return;
    }

    const request: ReadinessRequest = {
      k,
      include_semantic: semantic,
      include_faithfulness: faithfulness,
      policy,
    };

    setBusy(true);
    setError("");

    try {
      const response =
        await externalApi.assessReadiness(
          Number(runId),
          request
        );

      setReadiness(response);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  const numericFields = [
    {
      key: "minimum_trace_count",
      title: "Minimum traces",
      min: 1,
      max: 1000,
      step: 1,
    },
    {
      key: "minimum_unique_questions",
      title: "Minimum unique questions",
      min: 1,
      max: 1000,
      step: 1,
    },
    {
      key: "minimum_diagnosis_coverage",
      title: "Minimum diagnosis coverage",
      min: 0.01,
      max: 1,
      step: 0.01,
    },
    {
      key: "minimum_critical_failure_coverage",
      title: "Minimum critical failure coverage",
      min: 0.01,
      max: 1,
      step: 0.01,
    },
    {
      key: "maximum_critical_failure_rate",
      title: "Maximum critical failure rate",
      min: 0,
      max: 1,
      step: 0.01,
    },
    {
      key: "maximum_evaluator_review_rate",
      title: "Maximum evaluator review rate",
      min: 0,
      max: 1,
      step: 0.01,
    },
    {
      key: "maximum_execution_error_rate",
      title: "Maximum execution error rate",
      min: 0,
      max: 1,
      step: 0.01,
    },
  ] as const;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Deployment readiness"
        description="Assess RAG quality against explicit acceptance policies, evidence requirements and critical failure constraints."
      />

      <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
        Readiness is a policy-specific assessment,
        not production safety certification or
        authorization to deploy.
      </div>

      {error && <ErrorState message={error} />}

      {loading ? (
        <LoadingState message="Loading assessment sources..." />
      ) : (
        <Panel title="Readiness policy configuration">
          <form
            onSubmit={execute}
            className="space-y-6"
          >
            <fieldset
              disabled={busy}
              className="space-y-5"
            >
              <RunSelector
                projects={projects}
                runs={runs}
                projectId={projectId}
                runId={runId}
                onProjectChange={setProjectId}
                onRunChange={setRunId}
              />

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  className="studio-button-secondary"
                  onClick={() => {
                    setPolicy(structuredClone(defaultPolicy));
                    toast.info("Loaded Strict Production profile.");
                  }}
                >
                  Strict Production
                </button>

                <button
                  type="button"
                  className="studio-button-secondary"
                  onClick={() => {
                    setPolicy({
                      ...structuredClone(defaultPolicy),
                      policy_name: "Internal Prototype Policy",
                      minimum_trace_count: 10,
                      minimum_unique_questions: 10,
                      maximum_critical_failure_rate: 0.1,
                      require_human_review: false,
                      metric_requirements:
                        defaultPolicy.metric_requirements.map(
                          (m) => ({
                            ...m,
                            threshold: Math.max(0.65, m.threshold - 0.15),
                          })
                        ),
                    });
                    toast.info("Loaded Internal Prototype profile.");
                  }}
                >
                  Internal Prototype
                </button>

                <button
                  type="button"
                  className="studio-button-secondary"
                  onClick={() => {
                    setPolicy({
                      ...structuredClone(defaultPolicy),
                      policy_name: "Fast Experiment Policy",
                      minimum_trace_count: 6,
                      minimum_unique_questions: 6,
                      minimum_diagnosis_coverage: 0.7,
                      maximum_critical_failure_rate: 0.2,
                      require_human_review: false,
                    });
                    toast.info("Loaded Fast Experiment profile.");
                  }}
                >
                  Fast Experiment
                </button>

                {customProfiles.map((saved) => (
                  <button
                    key={saved.policy_name}
                    type="button"
                    className="studio-button-secondary"
                    onClick={() => {
                      setPolicy(structuredClone(saved));
                      toast.info(`Loaded "${saved.policy_name}"`);
                    }}
                  >
                    {saved.policy_name}
                  </button>
                ))}

                <button
                  type="button"
                  className="studio-button-secondary"
                  onClick={saveCustomProfile}
                >
                  Save as profile
                </button>
              </div>

              <div className="grid gap-4 md:grid-cols-2">
                <label>
                  <span className="studio-label">
                    Policy name
                  </span>

                  <input
                    required
                    maxLength={120}
                    className="studio-input"
                    value={policy.policy_name}
                    onChange={(event) =>
                      updatePolicy(
                        "policy_name",
                        event.target.value
                      )
                    }
                  />
                </label>

                <label>
                  <span className="studio-label">
                    Risk profile
                  </span>

                  <select
                    className="studio-input"
                    value={policy.risk_profile}
                    onChange={(event) => {
                      const profile =
                        event.target.value as RiskProfile;

                      setPolicy((current) => ({
                        ...current,
                        risk_profile: profile,
                        ...(profile === "high_stakes"
                          ? {
                              require_human_review: true,
                              maximum_critical_failure_rate: 0,
                            }
                          : {}),
                      }));
                    }}
                  >
                    <option value="general">General</option>
                    <option value="elevated">Elevated</option>
                    <option value="high_stakes">
                      High stakes
                    </option>
                  </select>
                </label>
              </div>

              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {numericFields.map((field) => (
                  <label key={field.key}>
                    <span className="studio-label">
                      {field.title}
                    </span>

                    <input
                      required
                      type="number"
                      min={field.min}
                      max={field.max}
                      step={field.step}
                      disabled={
                        policy.risk_profile ===
                          "high_stakes" &&
                        field.key ===
                          "maximum_critical_failure_rate"
                      }
                      className="studio-input"
                      value={policy[field.key]}
                      onChange={(event) =>
                        updatePolicy(
                          field.key,
                          Number(event.target.value)
                        )
                      }
                    />
                  </label>
                ))}
              </div>

              <p className="text-xs text-slate-500">
                Rates and coverage use values between
                0 and 1. For example, 0.9 means 90%.
              </p>

              <label className="flex items-center gap-3 text-sm">
                <input
                  type="checkbox"
                  checked={policy.require_human_review}
                  disabled={
                    policy.risk_profile === "high_stakes"
                  }
                  onChange={(event) =>
                    updatePolicy(
                      "require_human_review",
                      event.target.checked
                    )
                  }
                />
                Require independent human review
              </label>

              <div>
                <h3 className="mb-3 font-semibold">
                  Metric quality requirements
                </h3>

                <div className="space-y-3">
                  {policy.metric_requirements.map(
                    (requirement, index) => (
                      <div
                        key={index}
                        className="grid items-end gap-3 rounded-lg border border-slate-200 p-4 md:grid-cols-5"
                      >
                        <label>
                          <span className="studio-label">
                            Metric
                          </span>

                          <select
                            className="studio-input"
                            value={requirement.metric}
                            onChange={(event) =>
                              updatePolicy(
                                "metric_requirements",
                                policy.metric_requirements.map(
                                  (item, i) =>
                                    i === index
                                      ? {
                                          ...item,
                                          metric:
                                            event.target
                                              .value as MetricName,
                                        }
                                      : item
                                )
                              )
                            }
                          >
                            {availableMetrics.map(
                              (metric) => (
                                <option
                                  key={metric}
                                  value={metric}
                                  disabled={
                                    policy.metric_requirements.some(
                                      (item, i) =>
                                        i !== index &&
                                        item.metric === metric
                                    )
                                  }
                                >
                                  {label(metric)}
                                </option>
                              )
                            )}
                          </select>
                        </label>

                        <label>
                          <span className="studio-label">
                            Threshold
                          </span>

                          <input
                            type="number"
                            required
                            min={0}
                            max={
                              requirement.metric ===
                              "generation_time_seconds"
                                ? undefined
                                : 1
                            }
                            step={0.01}
                            className="studio-input"
                            value={requirement.threshold}
                            onChange={(event) =>
                              updatePolicy(
                                "metric_requirements",
                                policy.metric_requirements.map(
                                  (item, i) =>
                                    i === index
                                      ? {
                                          ...item,
                                          threshold: Number(
                                            event.target.value
                                          ),
                                        }
                                      : item
                                )
                              )
                            }
                          />
                        </label>

                        <label>
                          <span className="studio-label">
                            Minimum coverage
                          </span>

                          <input
                            type="number"
                            required
                            min={0.01}
                            max={1}
                            step={0.01}
                            className="studio-input"
                            value={
                              requirement.minimum_coverage
                            }
                            onChange={(event) =>
                              updatePolicy(
                                "metric_requirements",
                                policy.metric_requirements.map(
                                  (item, i) =>
                                    i === index
                                      ? {
                                          ...item,
                                          minimum_coverage:
                                            Number(
                                              event.target.value
                                            ),
                                        }
                                      : item
                                )
                              )
                            }
                          />
                        </label>

                        <label className="flex items-center gap-2 py-3 text-sm">
                          <input
                            type="checkbox"
                            checked={requirement.mandatory}
                            onChange={(event) =>
                              updatePolicy(
                                "metric_requirements",
                                policy.metric_requirements.map(
                                  (item, i) =>
                                    i === index
                                      ? {
                                          ...item,
                                          mandatory:
                                            event.target.checked,
                                        }
                                      : item
                                )
                              )
                            }
                          />
                          Mandatory
                        </label>

                        <button
                          type="button"
                          disabled={
                            policy.metric_requirements.length <=
                            1
                          }
                          className="studio-button-secondary"
                          onClick={() =>
                            updatePolicy(
                              "metric_requirements",
                              policy.metric_requirements.filter(
                                (_, i) => i !== index
                              )
                            )
                          }
                        >
                          Remove
                        </button>
                      </div>
                    )
                  )}
                </div>

                <button
                  type="button"
                  className="studio-button-secondary mt-3"
                  disabled={
                    policy.metric_requirements.length >= 8
                  }
                  onClick={() => {
                    const metric = availableMetrics.find(
                      (name) =>
                        !policy.metric_requirements.some(
                          (item) => item.metric === name
                        )
                    );

                    if (!metric) return;

                    updatePolicy("metric_requirements", [
                      ...policy.metric_requirements,
                      {
                        metric,
                        threshold:
                          metric ===
                          "generation_time_seconds"
                            ? 2
                            : 0.9,
                        minimum_coverage: 0.9,
                        mandatory: true,
                      },
                    ]);
                  }}
                >
                  Add metric requirement
                </button>
              </div>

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
              disabled={busy || !runId}
              className="studio-button-primary"
            >
              {busy
                ? "Assessing readiness..."
                : "Execute readiness assessment"}
            </button>
          </form>
        </Panel>
      )}

      {busy && (
        <LoadingState
          message="Assessing deployment readiness"
          description="Evaluating quality gates, evidence coverage and critical failure risks."
        />
      )}

      {readiness && (
        <>
          <Panel
            title="Readiness verdict"
            description={`${readiness.source_name} · Run #${readiness.run_id} · ${readiness.policy.policy_name}`}
          >
            <div className="space-y-4">
              <StatusBadge
                status={
                  readiness.verdict.readiness_verdict
                }
              />

              <p className="text-sm leading-6 text-slate-700">
                {readiness.verdict.explanation}
              </p>

              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                <MetricCard
                  label="Quality gates passed"
                  value={`${readiness.quality_gates.passed_gate_count}/${readiness.quality_gates.gate_count}`}
                />

                <MetricCard
                  label="Critical failure rate"
                  value={percentage(
                    readiness.risk_assessment
                      .critical_failure_rate
                  )}
                />

                <MetricCard
                  label="Benchmark evidence"
                  value={`${readiness.trace_count}/${readiness.policy.minimum_trace_count}`}
                />

                <MetricCard
                  label="Critical failure coverage"
                  value={percentage(
                    readiness.risk_assessment
                      .critical_failure_coverage
                  )}
                />
              </div>
            </div>
          </Panel>

          <Panel title="Quality gates">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    {[
                      "Metric",
                      "Actual",
                      "Threshold",
                      "Coverage",
                      "Status",
                    ].map((name) => (
                      <th key={name} className="p-3">
                        {name}
                      </th>
                    ))}
                  </tr>
                </thead>

                <tbody>
                  {readiness.quality_gates.gates.map(
                    (gate) => {
                      const format = (
                        value: number | null
                      ) =>
                        gate.metric ===
                        "generation_time_seconds"
                          ? value === null
                            ? "Unavailable"
                            : `${value.toFixed(3)} s`
                          : percentage(value);

                      return (
                        <tr
                          key={gate.metric}
                          className="border-b border-slate-100"
                        >
                          <td className="p-3">
                            {label(gate.metric)}
                            <p className="text-xs text-slate-400">
                              {gate.mandatory
                                ? "Mandatory"
                                : "Optional"}
                            </p>
                          </td>

                          <td className="p-3">
                            {format(gate.actual_mean)}
                          </td>

                          <td className="p-3">
                            {format(gate.threshold)}
                          </td>

                          <td className="min-w-36 p-3">
                            <CoverageBar
                              value={gate.coverage}
                            />
                          </td>

                          <td className="p-3">
                            <StatusBadge
                              status={gate.status}
                            />
                          </td>
                        </tr>
                      );
                    }
                  )}
                </tbody>
              </table>
            </div>
          </Panel>

          <Panel title="Evidence sufficiency">
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              <MetricCard
                label="Additional traces required"
                value={
                  readiness.evidence_sufficiency
                    .additional_traces_required
                }
              />

              <MetricCard
                label="Additional unique questions"
                value={
                  readiness.evidence_sufficiency
                    .additional_unique_questions_required
                }
              />

              <MetricCard
                label="Diagnosis coverage"
                value={percentage(
                  readiness.evidence_sufficiency
                    .diagnosis_coverage
                )}
              />
            </div>

            <div className="mt-4">
              <EvidenceList
                values={
                  readiness.evidence_sufficiency
                    .blocking_reasons
                }
              />
            </div>
          </Panel>

          <Panel title="Risk assessment">
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <MetricCard
                label="Critical failure traces"
                value={
                  readiness.risk_assessment
                    .critical_failure_trace_count
                }
              />

              <MetricCard
                label="Evaluator review traces"
                value={
                  readiness.risk_assessment
                    .evaluator_review_trace_count
                }
              />

              <MetricCard
                label="Execution error traces"
                value={
                  readiness.risk_assessment
                    .execution_error_trace_count
                }
              />

              <MetricCard
                label="Unassessed traces"
                value={
                  readiness.risk_assessment
                    .unassessed_trace_count
                }
              />
            </div>

            <div className="mt-5 space-y-3">
              {readiness.risk_assessment.trace_assessments.map(
                (trace) => (
                  <article
                    key={trace.trace_id}
                    className="rounded-lg border border-slate-200 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <h3 className="text-sm font-medium">
                        #{trace.trace_id} — {trace.question}
                      </h3>

                      <StatusBadge
                        status={trace.severity}
                      />
                    </div>

                    <div className="mt-3">
                      <EvidenceDetails
                        title="Risk evidence"
                        data={trace}
                      />
                    </div>
                  </article>
                )
              )}
            </div>
          </Panel>

          <Panel title="Blocking reasons and conditions">
            <div className="space-y-4">
              <h3 className="font-medium">
                Quality and risk blockers
              </h3>

              <EvidenceList
                values={
                  readiness.verdict.blocking_reasons
                }
              />

              <h3 className="font-medium">
                Evidence blockers
              </h3>

              <EvidenceList
                values={
                  readiness.verdict
                    .evidence_blocking_reasons
                }
              />

              <h3 className="font-medium">
                Remaining conditions
              </h3>

              <EvidenceList
                values={
                  readiness.verdict.remaining_conditions
                }
              />

              <h3 className="font-medium">
                Recommended actions
              </h3>

              <EvidenceList
                values={
                  readiness.verdict.recommended_actions
                }
              />
            </div>
          </Panel>

          <Panel title="Assessment limitations">
            <EvidenceList
              values={readiness.verdict.limitations}
            />

            <div className="mt-4 space-y-2 text-sm">
              <p>
                Human review verified:{" "}
                {readiness.verdict.human_review_verified
                  ? "Yes"
                  : "No"}
              </p>

              <p>
                Deployment authorized:{" "}
                {readiness.verdict.deployment_authorized
                  ? "Yes"
                  : "No"}
              </p>

              <p>
                Production safety certified:{" "}
                {readiness.verdict.production_safety_certified
                  ? "Yes"
                  : "No"}
              </p>
            </div>
          </Panel>

          <Panel title="Export readiness assessment">
            <div className="flex flex-wrap gap-3">
              <button
                className="studio-button-primary"
                onClick={() =>
                  downloadJSON(
                    `readiness-run-${readiness.run_id}.json`,
                    readiness
                  )
                }
              >
                Download assessment JSON
              </button>

              <button
                type="button"
                className="studio-button-secondary"
                onClick={() => void copyReadinessMarkdown()}
              >
                Copy Markdown summary
              </button>
            </div>

            <div className="mt-4">
              <EvidenceDetails
                title="Complete readiness evidence"
                data={readiness}
              />
            </div>
          </Panel>
        </>
      )}
    </div>
  );
}