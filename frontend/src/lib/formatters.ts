import type {
  MetricName,
} from "@/types/external-rag";

export function formatPercentage(
  value: number | null | undefined,
  digits = 1
): string {
  if (
    typeof value !== "number" ||
    !Number.isFinite(value)
  ) {
    return "Not evaluated";
  }

  return `${(value * 100).toFixed(digits)}%`;
}

export function formatMetric(
  metric: MetricName,
  value: number | null | undefined
): string {
  if (
    typeof value !== "number" ||
    !Number.isFinite(value)
  ) {
    return "Not evaluated";
  }

  if (metric === "generation_time_seconds") {
    return `${value.toFixed(2)} s`;
  }

  return formatPercentage(value);
}

export function formatLabel(
  value: string | null | undefined
): string {
  if (!value) {
    return "Unavailable";
  }

  return value
    .replace(/_/g, " ")
    .replace(/\b\w/g, (letter) =>
      letter.toUpperCase()
    );
}

export function formatDate(
  value: string | null | undefined
): string {
  if (!value) {
    return "Unavailable";
  }

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Unavailable";
  }

  return date.toLocaleString();
}

export function getErrorMessage(
  error: unknown
): string {
  if (error instanceof Error) {
    return error.message;
  }

  return "An unexpected error occurred.";
}