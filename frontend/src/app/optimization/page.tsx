
"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  Loader2,
  RefreshCw,
  Trophy,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  api,
  type Dataset,
  type LiveEvaluationRun,
  type OptimizationComparison,
  type OptimizationRun,
} from "@/lib/api";

import DownloadOptimizationReport from "@/components/DownloadOptimizationReport";

function percent(value: number | null | undefined) {
  return value === null || value === undefined
    ? "N/A"
    : `${(value * 100).toFixed(1)}%`;
}

export default function OptimizationPage() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [runs, setRuns] = useState<LiveEvaluationRun[]>([]);
  const [datasetId, setDatasetId] = useState<number | null>(
    null
  );
  const [selectedIds, setSelectedIds] = useState<number[]>(
    []
  );
  const [comparison, setComparison] =
    useState<OptimizationComparison | null>(null);
  const [loading, setLoading] = useState(true);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const [datasetList, runList] = await Promise.all([
        api.getDatasets(),
        api.getLiveEvaluations(),
      ]);

      setDatasets(datasetList);
      setRuns(runList);

      const params =
        typeof window !== "undefined"
          ? new URLSearchParams(window.location.search)
          : null;
      const paramDatasetId = params?.get("datasetId")
        ? Number(params.get("datasetId"))
        : null;
      const paramRunIds = params?.get("runs")
        ? params
            .get("runs")!
            .split(",")
            .map((v) => Number(v))
            .filter((v) => !Number.isNaN(v))
        : [];

      const nextDatasetId =
        paramDatasetId !== null &&
        datasetList.some((item) => item.id === paramDatasetId)
          ? paramDatasetId
          : datasetId !== null &&
              datasetList.some((item) => item.id === datasetId)
            ? datasetId
            : datasetList[0]?.id ?? null;

      setDatasetId(nextDatasetId);

      const datasetRuns = runList
        .filter((run) => run.dataset_id === nextDatasetId)
        .sort((a, b) => b.id - a.id)
        .map((run) => run.id);

      const validParamRuns = paramRunIds.filter((id) =>
        datasetRuns.includes(id)
      );

      setSelectedIds(
        validParamRuns.length > 0 ? validParamRuns : datasetRuns
      );

      setComparison(null);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to load optimization data."
      );
    } finally {
      setLoading(false);
    }
  }, [datasetId]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadData();
    }, 0);

    return () => window.clearTimeout(timer);
  }, [loadData]);

  const availableRuns = useMemo(
    () =>
      runs
        .filter((run) => run.dataset_id === datasetId)
        .sort((a, b) => b.id - a.id),
    [runs, datasetId]
  );

  function changeDataset(nextId: number) {
    setDatasetId(nextId);

    setSelectedIds(
      runs
        .filter((run) => run.dataset_id === nextId)
        .sort((a, b) => b.id - a.id)
        .map((run) => run.id)
    );

    setComparison(null);
    setError("");
  }

  function toggleRun(id: number) {
    setSelectedIds((current) =>
      current.includes(id)
        ? current.filter((item) => item !== id)
        : [...current, id]
    );

    setComparison(null);
  }

  async function compareRuns() {
    if (datasetId === null || selectedIds.length === 0) {
      return;
    }

    setComparing(true);
    setError("");

    try {
      const result = await api.compareOptimizationRuns(
        datasetId,
        selectedIds
      );

      setComparison(result);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Comparison failed."
      );
    } finally {
      setComparing(false);
    }
  }

  const chartData = useMemo(
    () =>
      comparison?.runs.map((run) => ({
        name: `Run #${run.run_id} (K=${run.k})`,
        precision:
          run.metrics.precision_at_k === null
            ? null
            : run.metrics.precision_at_k * 100,
        recall:
          run.metrics.recall_at_k === null
            ? null
            : run.metrics.recall_at_k * 100,
        semantic:
          run.metrics.semantic_similarity === null
            ? null
            : run.metrics.semantic_similarity * 100,
        faithfulness:
          run.metrics.faithfulness_score === null
            ? null
            : run.metrics.faithfulness_score * 100,
      })) ?? [],
    [comparison]
  );

  const bestRun: OptimizationRun | null =
    comparison?.recommendation
      ? comparison.runs.find(
          (run) =>
            run.run_id ===
            comparison.recommendation?.run_id
        ) ?? null
      : null;

  return (
    <main className="space-y-8">
      <header>
        <div className="flex items-center gap-3">
          <BarChart3 className="h-7 w-7 text-slate-900" />
          <h1 className="text-3xl font-semibold tracking-tight text-slate-950">
            RAG Optimization Studio
          </h1>
        </div>

        <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-500">
          Compare saved RAG evaluations, identify tradeoffs,
          and select promising retrieval configurations.
        </p>
      </header>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-4 text-red-700"
        >
          {error}
        </div>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="mb-5 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-slate-900">
            Select Evaluation Runs
          </h2>

          <button
            onClick={() => void loadData()}
            disabled={loading || comparing}
            className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
        </div>

        {loading ? (
          <div className="flex items-center gap-2 text-gray-500">
            <Loader2 className="h-5 w-5 animate-spin" />
            Loading...
          </div>
        ) : (
          <>
            <label
              htmlFor="optimization-dataset"
              className="mb-2 block text-sm font-medium"
            >
              Benchmark Dataset
            </label>

            <select
              id="optimization-dataset"
              value={datasetId ?? ""}
              disabled={loading || comparing}
              onChange={(event) =>
                changeDataset(Number(event.target.value))
              }
              className="mb-5 w-full max-w-lg rounded-lg border border-gray-300 bg-white p-3"
            >
              {datasets.map((dataset) => (
                <option key={dataset.id} value={dataset.id}>
                  {dataset.name}
                </option>
              ))}
            </select>

            {availableRuns.length === 0 ? (
              <p className="text-gray-500">
                No saved live evaluation runs for this dataset.
              </p>
            ) : (
              <div className="space-y-3">
                {availableRuns.map((run) => (
                  <label
                    key={run.id}
                    className="flex cursor-pointer flex-wrap items-center justify-between gap-3 rounded-lg border p-4 hover:bg-gray-50"
                  >
                    <div className="flex items-center gap-3">
                      <input
                        type="checkbox"
                        checked={selectedIds.includes(run.id)}
                        disabled={loading || comparing}
                        onChange={() => toggleRun(run.id)}
                        className="h-4 w-4 accent-blue-600"
                      />

                      <div>
                        <p className="font-semibold">
                          Run #{run.id} · Top-{run.k}
                        </p>

                        <p className="text-sm text-gray-500">
                          {run.model} · {run.example_count} questions
                        </p>
                      </div>
                    </div>

                    <span className="text-sm text-gray-500">
                      {new Date(run.created_at).toLocaleString()}
                    </span>
                  </label>
                ))}
              </div>
            )}

            <button
              onClick={() => void compareRuns()}
              disabled={
                comparing ||
                selectedIds.length === 0 ||
                datasetId === null
              }
              className="mt-5 flex items-center gap-2 rounded-lg bg-slate-900 px-5 py-3 font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {comparing ? (
                <Loader2 className="h-5 w-5 animate-spin" />
              ) : (
                <Activity className="h-5 w-5" />
              )}

              Compare {selectedIds.length} Runs
            </button>

            <div className="mt-4">
              <DownloadOptimizationReport
                datasetId={datasetId}
                runIds={selectedIds}
                disabled={loading || comparing}
              />
            </div>
          </>
        )}
      </section>

      {comparison && (
        <>
          <section className="grid gap-4 md:grid-cols-3">
            <div className="rounded-xl border bg-white p-5">
              <p className="text-sm text-gray-500">
                Runs Compared
              </p>

              <p className="mt-2 text-3xl font-bold">
                {comparison.run_count}
              </p>
            </div>

            <div className="rounded-xl border bg-white p-5">
              <p className="text-sm text-gray-500">
                Complete Metric Coverage
              </p>

              <p className="mt-2 text-3xl font-bold">
                {
                  comparison.runs.filter(
                    (run) => run.metric_coverage === 1
                  ).length
                }
                /{comparison.run_count}
              </p>
            </div>

            <div className="rounded-xl border bg-white p-5">
              <p className="text-sm text-gray-500">
                Comparison Readiness
              </p>

              <div className="mt-3 flex items-center gap-2">
                {comparison.comparable ? (
                  <CheckCircle2 className="text-green-600" />
                ) : (
                  <AlertTriangle className="text-amber-600" />
                )}

                <span className="font-semibold">
                  {comparison.comparable
                    ? "Metrics compatible"
                    : "Limited comparability"}
                </span>
              </div>
            </div>
          </section>

          <section className="rounded-xl border bg-white p-6">
            <h2 className="mb-5 text-xl font-semibold">
              Quality Metrics Comparison
            </h2>

            <div className="h-96 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" />

                  <XAxis
                    dataKey="name"
                    tick={{ fontSize: 11 }}
                  />

                  <YAxis domain={[0, 100]} />

                  <Tooltip
                    formatter={(value) =>
                      `${Number(value).toFixed(1)}%`
                    }
                  />

                  <Legend />

                  <Bar
                    dataKey="precision"
                    name="Precision"
                    fill="#2563eb"
                  />

                  <Bar
                    dataKey="recall"
                    name="Recall"
                    fill="#16a34a"
                  />

                  <Bar
                    dataKey="semantic"
                    name="Semantic"
                    fill="#9333ea"
                  />

                  <Bar
                    dataKey="faithfulness"
                    name="Faithfulness"
                    fill="#f59e0b"
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section className="rounded-xl border bg-white p-6">
            <h2 className="mb-4 text-xl font-semibold">
              Detailed Comparison
            </h2>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="p-3">Run</th>
                    <th className="p-3">Top-K</th>
                    <th className="p-3">Precision</th>
                    <th className="p-3">Recall</th>
                    <th className="p-3">Semantic</th>
                    <th className="p-3">Faithfulness</th>
                    <th className="p-3">Quality Score</th>
                    <th className="p-3">Coverage</th>
                  </tr>
                </thead>

                <tbody>
                  {comparison.runs.map((run) => (
                    <tr key={run.run_id} className="border-t">
                      <td className="p-3 font-medium">
                        #{run.run_id}
                      </td>

                      <td className="p-3">{run.k}</td>

                      <td className="p-3">
                        {percent(run.metrics.precision_at_k)}
                      </td>

                      <td className="p-3">
                        {percent(run.metrics.recall_at_k)}
                      </td>

                      <td className="p-3">
                        {percent(
                          run.metrics.semantic_similarity
                        )}
                      </td>

                      <td className="p-3">
                        {percent(
                          run.metrics.faithfulness_score
                        )}
                      </td>

                      <td className="p-3 font-semibold">
                        {percent(run.quality_score)}
                      </td>

                      <td className="p-3">
                        {percent(run.metric_coverage)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {bestRun && comparison.recommendation && (
            <section className="rounded-xl border border-green-200 bg-green-50 p-6">
              <div className="flex items-center gap-2">
                <Trophy className="h-6 w-6 text-green-700" />

                <h2 className="text-xl font-semibold text-green-900">
                  Provisional Recommendation
                </h2>
              </div>

              <p className="mt-3 text-lg font-semibold">
                Run #{bestRun.run_id} · Top-{bestRun.k}
              </p>

              <p className="mt-1 text-gray-700">
                Weighted quality score:{" "}
                {percent(bestRun.quality_score)}
              </p>

              <p className="mt-3 text-sm text-gray-700">
                {comparison.recommendation.reason}
              </p>
            </section>
          )}

          {comparison.warnings.length > 0 && (
            <section className="rounded-xl border border-amber-200 bg-amber-50 p-6">
              <div className="mb-3 flex items-center gap-2">
                <AlertTriangle className="text-amber-700" />

                <h2 className="font-semibold">
                  Comparison Limitations
                </h2>
              </div>

              <ul className="list-disc space-y-2 pl-5 text-sm">
                {comparison.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            </section>
          )}

          <p className="text-xs text-gray-500">
            Weighted quality scores are experimental
            heuristics. The recommendation is provisional,
            and saved runs may differ in document versions,
            relevance labels, or evaluation conditions.
          </p>
        </>
      )}
    </main>
  );
}
