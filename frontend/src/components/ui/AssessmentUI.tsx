"use client";

import Link from "next/link";
import {
  EmptyState,
  Panel,
} from "@/components/ui/StudioUI";

export function asRecord(
  value: unknown
): Record<string, unknown> {
  if (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value)
  ) {
    return value as Record<string, unknown>;
  }

  return {};
}

export function asRecords(
  value: unknown
): Record<string, unknown>[] {
  if (!Array.isArray(value)) return [];

  return value.filter(
    (item): item is Record<string, unknown> =>
      item !== null &&
      typeof item === "object" &&
      !Array.isArray(item)
  );
}

export function label(value: string): string {
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) =>
      letter.toUpperCase()
    );
}

export function display(value: unknown): string {
  if (value === null || value === undefined) {
    return "Unavailable";
  }

  if (typeof value === "boolean") {
    return value ? "Yes" : "No";
  }

  if (typeof value === "string") return value;

  if (typeof value === "number") {
    return Number.isFinite(value)
      ? String(value)
      : "Unavailable";
  }

  return JSON.stringify(value);
}

export function percentage(
  value: unknown
): string {
  return typeof value === "number" &&
    Number.isFinite(value)
    ? `${(value * 100).toFixed(1)}%`
    : "Not evaluated";
}

export function errorMessage(
  error: unknown
): string {
  return error instanceof Error
    ? error.message
    : String(error);
}

export function downloadJSON(
  filename: string,
  data: unknown
) {
  const blob = new Blob(
    [JSON.stringify(data, null, 2)],
    { type: "application/json" }
  );

  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");

  anchor.href = url;
  anchor.download = filename;

  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();

  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function EvidenceDetails({
  title = "Detailed evidence",
  data,
}: {
  title?: string;
  data: unknown;
}) {
  return (
    <details className="rounded-lg border border-slate-200 bg-slate-50 p-4">
      <summary className="cursor-pointer text-sm font-medium text-slate-700">
        {title}
      </summary>

      <pre className="mt-4 max-h-96 overflow-auto whitespace-pre-wrap wrap-break-word text-xs leading-6 text-slate-700">
        {JSON.stringify(data, null, 2)}
      </pre>
    </details>
  );
}

export function EvidenceList({
  values,
}: {
  values: unknown;
}) {
  if (!Array.isArray(values) || values.length === 0) {
    return (
      <p className="text-sm text-slate-500">
        None reported.
      </p>
    );
  }

  return (
    <ul className="space-y-2 text-sm text-slate-700">
      {values.map((value, index) => (
        <li
          key={index}
          className="rounded-lg border border-slate-200 p-3"
        >
          {typeof value === "string"
            ? value
            : JSON.stringify(value)}
        </li>
      ))}
    </ul>
  );
}

export function MissingEvaluation() {
  return (
    <EmptyState
      title="No evaluation available"
      description="Execute an external RAG evaluation in the Evaluation Studio before analyzing its findings."
      action={
        <Link
          href="/evaluation-studio"
          className="studio-button-primary"
        >
          Open Evaluation Studio
        </Link>
      }
    />
  );
}

export function AssessmentLimitations({
  limitations,
}: {
  limitations: string[];
}) {
  return (
    <Panel title="Assessment limitations">
      <EvidenceList values={limitations} />
    </Panel>
  );
}