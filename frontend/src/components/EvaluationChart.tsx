
"use client";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from "recharts";

import { MetricSummary } from "@/lib/api";

interface Props {
  summary: MetricSummary;
}

export default function EvaluationChart({
  summary,
}: Props) {
  const metrics = [
    {
      name: "Precision@K",
      score: summary.precision_at_k,
    },
    {
      name: "Recall@K",
      score: summary.recall_at_k,
    },
    {
      name: "MRR@K",
      score: summary.reciprocal_rank,
    },
    {
      name: "Exact Match",
      score: summary.exact_match,
    },
    {
      name: "Citation Validity",
      score: summary.citation_validity,
    },
  ];

  const data = metrics.map((metric) => ({
    name: metric.name,
    score:
      metric.score === null
        ? null
        : Number((metric.score * 100).toFixed(2)),
  }));

  return (
    <div className="bg-white border border-slate-200 rounded-2xl p-6">
      <h2 className="text-xl font-semibold mb-2">
        Evaluation Metrics
      </h2>

      <p className="text-sm text-slate-500 mb-6">
        Aggregate evaluation scores (0–100%)
      </p>

      <div className="w-full h-80">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={data}
            margin={{
              top: 10,
              right: 20,
              left: 0,
              bottom: 45,
            }}
          >
            <CartesianGrid
              strokeDasharray="3 3"
              vertical={false}
            />

            <XAxis
              dataKey="name"
              angle={-20}
              textAnchor="end"
              interval={0}
              height={75}
              tick={{ fontSize: 11 }}
            />

            <YAxis
              domain={[0, 100]}
              tickFormatter={(value) => `${value}%`}
            />

            <Tooltip
              formatter={(value) =>
                value == null
                  ? "N/A"
                  : `${Number(value).toFixed(2)}%`
              }
            />

            <Bar
              dataKey="score"
              fill="#2563eb"
              radius={[6, 6, 0, 0]}
              maxBarSize={65}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <p className="text-xs text-slate-500 mt-3">
        N/A indicates that a metric could not be calculated
        from the available labels or citations.
      </p>
    </div>
  );
}
