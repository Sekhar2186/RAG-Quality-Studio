
import type { MetricSummary } from "@/lib/api";

interface Props {
  summary: MetricSummary;
}

const metrics: {
  key: keyof MetricSummary;
  label: string;
  description: string;
}[] = [
  {
    key: "precision_at_k",
    label: "Precision@K",
    description: "Relevant chunks among top-K results",
  },
  {
    key: "recall_at_k",
    label: "Recall@K",
    description: "Fraction of relevant chunks retrieved",
  },
  {
    key: "reciprocal_rank",
    label: "MRR",
    description: "Rank of the first relevant chunk",
  },
  {
    key: "exact_match",
    label: "Exact Match",
    description: "Strict normalized answer matching",
  },
  {
    key: "citation_validity",
    label: "Citation Validity",
    description: "Cited IDs present in retrieved chunks",
  },
];

export default function LiveMetricCards({
  summary,
}: Props) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
      {metrics.map((metric) => {
        const value = summary[metric.key];

        return (
          <div
            key={metric.key}
            className="rounded-xl border border-gray-200 bg-white p-4 shadow-sm"
          >
            <p className="text-sm font-medium text-gray-600">
              {metric.label}
            </p>

            <p className="mt-2 text-3xl font-bold text-gray-900">
              {value === null || value === undefined
                ? "N/A"
                : `${(value * 100).toFixed(1)}%`}
            </p>

            <p className="mt-2 text-xs text-gray-500">
              {metric.description}
            </p>

            {value !== null && value !== undefined && (
              <div className="mt-3 h-2 overflow-hidden rounded-full bg-gray-100">
                <div
                  className="h-full rounded-full bg-blue-600"
                  style={{
                    width: `${Math.max(
                      0,
                      Math.min(100, value * 100)
                    )}%`,
                  }}
                />
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
