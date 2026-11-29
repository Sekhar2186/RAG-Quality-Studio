"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import {
  FolderKanban,
  Database,
  BarChart3,
  Upload,
  ArrowRight,
  ShieldCheck,
  GitCompare,
  Activity,
  ScanSearch,
} from "lucide-react";

import {
  api,
  externalApi,
} from "@/lib/api";

import type {
  Project,
  Dataset,
  EvaluationRun,
} from "@/lib/api";

import type {
  ExternalRun,
} from "@/types/external-rag";

import {
  useAssessments,
} from "@/context/AssessmentContext";

import {
  PageHeader,
  Panel,
  MetricCard,
  StatusBadge,
  LoadingState,
  ErrorState,
  EmptyState,
} from "@/components/ui/StudioUI";

import {
  formatDate,
  formatPercentage,
  getErrorMessage,
} from "@/lib/formatters";

interface DashboardData {
  projects: Project[];
  datasets: Dataset[];
  evaluations: EvaluationRun[];
  externalRuns: ExternalRun[];
}

const quickActions = [
  {
    title: "Import external traces",
    description:
      "Bring evaluation data from any RAG application.",
    href: "/external-rag",
    icon: Upload,
  },
  {
    title: "Run evaluation",
    description:
      "Measure retrieval, answer quality and grounding.",
    href: "/evaluation-studio",
    icon: Activity,
  },
  {
    title: "Investigate failures",
    description:
      "Inspect detected problems and supporting evidence.",
    href: "/failures",
    icon: ScanSearch,
  },
  {
    title: "Compare RAG versions",
    description:
      "Measure improvements and newly introduced failures.",
    href: "/comparison",
    icon: GitCompare,
  },
  {
    title: "Assess readiness",
    description:
      "Evaluate quality against deployment requirements.",
    href: "/readiness",
    icon: ShieldCheck,
  },
];

