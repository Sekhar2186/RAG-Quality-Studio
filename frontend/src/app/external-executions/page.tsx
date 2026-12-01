
"use client";

import Link from "next/link";

import {
  useEffect,
  useState,
} from "react";

import {
  RefreshCw,
  ClipboardCheck,
  ChevronLeft,
  ChevronRight,
  ArrowRight,
} from "lucide-react";

import {
  api,
  externalExecutionsApi,
} from "@/lib/api";

import {
  PageHeader,
  Panel,
  MetricCard,
  LoadingState,
  EmptyState,
  ErrorState,
} from "@/components/ui/StudioUI";

import ExecutionStatusBadge from "@/components/external/ExecutionStatusBadge";

import ExecutionSummary, {
  getExecutionName,
} from "@/components/external/ExecutionSummary";

import ExecutionRequestResults from "@/components/external/ExecutionRequestResults";

import ExecutionRecovery from "@/components/external/ExecutionRecovery";

import {
  formatDate,
  getErrorMessage,
} from "@/lib/formatters";

import type {
  ExternalExecution,
  ExternalExecutionDetail,
  ExecutionStatus,
} from "@/types/external-execution";

type ProjectOption = {
  id: number;
  name: string;
};

type StatusFilter =
  | "all"
  | ExecutionStatus;

type HistoryState = {
  key: string;
  items: ExternalExecution[];
  hasNext: boolean;
  error: string;
};

type DetailState = {
  key: string;
  data: ExternalExecutionDetail | null;
  error: string;
};

const PAGE_SIZE = 20;

const statuses: StatusFilter[] = [
  "all",
  "pending",
  "running",
  "completed",
  "partially_completed",
  "failed",
];

