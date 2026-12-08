import type { ReactNode } from "react";

import {
  AlertCircle,
  Loader2,
  Inbox,
} from "lucide-react";

import {
  formatLabel,
} from "@/lib/formatters";

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description: string;
  actions?: ReactNode;
}) {
  return (
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight text-slate-950">
          {title}
        </h1>

        <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-500">
          {description}
        </p>
      </div>

      {actions && (
        <div className="flex flex-wrap gap-2">
          {actions}
        </div>
      )}
    </header>
  );
}

export function Panel({
  title,
  description,
  children,
}: {
  title?: string;
  description?: string;
  children: ReactNode;
}) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      {title && (
        <h2 className="text-base font-semibold text-slate-900">
          {title}
        </h2>
      )}

      {description && (
        <p className="mt-1 text-sm text-slate-500">
          {description}
        </p>
      )}

      <div className={title || description ? "mt-5" : ""}>
        {children}
      </div>
    </section>
  );
}

export function MetricCard({
  label,
  value,
  description,
  icon,
}: {
  label: string;
  value: string | number;
  description?: string;
  icon?: ReactNode;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-medium text-slate-500">
          {label}
        </p>

        {icon && (
          <div className="text-slate-900">
            {icon}
          </div>
        )}
      </div>

      <p className="mt-4 wrap-break-word text-2xl font-semibold tracking-tight text-slate-950">
        {value}
      </p>

      {description && (
        <p className="mt-2 text-xs leading-5 text-slate-500">
          {description}
        </p>
      )}
    </div>
  );
}

export function StatusBadge({
  status,
}: {
  status: string;
}) {
  const positive = [
    "passed",
    "supported",
    "improved",
    "resolved",
    "ready_under_assessed_policy",
    "no_detected_failure",
    "no_detected_risk",
    "target_achieved",
  ];

  const negative = [
    "failed",
    "critical",
    "high",
    "not_ready",
    "regressed",
    "contradicted",
    "newly_introduced",
  ];

  const warning = [
    "conditionally_ready",
    "insufficient_evidence",
    "requires_review",
    "review_recommended",
    "partial",
    "provisional",
    "persistent",
    "not_enough_information",
    "medium",
    "moderate",
    "improved_with_regressions",
    "mixed_results",
  ];

  const style = positive.includes(status)
    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
    : negative.includes(status)
    ? "bg-red-50 text-red-700 border-red-200"
    : warning.includes(status)
    ? "bg-amber-50 text-amber-700 border-amber-200"
    : "bg-slate-100 text-slate-600 border-slate-200";

  return (
    <span
      className={`inline-flex rounded-md border px-2.5 py-1 text-xs font-medium ${style}`}
    >
      {formatLabel(status)}
    </span>
  );
}

export function LoadingState({
  message = "Loading data...",
  description,
}: {
  message?: string;
  description?: string;
}) {
  return (
    <div
      role="status"
      className="flex min-h-52 flex-col items-center justify-center rounded-xl border border-slate-200 bg-white p-6 text-center"
    >
      <Loader2 className="h-8 w-8 animate-spin text-slate-900" />

      <p className="mt-4 font-medium text-slate-800">
        {message}
      </p>

      {description && (
        <p className="mt-2 max-w-md text-sm text-slate-500">
          {description}
        </p>
      )}
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="rounded-xl border border-red-200 bg-red-50 p-4"
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-600" />

        <div>
          <p className="font-medium text-red-800">
            Unable to complete request
          </p>

          <p className="mt-1 text-sm text-red-700">
            {message}
          </p>

          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="mt-3 rounded-md border border-red-300 bg-white px-3 py-2 text-sm font-medium text-red-700"
            >
              Retry
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex min-h-52 flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
      <Inbox className="h-9 w-9 text-slate-400" />

      <h3 className="mt-4 font-semibold text-slate-800">
        {title}
      </h3>

      <p className="mt-2 max-w-md text-sm leading-6 text-slate-500">
        {description}
      </p>

      {action && (
        <div className="mt-5">
          {action}
        </div>
      )}
    </div>
  );
}

export function CoverageBar({
  value,
}: {
  value: number | null;
}) {
  if (
    value === null ||
    !Number.isFinite(value)
  ) {
    return (
      <span className="text-xs text-slate-500">
        Unavailable
      </span>
    );
  }

  const percentage =
    Math.min(1, Math.max(0, value)) * 100;

  return (
    <div className="flex items-center gap-3">
      <div
        role="progressbar"
        aria-label="Evidence coverage"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percentage}
        className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100"
      >
        <div
          className="h-full rounded-full bg-slate-900"
          style={{
            width: `${percentage}%`,
          }}
        />
      </div>

      <span className="text-xs font-medium text-slate-600">
        {percentage.toFixed(1)}%
      </span>
    </div>
  );
}