export default function Dashboard() {
  const {
    evaluation,
    comparison,
    readiness,
  } = useAssessments();

  const [data, setData] =
    useState<DashboardData | null>(null);

  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    let active = true;

    async function load() {
      try {
        const [
          projects,
          datasets,
          evaluations,
          externalRuns,
        ] = await Promise.all([
          api.getProjects(),
          api.getDatasets(),
          api.getEvaluations(),
          externalApi.getRuns(),
        ]);

        if (active) {
          setData({
            projects,
            datasets,
            evaluations,
            externalRuns,
          });

          setError("");
        }
      } catch (err) {
        if (active) {
          setError(getErrorMessage(err));
        }
      }
    }

    load();

    return () => {
      active = false;
    };
  }, [refresh]);

  if (error) {
    return (
      <ErrorState
        message={error}
        onRetry={() => {
          setError("");
          setRefresh((value) => value + 1);
        }}
      />
    );
  }

  if (!data) {
    return (
      <LoadingState message="Loading workspace..." />
    );
  }

  const totalTraces = data.externalRuns.reduce(
    (total, run) => total + run.trace_count,
    0
  );

  const recentRuns = [...data.externalRuns]
    .sort((a, b) => b.id - a.id)
    .slice(0, 5);

  return (
    <div className="space-y-7">
      <PageHeader
        title="Quality overview"
        description="Evaluate, diagnose and improve the reliability of retrieval-augmented generation applications."
        actions={
          <Link
            href="/external-rag"
            className="studio-button"
          >
            <Upload className="h-4 w-4" />
            Import traces
          </Link>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Projects"
          value={data.projects.length}
          description="Registered RAG applications"
          icon={<FolderKanban size={20} />}
        />

        <MetricCard
          label="Datasets"
          value={data.datasets.length}
          description="Stored evaluation datasets"
          icon={<Database size={20} />}
        />

        <MetricCard
          label="External runs"
          value={data.externalRuns.length}
          description={`${totalTraces} imported traces`}
          icon={<Upload size={20} />}
        />

        <MetricCard
          label="Dataset evaluations"
          value={data.evaluations.length}
          description="Stored built-in evaluation runs"
          icon={<BarChart3 size={20} />}
        />
      </div>

      <Panel
        title="Current assessment"
        description="Results from the current browser session. External assessments are not yet stored permanently."
      >
        {!evaluation &&
        !comparison &&
        !readiness ? (
          <EmptyState
            title="No active assessment"
            description="Evaluate an imported external run to inspect its quality, failures and improvement opportunities."
            action={
              <Link
                href="/evaluation-studio"
                className="studio-button"
              >
                Open evaluation studio
                <ArrowRight size={16} />
              </Link>
            }
          />
        ) : (
          <div className="space-y-5">
            {evaluation && (
              <div>
                <p className="mb-3 text-sm font-medium text-slate-600">
                  Evaluation: {evaluation.source_name}
                  {" · Run #"}
                  {evaluation.run_id}
                </p>

                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                  <MetricCard
                    label="Retrieval recall"
                    value={formatPercentage(
                      evaluation.summary.recall_at_k
                        ?.mean
                    )}
                  />

                  <MetricCard
                    label="Citation validity"
                    value={formatPercentage(
                      evaluation.summary
                        .citation_validity?.mean
                    )}
                  />

                  <MetricCard
                    label="Semantic similarity"
                    value={formatPercentage(
                      evaluation.summary
                        .semantic_similarity?.mean
                    )}
                  />

                  <MetricCard
                    label="Diagnostic faithfulness"
                    value={formatPercentage(
                      evaluation.faithfulness_summary
                        .diagnostic_mean
                    )}
                    description="Provisional AI-assisted evidence"
                  />
                </div>
              </div>
            )}

            {comparison && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-4">
                <div>
                  <p className="font-medium">
                    Latest version comparison
                  </p>

                  <p className="mt-1 text-xs text-slate-500">
                    Run #{comparison.baseline_run_id}
                    {" → "}
                    Run #{comparison.optimized_run_id}
                  </p>
                </div>

                <StatusBadge
                  status={
                    comparison.optimization_verdict
                      .verdict
                  }
                />
              </div>
            )}

            {readiness && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-4">
                <div>
                  <p className="font-medium">
                    Latest readiness assessment
                  </p>

                  <p className="mt-1 text-xs text-slate-500">
                    {readiness.source_name}
                    {" · Run #"}
                    {readiness.run_id}
                  </p>
                </div>

                <StatusBadge
                  status={
                    readiness.verdict.readiness_verdict
                  }
                />
              </div>
            )}
          </div>
        )}
      </Panel>

      <Panel
        title="Quick actions"
        description="Independent evaluation workflow"
      >
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {quickActions.map((action) => {
            const Icon = action.icon;

            return (
              <Link
                key={action.href}
                href={action.href}
                className="group rounded-xl border border-slate-200 p-4 hover:border-indigo-300 hover:bg-indigo-50/40"
              >
                <div className="flex items-center justify-between">
                  <div className="rounded-lg bg-indigo-50 p-2.5 text-indigo-600">
                    <Icon size={20} />
                  </div>

                  <ArrowRight
                    size={16}
                    className="text-slate-400 group-hover:text-indigo-600"
                  />
                </div>

                <p className="mt-4 text-sm font-semibold">
                  {action.title}
                </p>

                <p className="mt-1 text-xs leading-5 text-slate-500">
                  {action.description}
                </p>
              </Link>
            );
          })}
        </div>
      </Panel>

      <Panel
        title="Recent external runs"
        description="Imported trace collections stored in the backend"
      >
        {recentRuns.length === 0 ? (
          <EmptyState
            title="No imported runs"
            description="Import a JSON or CSV trace collection to begin independent evaluation."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="studio-table">
              <thead>
                <tr>
                  <th>Run</th>
                  <th>Source</th>
                  <th>Project</th>
                  <th>Traces</th>
                  <th>Imported</th>
                </tr>
              </thead>

              <tbody>
                {recentRuns.map((run) => (
                  <tr key={run.id}>
                    <td>#{run.id}</td>

                    <td className="font-medium">
                      {run.source_name}
                    </td>

                    <td>
                      {data.projects.find(
                        (project) =>
                          project.id === run.project_id
                      )?.name ??
                        `Project #${run.project_id}`}
                    </td>

                    <td>{run.trace_count}</td>

                    <td>
                      {formatDate(run.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}