export default function ExternalExecutionsPage() {
  const [projects, setProjects] =
    useState<ProjectOption[] | null>(null);

  const [projectError, setProjectError] =
    useState("");

  const [projectId, setProjectId] =
    useState("");

  const [status, setStatus] =
    useState<StatusFilter>("all");

  const [offset, setOffset] = useState(0);

  const [refreshVersion, setRefreshVersion] =
    useState(0);

  const [history, setHistory] =
    useState<HistoryState | null>(null);

  const [selectedId, setSelectedId] =
    useState<number | null>(null);

  const [detail, setDetail] =
    useState<DetailState | null>(null);

  const [recoveryBusy, setRecoveryBusy] =
    useState(false);

  const historyKey = [
    projectId,
    status,
    offset,
    refreshVersion,
  ].join(":");

  const detailKey = [
    historyKey,
    selectedId ?? "",
  ].join(":");

  useEffect(() => {
    let active = true;

    async function loadProjects() {
      try {
        const data =
          await api.getProjects();

        if (!active) return;

        setProjects(data);
        setProjectError("");

        setProjectId((current) =>
          current &&
            data.some(
              (project) =>
                String(project.id) === current
            )
            ? current
            : data[0]
              ? String(data[0].id)
              : ""
        );
      } catch (error) {
        if (!active) return;

        setProjectError(
          getErrorMessage(error)
        );
      }
    }

    void loadProjects();

    return () => {
      active = false;
    };
  }, [refreshVersion]);

  useEffect(() => {
    if (!projectId) return;

    let active = true;

    async function loadHistory() {
      try {
        const data =
          await externalExecutionsApi.list({
            project_id: Number(projectId),
            status:
              status === "all"
                ? undefined
                : status,
            limit: PAGE_SIZE + 1,
            offset,
          });

        if (!active) return;

        setHistory({
          key: historyKey,
          items: data.slice(0, PAGE_SIZE),
          hasNext: data.length > PAGE_SIZE,
          error: "",
        });
      } catch (error) {
        if (!active) return;

        setHistory({
          key: historyKey,
          items: [],
          hasNext: false,
          error: getErrorMessage(error),
        });
      }
    }

    void loadHistory();

    return () => {
      active = false;
    };
  }, [
    projectId,
    status,
    offset,
    historyKey,
  ]);

  useEffect(() => {
    if (selectedId === null) return;

    let active = true;

    async function loadDetail() {
      try {
        const data =
          await externalExecutionsApi.get(
            selectedId as number
          );

        if (!active) return;

        if (
          data.project_id !==
          Number(projectId)
        ) {
          throw new Error(
            "Execution does not belong to the selected project."
          );
        }

        setDetail({
          key: detailKey,
          data,
          error: "",
        });
      } catch (error) {
        if (!active) return;

        setDetail({
          key: detailKey,
          data: null,
          error: getErrorMessage(error),
        });
      }
    }

    void loadDetail();

    return () => {
      active = false;
    };
  }, [
    selectedId,
    projectId,
    detailKey,
  ]);

  const currentHistory =
    history?.key === historyKey
      ? history
      : null;

  const currentDetail =
    detail?.key === detailKey
      ? detail
      : null;

  const executions =
    currentHistory?.items ?? [];

  const selectedExecution =
    currentDetail?.data ?? null;

  const completedCount =
    executions.filter(
      (item) =>
        item.status === "completed"
    ).length;

  const partialCount =
    executions.filter(
      (item) =>
        item.status ===
        "partially_completed"
    ).length;

  const failedCount =
    executions.filter(
      (item) => item.status === "failed"
    ).length;

  function refresh() {
    if (recoveryBusy) return;

    setProjectError("");
    setRefreshVersion(
      (current) => current + 1
    );
  }

  function changeProject(next: string) {
    if (recoveryBusy) return;

    setProjectId(next);
    setOffset(0);
    setSelectedId(null);
  }

  function changeStatus(
    next: StatusFilter
  ) {
    if (recoveryBusy) return;

    setStatus(next);
    setOffset(0);
    setSelectedId(null);
  }

  function changePage(next: number) {
    if (recoveryBusy) return;

    setOffset(Math.max(0, next));
    setSelectedId(null);
  }

  function updateExecution(
    updated: ExternalExecutionDetail
  ) {
    setDetail({
      key: detailKey,
      data: updated,
      error: "",
    });

    setHistory((current) => {
      if (
        !current ||
        current.key !== historyKey
      ) {
        return current;
      }

      return {
        ...current,
        items: current.items.map(
          (item) =>
            item.id === updated.id
              ? updated
              : item
        ),
      };
    });
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Execution History"
        description="Inspect external benchmark executions, investigate request failures and recover eligible assessment stages."
        actions={
          <>
            <button
              type="button"
              disabled={recoveryBusy}
              onClick={refresh}
              className="studio-button-secondary inline-flex items-center gap-2 disabled:opacity-50"
            >
              <RefreshCw className="h-4 w-4" />
              Refresh
            </button>

            <Link
              href="/external-assessments"
              className="studio-button-primary inline-flex items-center gap-2"
            >
              <ClipboardCheck className="h-4 w-4" />
              New assessment
            </Link>
          </>
        }
      />

      {projectError && (
        <ErrorState
          message={projectError}
          onRetry={
            recoveryBusy
              ? undefined
              : refresh
          }
        />
      )}

      {!projects && !projectError && (
        <LoadingState
          message="Loading projects..."
        />
      )}

      {projects?.length === 0 && (
        <EmptyState
          title="No projects available"
          description="Create a project before running external benchmark assessments."
          action={
            <Link
              href="/projects"
              className="studio-button-primary"
            >
              Open Projects
            </Link>
          }
        />
      )}

      {projects && projects.length > 0 && (
        <>
          <Panel title="Execution workspace">
            <div className="grid gap-4 md:grid-cols-2">
              <label className="block">
                <span className="studio-label">
                  Project
                </span>

                <select
                  value={projectId}
                  disabled={recoveryBusy}
                  onChange={(event) =>
                    changeProject(
                      event.target.value
                    )
                  }
                  className="studio-input"
                >
                  {projects.map(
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
                  Execution status
                </span>

                <select
                  value={status}
                  disabled={recoveryBusy}
                  onChange={(event) =>
                    changeStatus(
                      event.target
                        .value as StatusFilter
                    )
                  }
                  className="studio-input"
                >
                  {statuses.map((item) => (
                    <option
                      key={item}
                      value={item}
                    >
                      {item === "all"
                        ? "All statuses"
                        : item
                          .replaceAll(
                            "_",
                            " "
                          )
                          .replace(
                            /^\w/,
                            (letter) =>
                              letter.toUpperCase()
                          )}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </Panel>

          {!currentHistory && (
            <LoadingState
              message="Loading execution history..."
            />
          )}

          {currentHistory?.error && (
            <ErrorState
              message={
                currentHistory.error
              }
              onRetry={refresh}
            />
          )}

          {currentHistory &&
            !currentHistory.error && (
              <>
                <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                  <MetricCard
                    label="Executions on page"
                    value={executions.length}
                  />

                  <MetricCard
                    label="Completed on page"
                    value={completedCount}
                  />

                  <MetricCard
                    label="Partial on page"
                    value={partialCount}
                  />

                  <MetricCard
                    label="Failed on page"
                    value={failedCount}
                  />
                </div>

                <Panel
                  title="Recorded executions"
                  description="Select an execution to inspect its stored request outcomes."
                >
                  {executions.length === 0 ? (
                    <EmptyState
                      title="No matching executions"
                      description="No executions were found for this project and status filter."
                    />
                  ) : (
                    <div className="space-y-3">
                      {executions.map(
                        (execution) => (
                          <button
                            key={execution.id}
                            type="button"
                            disabled={
                              recoveryBusy
                            }
                            aria-pressed={
                              selectedId ===
                              execution.id
                            }
                            onClick={() =>
                              setSelectedId(
                                execution.id
                              )
                            }
                            className={`w-full rounded-lg border p-4 text-left transition-colors disabled:opacity-60 ${selectedId ===
                                execution.id
                                ? "border-indigo-400 bg-indigo-50"
                                : "border-slate-200 bg-white hover:border-indigo-200"
                              }`}
                          >
                            <div className="flex flex-wrap items-start justify-between gap-3">
                              <div className="min-w-0">
                                <h3 className="break-words text-sm font-semibold text-slate-900">
                                  {getExecutionName(
                                    execution
                                  )}
                                </h3>

                                <p className="mt-1 text-xs text-slate-500">
                                  Execution #
                                  {execution.id}
                                  {" · "}
                                  {formatDate(
                                    execution.created_at
                                  )}
                                </p>
                              </div>

                              <ExecutionStatusBadge
                                status={
                                  execution.status
                                }
                              />
                            </div>

                            <div className="mt-4 grid gap-3 sm:grid-cols-4">
                              <div>
                                <p className="text-xs text-slate-500">
                                  Processed
                                </p>

                                <p className="mt-1 text-sm font-medium">
                                  {
                                    execution.completed_count
                                  }
                                  /
                                  {
                                    execution.total_count
                                  }
                                </p>
                              </div>

                              <div>
                                <p className="text-xs text-slate-500">
                                  Successful
                                </p>

                                <p className="mt-1 text-sm font-medium text-emerald-700">
                                  {
                                    execution.successful_count
                                  }
                                </p>
                              </div>

                              <div>
                                <p className="text-xs text-slate-500">
                                  Failed
                                </p>

                                <p className="mt-1 text-sm font-medium text-red-700">
                                  {
                                    execution.failed_count
                                  }
                                </p>
                              </div>

                              <div>
                                <p className="text-xs text-slate-500">
                                  External run
                                </p>

                                <p className="mt-1 text-sm font-medium">
                                  {execution.external_run_id ??
                                    "Unavailable"}
                                </p>
                              </div>
                            </div>

                            <div className="mt-4 flex items-center gap-2 text-xs font-medium text-indigo-600">
                              Inspect execution
                              <ArrowRight className="h-3.5 w-3.5" />
                            </div>
                          </button>
                        )
                      )}
                    </div>
                  )}

                  <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4">
                    <p className="text-xs text-slate-500">
                      Page{" "}
                      {Math.floor(
                        offset / PAGE_SIZE
                      ) + 1}
                      {" · "}
                      {executions.length} records
                    </p>

                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={
                          offset === 0 ||
                          recoveryBusy
                        }
                        onClick={() =>
                          changePage(
                            offset - PAGE_SIZE
                          )
                        }
                        className="studio-button-secondary inline-flex items-center gap-1 disabled:opacity-40"
                      >
                        <ChevronLeft className="h-4 w-4" />
                        Previous
                      </button>

                      <button
                        type="button"
                        disabled={
                          !currentHistory.hasNext ||
                          recoveryBusy
                        }
                        onClick={() =>
                          changePage(
                            offset + PAGE_SIZE
                          )
                        }
                        className="studio-button-secondary inline-flex items-center gap-1 disabled:opacity-40"
                      >
                        Next
                        <ChevronRight className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                </Panel>
              </>
            )}

          {selectedId !== null &&
            !currentDetail && (
              <LoadingState
                message="Loading execution details..."
              />
            )}

          {currentDetail?.error && (
            <ErrorState
              message={currentDetail.error}
              onRetry={refresh}
            />
          )}

          {selectedExecution && (
            <div className="space-y-6">
              <ExecutionSummary
                execution={selectedExecution}
              />

              <ExecutionRequestResults
                key={`request-results-${selectedExecution.id}`}
                results={selectedExecution.results}
              />

              <ExecutionRecovery
                key={`execution-recovery-${selectedExecution.id}`}
                execution={selectedExecution}
                onUpdated={updateExecution}
                onBusyChange={setRecoveryBusy}
              />
            </div>
          )}
        </>
      )}
    </div>
  );
}
