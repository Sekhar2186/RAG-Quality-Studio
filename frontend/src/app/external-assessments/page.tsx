
"use client";

import {
  useEffect,
  useRef,
  useState,
} from "react";

import type { FormEvent } from "react";

import Link from "next/link";

import {
  Play,
  Loader2,
  RefreshCw,
  ArrowRight,
  AlertTriangle,
  ClipboardCheck,
  FileText,
  Network,
} from "lucide-react";

import {
  api,
  externalConnectionsApi,
  externalAssessmentsApi,
} from "@/lib/api";

import type {
  Project,
  Dataset,
} from "@/lib/api";

import type {
  ExternalConnection,
} from "@/types/external-connection";

import {
  DEFAULT_ASSESSMENT_OPTIONS,
} from "@/types/external-assessment";

import type {
  ExternalAssessmentOptions,
  ExternalAssessmentResponse,
} from "@/types/external-assessment";

import {
  PageHeader,
  Panel,
  MetricCard,
} from "@/components/ui/StudioUI";

import EvaluationOptions from
  "@/components/ui/EvaluationOptions";

import ExecutionStages from
  "@/components/external/ExecutionStages";

import AssessmentResults from
  "@/components/external/AssessmentResults";

interface WorkspaceData {
  projects: Project[];
  datasets: Dataset[];
  connections: ExternalConnection[];
}

function getErrorMessage(error: unknown) {
  return error instanceof Error
    ? error.message
    : "An unexpected error occurred.";
}

