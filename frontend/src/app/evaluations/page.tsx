
"use client";

import { useEffect, useState } from "react";

import {
  api,
  Dataset,
  DatasetDetail,
  EvaluationRun,
  EvaluationRunDetail,
} from "@/lib/api";

import EvaluationChart from "@/components/EvaluationChart";
import EvaluationDetails from "@/components/EvaluationDetails";

function formatMetric(value: number | null) {
  return value === null
    ? "N/A"
    : `${(value * 100).toFixed(1)}%`;
}

export default function EvaluationsPage() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [runs, setRuns] = useState<EvaluationRun[]>([]);

  const [datasetId, setDatasetId] = useState("");
  const [k, setK] = useState(3);

  const [selectedRun, setSelectedRun] =
    useState<EvaluationRunDetail | null>(null);

  const [selectedDataset, setSelectedDataset] =
    useState<DatasetDetail | null>(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function loadData() {
    const [d, r] = await Promise.all([
      api.getDatasets(),
      api.getEvaluations(),
    ]);

    setDatasets(d);
    setRuns(r);
  }

  useEffect(() => {
    Promise.all([
      api.getDatasets(),
      api.getEvaluations(),
    ])
      .then(([d, r]) => {
        setDatasets(d);
        setRuns(r);
      })
      .catch((err: Error) => {
        setError(err.message);
      });
  }, []);

  async function viewRun(runId: number) {
    setLoading(true);
    setError("");

    try {
      const run = await api.getEvaluation(runId);
      const dataset = await api.getDataset(run.dataset_id);

      setSelectedRun(run);
      setSelectedDataset(dataset);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to load evaluation details"
      );
    } finally {
      setLoading(false);
    }
  }

  async function runEvaluation() {
    if (!datasetId || k < 1 || k > 100) return;

    setLoading(true);
    setError("");

    try {
      const created = await api.runEvaluation(
        Number(datasetId),
        k
      );

      await loadData();
      await viewRun(created.id);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Evaluation failed"
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-bold">
          Evaluations
        </h1>
        <p className="text-slate-500 mt-2">
          Run evaluations, visualize metrics and diagnose failures.
        </p>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 p-4 rounded-xl">
          {error}
        </div>
      )}

      <div className="bg-white border rounded-2xl p-6 space-y-4">
        <h2 className="text-xl font-semibold">
          Run New Evaluation
        </h2>

        <select
          value={datasetId}
          onChange={(e) => setDatasetId(e.target.value)}
          className="w-full border rounded-lg p-3"
        >
          <option value="">Select dataset</option>

          {datasets.map((dataset) => (
            <option key={dataset.id} value={dataset.id}>
              {dataset.name}
            </option>
          ))}
        </select>

        <div>
          <label className="block text-sm mb-2">
            Top K
          </label>

          <input
            type="number"
            min={1}
            max={100}
            value={k}
            onChange={(e) => setK(Number(e.target.value))}
            className="border rounded-lg p-3 w-32"
          />
        </div>

        <button
          onClick={runEvaluation}
          disabled={
            loading || !datasetId || !Number.isInteger(k) ||
            k < 1 || k > 100
          }
          className="bg-slate-900 hover:bg-slate-800 text-white px-5 py-3 rounded-lg disabled:opacity-50"
        >
          {loading ? "Processing..." : "Run Evaluation"}
        </button>
      </div>

      <div className="bg-white border rounded-2xl p-6">
        <h2 className="text-xl font-semibold mb-5">
          Evaluation History
        </h2>

        {runs.length === 0 ? (
          <p className="text-slate-500">
            No evaluation runs available.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="border-b text-sm text-slate-500">
                  <th className="py-3">Run</th>
                  <th>Dataset</th>
                  <th>Precision@K</th>
                  <th>Recall@K</th>
                  <th>Exact Match</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {runs.map((run) => (
                  <tr
                    key={run.id}
                    className="border-b border-slate-100"
                  >
                    <td className="py-4">#{run.id}</td>
                    <td>{run.dataset_id}</td>
                    <td>
                      {formatMetric(
                        run.summary.precision_at_k
                      )}
                    </td>
                    <td>
                      {formatMetric(
                        run.summary.recall_at_k
                      )}
                    </td>
                    <td>
                      {formatMetric(
                        run.summary.exact_match
                      )}
                    </td>
                    <td>
                      <button
                        onClick={() => viewRun(run.id)}
                        disabled={loading}
                        className="text-slate-900 font-medium hover:underline disabled:opacity-50"
                      >
                        View Results
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selectedRun && selectedDataset && (
        <div className="space-y-6">
          <div className="bg-white border rounded-2xl p-6">
            <h2 className="text-xl font-semibold">
              Evaluation Run #{selectedRun.id}
            </h2>

            <p className="text-slate-500 mt-2">
              Dataset: {selectedDataset.name}
            </p>

            <p className="text-slate-500">
              Examples: {selectedRun.example_count}
              {" · "}Top K: {selectedRun.k}
            </p>
          </div>

          <EvaluationChart
            summary={selectedRun.summary}
          />

          <EvaluationDetails
            run={selectedRun}
            dataset={selectedDataset}
          />
        </div>
      )}
    </div>
  );
}
