
"use client";

import {
  CheckCircle2,
  AlertCircle,
  Clock,
  CircleMinus,
  Loader2,
} from "lucide-react";

import type {
  ExternalAssessmentResponse,
} from "@/types/external-assessment";

interface ExecutionStagesProps {
  assessment: ExternalAssessmentResponse | null;
  busy?: boolean;
}

function StageIcon({
  status,
}: {
  status: string;
}) {
  if (status === "completed") {
    return (
      <CheckCircle2 className="h-5 w-5 text-emerald-600" />
    );
  }

  if (
    status === "failed" ||
    status === "partially_completed" ||
    status === "blocked"
  ) {
    return (
      <AlertCircle className="h-5 w-5 text-amber-600" />
    );
  }

  if (status === "running") {
    return (
      <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
    );
  }

  if (status === "skipped") {
    return (
      <CircleMinus className="h-5 w-5 text-slate-400" />
    );
  }

  return (
    <Clock className="h-5 w-5 text-slate-400" />
  );
}

function statusStyle(status: string) {
  if (status === "completed") {
    return "bg-emerald-50 text-emerald-700";
  }

  if (status === "failed") {
    return "bg-red-50 text-red-700";
  }

  if (
    status === "blocked" ||
    status === "partially_completed"
  ) {
    return "bg-amber-50 text-amber-700";
  }

  if (status === "running") {
    return "bg-indigo-50 text-indigo-700";
  }

  return "bg-slate-100 text-slate-600";
}

export default function ExecutionStages({
  assessment,
  busy = false,
}: ExecutionStagesProps) {
  const stages = [
    {
      title: "Benchmark execution",
      description:
        "Send selected questions to the external RAG application.",
      status:
        assessment?.execution_status ??
        "pending",
    },
    {
      title: "Trace persistence",
      description:
        "Normalize and store successful benchmark responses.",
      status:
        assessment?.persistence_status ??
        "pending",
    },
    {
      title: "Quality evaluation",
      description:
        "Calculate configured metrics and diagnostic evidence.",
      status:
        assessment?.evaluation_status ??
        "pending",
    },
    {
      title: "Report generation",
      description:
        "Save the evaluation snapshot for later inspection.",
      status: assessment
        ? assessment.report_id !== null
          ? "completed"
          : assessment.evaluation_status === "skipped"
            ? "skipped"
            : "unavailable"
        : "pending",
    },
  ];

  return (
    <div className="space-y-4">
      {busy && (
        <div
          role="status"
          className="flex items-start gap-3 rounded-lg border border-indigo-200 bg-indigo-50 p-4"
        >
          <Loader2 className="mt-0.5 h-5 w-5 shrink-0 animate-spin text-indigo-600" />

          <div>
            <p className="text-sm font-semibold text-indigo-900">
              Assessment request in progress
            </p>

            <p className="mt-1 text-xs leading-5 text-indigo-700">
              Waiting for the backend to complete
              the assessment. Individual stage
              statuses will be available when the
              response is returned.
            </p>
          </div>
        </div>
      )}

      {stages.map((stage, index) => (
        <article
          key={stage.title}
          className="flex items-start gap-3 rounded-lg border border-slate-200 p-4"
        >
          <div className="mt-0.5">
            <StageIcon status={stage.status} />
          </div>

          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold text-slate-900">
              {index + 1}. {stage.title}
            </p>

            <p className="mt-1 text-xs leading-5 text-slate-500">
              {stage.description}
            </p>
          </div>

          <span
            className={`rounded-md px-2 py-1 text-xs font-medium capitalize ${statusStyle(
              stage.status
            )}`}
          >
            {stage.status.replaceAll("_", " ")}
          </span>
        </article>
      ))}
    </div>
  );
}