export default function ExternalAssessmentsPage() {
  const [workspace, setWorkspace] =
    useState<WorkspaceData | null>(null);

  const [projectId, setProjectId] =
    useState("");

  const [connectionId, setConnectionId] =
    useState("");

  const [datasetId, setDatasetId] =
    useState("");

  const [sourceName, setSourceName] =
    useState("");

  const [maxQuestions, setMaxQuestions] =
    useState(10);

  const [config, setConfig] =
    useState<ExternalAssessmentOptions>({
      ...DEFAULT_ASSESSMENT_OPTIONS,
    });

  const [assessment, setAssessment] =
    useState<ExternalAssessmentResponse | null>(
      null
    );

  const [refresh, setRefresh] =
    useState(0);

  const [loadingError, setLoadingError] =
    useState("");

  const [error, setError] =
    useState("");

  const [busy, setBusy] =
    useState(false);

  const submitting = useRef(false);

  useEffect(() => {
    let active = true;

    async function loadWorkspace() {
      try {
        const [
          projects,
          datasets,
          connections,
        ] = await Promise.all([
          api.getProjects(),
          api.getDatasets(),
          externalConnectionsApi.list(),
        ]);

        if (!active) return;

        setWorkspace({
          projects,
          datasets,
          connections,
        });

        setProjectId((current) =>
          projects.some(
            (project) =>
              String(project.id) === current
          )
            ? current
            : String(projects[0]?.id ?? "")
        );

        setLoadingError("");
      } catch (err) {
        if (active) {
          setLoadingError(
            getErrorMessage(err)
          );
        }
      }
    }

    loadWorkspace();

    return () => {
      active = false;
    };
  }, [refresh]);

  const connections =
    workspace?.connections.filter(
      (connection) =>
        String(connection.project_id) ===
        projectId
    ) ?? [];

  const datasets =
    workspace?.datasets.filter(
      (dataset) =>
        String(dataset.project_id) ===
        projectId
    ) ?? [];

  const selectedConnection =
    connections.find(
      (connection) =>
        String(connection.id) === connectionId
    );

  const selectedDataset =
    datasets.find(
      (dataset) =>
        String(dataset.id) === datasetId
    );

  function getQuestionCount(
    dataset: Dataset | undefined
  ): number | null {
    const count = dataset?.example_count;

    return typeof count === "number" &&
      Number.isSafeInteger(count) &&
      count >= 0
      ? count
      : null;
  }

  const availableQuestionCount =
    getQuestionCount(selectedDataset);

  const selectedQuestionCount =
    availableQuestionCount !== null &&
    Number.isInteger(maxQuestions) &&
    maxQuestions >= 1 &&
    maxQuestions <= 100
      ? Math.min(
          maxQuestions,
          availableQuestionCount
        )
      : 0;

  const validConfiguration =
    Number.isInteger(maxQuestions) &&
    maxQuestions >= 1 &&
    maxQuestions <= 100 &&
    Number.isInteger(config.k) &&
    config.k >= 1 &&
    config.k <= 100 &&
    (!config.include_advice ||
      config.include_diagnosis);

  const canRun =
    Boolean(selectedConnection) &&
    Boolean(selectedDataset) &&
    selectedQuestionCount > 0 &&
    sourceName.trim().length > 0 &&
    sourceName.trim().length <= 150 &&
    validConfiguration &&
    !busy;

  function changeProject(next: string) {
    setProjectId(next);
    setConnectionId("");
    setDatasetId("");
    setAssessment(null);
    setError("");
  }

  function refreshWorkspace() {
    if (busy) return;

    setWorkspace(null);
    setLoadingError("");
    setError("");
    setConnectionId("");
    setDatasetId("");
    setAssessment(null);

    setRefresh((current) => current + 1);
  }

  async function runAssessment(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    if (
      submitting.current ||
      !canRun ||
      !selectedConnection ||
      !selectedDataset
    ) {
      return;
    }

    if (
      !window.confirm(
        `Run an assessment using up to ${selectedQuestionCount} benchmark questions? Questions will be sent to ${selectedConnection.endpoint_url}.`
      )
    ) {
      return;
    }

    submitting.current = true;

    setBusy(true);
    setError("");
    setAssessment(null);

    try {
      const result =
        await externalAssessmentsApi.create({
          connection_id:
            selectedConnection.id,
          dataset_id:
            selectedDataset.id,
          source_name: sourceName.trim(),
          max_questions: maxQuestions,
          evaluation: {
            ...config,
          },
        });

      setAssessment(result);
    } catch (err) {
      setError(
        `${getErrorMessage(err)} Check execution history before submitting again, because the backend may already have processed the request.`
      );
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  async function retryEvaluation() {
    if (
      submitting.current ||
      !assessment ||
      assessment.execution_status !==
        "completed" ||
      assessment.assessment_status ===
        "completed"
    ) {
      return;
    }

    if (
      !window.confirm(
        "Retry persistence and evaluation using the original evaluation options? External benchmark questions will not be sent again."
      )
    ) {
      return;
    }

    submitting.current = true;
    setBusy(true);
    setError("");

    try {
      const result =
        await externalAssessmentsApi.evaluate(
          assessment.execution_id,
          assessment.evaluation_options
        );

      setAssessment(result);
    } catch (err) {
      setError(
        `${getErrorMessage(err)} The evaluation may have been processed. Inspect saved reports before retrying.`
      );
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Automated Assessment"
        description="Execute benchmark questions against an external RAG application, evaluate its responses and generate persistent quality reports."
        actions={
          <Link
            href="/external-connections"
            className="studio-button-secondary"
          >
            <Network className="h-4 w-4" />
            Manage connections
          </Link>
        }
      />

      {loadingError && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800"
        >
          <p>{loadingError}</p>

          <button
            type="button"
            className="studio-button-secondary mt-3"
            onClick={refreshWorkspace}
          >
            Retry
          </button>
        </div>
      )}

      {!workspace && !loadingError && (
        <div className="flex items-center gap-3 rounded-lg border border-slate-200 bg-white p-6 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
          Loading assessment workspace...
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm leading-6 text-red-800"
        >
          {error}
        </div>
      )}

      {workspace && (
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_360px]">
          <form
            onSubmit={runAssessment}
            className="min-w-0 space-y-6"
          >
            <Panel
              title="Assessment workspace"
              description="Choose a connection and benchmark belonging to the same project."
            >
              <fieldset
                disabled={busy}
                className="space-y-4"
              >
                <label className="block">
                  <span className="studio-label">
                    Project
                  </span>

                  <select
                    className="studio-input"
                    value={projectId}
                    required
                    onChange={(event) =>
                      changeProject(
                        event.target.value
                      )
                    }
                  >
                    <option value="">
                      Select a project
                    </option>

                    {workspace.projects.map(
                      (project) => (
                        <option
                          key={project.id}
                          value={project.id}
                        >
                          {project.name}
                        </option>
                      )
                    )}
                  </select>
                </label>

                <label className="block">
                  <span className="studio-label">
                    External connection
                  </span>

                  <select
                    className="studio-input"
                    value={connectionId}
                    required
                    onChange={(event) =>
                      setConnectionId(
                        event.target.value
                      )
                    }
                  >
                    <option value="">
                      Select a connection
                    </option>

                    {connections.map(
                      (connection) => (
                        <option
                          key={connection.id}
                          value={connection.id}
                        >
                          {connection.name}
                        </option>
                      )
                    )}
                  </select>
                </label>

                {connections.length === 0 && (
                  <Link
                    href="/external-connections"
                    className="inline-flex items-center gap-2 text-sm font-medium text-indigo-600"
                  >
                    Register an external connection
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                )}

                {selectedConnection && (
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                    <p className="text-xs font-medium text-slate-500">
                      Selected endpoint
                    </p>

                    <p className="mt-2 break-all font-mono text-xs text-slate-700">
                      {selectedConnection.endpoint_url}
                    </p>

                    <p className="mt-2 text-xs text-slate-500">
                      POST · Configured timeout:{" "}
                      {selectedConnection.timeout_seconds}
                      {" "}seconds
                    </p>
                  </div>
                )}

                <label className="block">
                  <span className="studio-label">
                    Benchmark dataset
                  </span>

                  <select
                    className="studio-input"
                    value={datasetId}
                    required
                    onChange={(event) =>
                      setDatasetId(
                        event.target.value
                      )
                    }
                  >
                    <option value="">
                      Select a benchmark dataset
                    </option>

                    {datasets.map((dataset) => (
                      <option
                        key={dataset.id}
                        value={dataset.id}
                        disabled={
                          (getQuestionCount(dataset) ?? 0) === 0
                        }
                      >
                        {dataset.name}
                        {" — "}
                        {getQuestionCount(dataset) ?? "Unknown"}
                        {" questions"}
                      </option>
                    ))}
                  </select>
                </label>

                {!datasets.some(
                  (dataset) =>
                    (getQuestionCount(dataset) ?? 0) > 0
                ) && (
                  <Link
                    href="/datasets"
                    className="inline-flex items-center gap-2 text-sm font-medium text-indigo-600"
                  >
                    Prepare a benchmark dataset
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                )}

                <label className="block">
                  <span className="studio-label">
                    Assessment name
                  </span>

                  <input
                    className="studio-input"
                    value={sourceName}
                    required
                    maxLength={150}
                    placeholder="College RAG Assessment v1"
                    onChange={(event) =>
                      setSourceName(
                        event.target.value
                      )
                    }
                  />
                </label>

                <label className="block max-w-xs">
                  <span className="studio-label">
                    Maximum benchmark questions
                  </span>

                  <input
                    type="number"
                    min={1}
                    max={100}
                    step={1}
                    required
                    className="studio-input"
                    value={maxQuestions}
                    onChange={(event) =>
                      setMaxQuestions(
                        Number(event.target.value)
                      )
                    }
                  />

                  <p className="mt-1 text-xs leading-5 text-slate-500">
                    Questions are selected in
                    ascending example ID order,
                    up to the configured limit.
                  </p>
                </label>

                <button
                  type="button"
                  className="studio-button-secondary"
                  onClick={refreshWorkspace}
                >
                  <RefreshCw className="h-4 w-4" />
                  Refresh workspace
                </button>
              </fieldset>
            </Panel>

            <Panel
              title="Evaluation configuration"
              description="Configure the metrics and diagnostic services used to evaluate the collected responses."
            >
              <EvaluationOptions
                config={config}
                onChange={setConfig}
                disabled={busy}
              />

              <div className="mt-5 rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs leading-5 text-slate-600">
                Deterministic evaluation is always
                attempted where the required evidence
                is available. Missing evidence is not
                equivalent to a zero score.
              </div>

              {config.include_faithfulness && (
                <div className="mt-3 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-4 text-xs leading-5 text-amber-800">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />

                  Faithfulness evaluation requires
                  the configured local Ollama model.
                  Its judgments remain provisional
                  and may increase processing time.
                </div>
              )}

              {config.include_semantic && (
                <div className="mt-3 rounded-lg border border-indigo-100 bg-indigo-50 p-4 text-xs leading-5 text-indigo-700">
                  Semantic evaluation uses local
                  embeddings. Model initialization
                  may increase processing time.
                </div>
              )}
            </Panel>

            <Panel title="Run assessment">
              <p className="text-sm leading-6 text-slate-500">
                Benchmark requests execute
                sequentially. Automatic evaluation
                requires successful collection of
                every selected question.
              </p>

              <button
                type="submit"
                disabled={!canRun}
                className="studio-button mt-5 w-full justify-center disabled:cursor-not-allowed disabled:opacity-50"
              >
                {busy ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Play className="h-4 w-4" />
                )}

                {busy
                  ? "Processing assessment..."
                  : "Run automated assessment"}
              </button>

              {busy && (
                <p
                  role="status"
                  className="mt-3 text-xs leading-5 text-slate-500"
                >
                  Keep this page open while the
                  request is processing. Leaving the
                  page does not guarantee that the
                  backend execution is cancelled.
                </p>
              )}
            </Panel>
          </form>

          <aside className="min-w-0 space-y-6">
            <Panel title="Assessment preview">
              <dl className="space-y-4 text-sm">
                <div>
                  <dt className="text-xs text-slate-500">
                    External application
                  </dt>

                  <dd className="mt-1 break-words font-medium">
                    {selectedConnection?.name ??
                      "Not selected"}
                  </dd>
                </div>

                <div>
                  <dt className="text-xs text-slate-500">
                    Benchmark
                  </dt>

                  <dd className="mt-1 break-words font-medium">
                    {selectedDataset?.name ??
                      "Not selected"}
                  </dd>
                </div>

                <div>
                  <dt className="text-xs text-slate-500">
                    Available questions
                  </dt>

                  <dd className="mt-1 font-medium">
                    {selectedDataset
                      ? availableQuestionCount ?? "Unavailable"
                      : 0}
                  </dd>
                </div>

                <div>
                  <dt className="text-xs text-slate-500">
                    Planned external requests
                  </dt>

                  <dd className="mt-1 text-2xl font-semibold text-slate-900">
                    {!validConfiguration
                      ? "Invalid configuration"
                      : selectedDataset &&
                          availableQuestionCount === null
                        ? "Unavailable"
                        : selectedQuestionCount}
                  </dd>
                </div>

                <div>
                  <dt className="text-xs text-slate-500">
                    Retrieval Top-K
                  </dt>

                  <dd className="mt-1 font-medium">
                    {config.k}
                  </dd>
                </div>

                <div>
                  <dt className="text-xs text-slate-500">
                    Execution strategy
                  </dt>

                  <dd className="mt-1 font-medium">
                    Sequential
                  </dd>
                </div>
              </dl>
            </Panel>

            <Panel title="Assessment pipeline">
              <ExecutionStages
                assessment={assessment}
                busy={busy}
              />
            </Panel>

            <Panel title="Evidence boundaries">
              <div className="space-y-3 text-xs leading-5 text-slate-500">
                <p>
                  Reference answers and relevance
                  labels are not sent to the
                  external application.
                </p>

                <p>
                  Retrieval metrics depend on
                  independently prepared relevance
                  labels.
                </p>

                <p>
                  A successful assessment does not
                  establish production readiness.
                </p>
              </div>
            </Panel>
          </aside>
        </div>
      )}

      {assessment && (
        <section className="space-y-6">
          <Panel title="Assessment outcome">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <ClipboardCheck className="h-6 w-6 text-indigo-600" />

                <div>
                  <p className="font-semibold text-slate-900">
                    Execution #{assessment.execution_id}
                  </p>

                  <p className="mt-1 text-sm capitalize text-slate-500">
                    Assessment{" "}
                    {assessment.assessment_status}
                  </p>
                </div>
              </div>

              {assessment.report_id !== null && (
                <Link
                  href="/reports"
                  className="studio-button-secondary"
                >
                  <FileText className="h-4 w-4" />
                  Open reports
                </Link>
              )}
            </div>

            {assessment.error_message && (
              <div
                role="alert"
                className="mt-5 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-800"
              >
                <p>
                  {assessment.error_message}
                </p>

                {assessment.error_code && (
                  <p className="mt-2 font-mono text-xs">
                    {assessment.error_code}
                  </p>
                )}
              </div>
            )}

            {assessment.warnings.length > 0 && (
              <div className="mt-5 space-y-2 rounded-lg border border-amber-200 bg-amber-50 p-4">
                <p className="text-sm font-semibold text-amber-900">
                  Assessment warnings
                </p>

                {assessment.warnings.map(
                  (warning, index) => (
                    <p
                      key={`${index}-${warning}`}
                      className="text-xs leading-5 text-amber-800"
                    >
                      {warning}
                    </p>
                  )
                )}
              </div>
            )}

            {assessment.execution_status ===
              "completed" &&
              assessment.assessment_status !==
                "completed" && (
                <button
                  type="button"
                  disabled={busy}
                  className="studio-button mt-5"
                  onClick={retryEvaluation}
                >
                  <RefreshCw className="h-4 w-4" />
                  Retry evaluation
                </button>
              )}
          </Panel>

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            <MetricCard
              label="Selected questions"
              value={assessment.total_count}
            />

            <MetricCard
              label="Processed"
              value={assessment.completed_count}
            />

            <MetricCard
              label="Successful"
              value={assessment.successful_count}
            />

            <MetricCard
              label="Failed"
              value={assessment.failed_count}
            />

            <MetricCard
              label="Execution coverage"
              value={`${(
                assessment.execution_coverage * 100
              ).toFixed(1)}%`}
              description="Successful requests among selected benchmark questions"
            />
          </div>

          <Panel title="Assessment provenance">
            <dl className="grid gap-4 text-sm sm:grid-cols-2 xl:grid-cols-4">
              {[
                {
                  label: "Connection ID",
                  value: assessment.connection_id,
                },
                {
                  label: "Dataset ID",
                  value: assessment.dataset_id,
                },
                {
                  label: "External run ID",
                  value: assessment.external_run_id,
                },
                {
                  label: "Report ID",
                  value: assessment.report_id,
                },
              ].map((item) => (
                <div key={item.label}>
                  <dt className="text-xs text-slate-500">
                    {item.label}
                  </dt>

                  <dd className="mt-1 font-medium">
                    {item.value ?? "Unavailable"}
                  </dd>
                </div>
              ))}
            </dl>
          </Panel>

          <AssessmentResults
            key={assessment.execution_id}
            assessment={assessment}
          />

          <Panel title="Assessment response">
            <details>
              <summary className="cursor-pointer text-sm font-medium text-indigo-600">
                Inspect complete response JSON
              </summary>

              <pre className="mt-4 max-h-[600px] overflow-auto rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs text-slate-700">
                {JSON.stringify(
                  assessment,
                  null,
                  2
                )}
              </pre>
            </details>
          </Panel>
        </section>
      )}
    </div>
  );
}
