
"use client";

import {
  Clock,
  Database,
  Download,
  FileSearch,
} from "lucide-react";

import {
  Panel,
  MetricCard,
  CoverageBar,
} from "@/components/ui/StudioUI";

import {
  EvidenceDetails,
  downloadJSON,
} from "@/components/ui/AssessmentUI";

import ExecutionStatusBadge from "./ExecutionStatusBadge";

import {
  formatDate,
  formatPercentage,
} from "@/lib/formatters";

import type {
  ExternalExecutionDetail,
} from "@/types/external-execution";

export function getExecutionName(
  execution: {
    id: number;
    configuration_snapshot: Record<
      string,
      unknown
    >;
  }
): string {
  const name =
    execution.configuration_snapshot.source_name;

  return typeof name === "string" &&
    name.trim().length > 0
    ? name
    : `Execution #${execution.id}`;
}

function getRatio(
  numerator: number,
  denominator: number
): number | null {
  if (
    !Number.isFinite(numerator) ||
    !Number.isFinite(denominator) ||
    denominator <= 0
  ) {
    return null;
  }

  return numerator / denominator;
}

export default function ExecutionSummary({
  execution,
}: {
  execution: ExternalExecutionDetail;
}) {
  const completion = getRatio(
    execution.completed_count,
    execution.total_count
  );

  const coverage = getRatio(
    execution.successful_count,
    execution.total_count
  );

  const metadata = [
    {
      label: "Execution ID",
      value: execution.id,
    },
    {
      label: "Project ID",
      value: execution.project_id,
    },
    {
      label: "Connection ID",
      value: execution.connection_id,
    },
    {
      label: "Dataset ID",
      value: execution.dataset_id,
    },
    {
      label: "External run ID",
      value:
        execution.external_run_id ??
        "Unavailable",
    },
    {
      label: "Created",
      value: formatDate(
        execution.created_at
      ),
    },
    {
      label: "Started",
      value: formatDate(
        execution.started_at
      ),
    },
    {
      label: "Completed",
      value: formatDate(
        execution.completed_at
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <Panel title="Execution details">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="rounded-lg bg-indigo-50 p-3 text-indigo-600">
              <FileSearch className="h-5 w-5" />
            </div>

            <div>
              <h3 className="font-semibold text-slate-900">
                {getExecutionName(execution)}
              </h3>

              <p className="mt-1 text-sm text-slate-500">
                Execution #{execution.id}
              </p>
            </div>
          </div>

          <ExecutionStatusBadge
            status={execution.status}
          />
        </div>

        {execution.error_message && (
          <div
            role="alert"
            className="mt-5 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800"
          >
            {execution.error_message}
          </div>
        )}

        <div className="mt-6 space-y-4">
          <div>
            <p className="mb-2 text-sm font-medium text-slate-700">
              Processing completion
            </p>

            <CoverageBar value={completion} />
          </div>

          <div>
            <p className="mb-2 text-sm font-medium text-slate-700">
              Successful request coverage
            </p>

            <CoverageBar value={coverage} />
          </div>
        </div>
      </Panel>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Selected questions"
          value={execution.total_count}
        />

        <MetricCard
          label="Processed"
          value={`${execution.completed_count}/${execution.total_count}`}
        />

        <MetricCard
          label="Successful"
          value={execution.successful_count}
        />

        <MetricCard
          label="Failed"
          value={execution.failed_count}
        />
      </div>

      <Panel title="Execution provenance">
        <dl className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
          {metadata.map((item) => (
            <div key={item.label}>
              <dt className="text-xs text-slate-500">
                {item.label}
              </dt>

              <dd className="mt-1 break-words text-sm font-medium text-slate-900">
                {item.value}
              </dd>
            </div>
          ))}
        </dl>

        <div className="mt-5 flex flex-wrap gap-4 border-t border-slate-200 pt-4 text-sm text-slate-600">
          <span className="inline-flex items-center gap-2">
            <Clock className="h-4 w-4" />
            Completion:{" "}
            {formatPercentage(completion)}
          </span>

          <span className="inline-flex items-center gap-2">
            <Database className="h-4 w-4" />

            {execution.external_run_id !== null
              ? "External run linked"
              : "No external run linked"}
          </span>
        </div>

        <div className="mt-5">
          <EvidenceDetails
            title="View historical configuration snapshot"
            data={
              execution.configuration_snapshot
            }
          />
        </div>

        <button
          type="button"
          className="studio-button-secondary mt-4 inline-flex items-center gap-2"
          onClick={() =>
            downloadJSON(
              `execution-${execution.id}.json`,
              execution
            )
          }
        >
          <Download className="h-4 w-4" />
          Export execution JSON
        </button>

        <p className="mt-2 text-xs text-slate-500">
          Exports may contain benchmark questions,
          reference answers and collected evidence.
          Handle them appropriately.
        </p>
      </Panel>
    </div>
  );
}
