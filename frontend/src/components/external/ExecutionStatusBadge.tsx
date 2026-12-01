
import {
  CheckCircle2,
  AlertCircle,
  Clock,
  Loader2,
  XCircle,
} from "lucide-react";

import { formatLabel } from "@/lib/formatters";

import type {
  ExecutionStatus,
  ExecutionResultStatus,
} from "@/types/external-execution";

type Status =
  | ExecutionStatus
  | ExecutionResultStatus;

export default function ExecutionStatusBadge({
  status,
}: {
  status: Status;
}) {
  const configuration = {
    completed: {
      icon: CheckCircle2,
      style:
        "border-emerald-200 bg-emerald-50 text-emerald-700",
    },
    success: {
      icon: CheckCircle2,
      style:
        "border-emerald-200 bg-emerald-50 text-emerald-700",
    },
    partially_completed: {
      icon: AlertCircle,
      style:
        "border-amber-200 bg-amber-50 text-amber-700",
    },
    failed: {
      icon: XCircle,
      style:
        "border-red-200 bg-red-50 text-red-700",
    },
    pending: {
      icon: Clock,
      style:
        "border-slate-200 bg-slate-100 text-slate-600",
    },
    running: {
      icon: Loader2,
      style:
        "border-indigo-200 bg-indigo-50 text-indigo-700",
    },
  };

  const current = configuration[status];
  const Icon = current.icon;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium ${current.style}`}
    >
      <Icon
        className={`h-3.5 w-3.5 ${
          status === "running"
            ? "animate-spin"
            : ""
        }`}
      />

      {formatLabel(status)}
    </span>
  );
}
