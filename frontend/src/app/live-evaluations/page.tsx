
"use client";

import {
  useCallback,
  useEffect,
  useState,
} from "react";
import Link from "next/link";

import {
  Activity,
  AlertTriangle,
  BarChart3,
  BrainCircuit,
  CheckCircle2,
  Clock3,
  Loader2,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

import {
  api,
  type Dataset,
  type LiveEvaluationRun,
  type LiveEvaluationRunDetail,
  type AdvancedMetricSummary,
} from "@/lib/api";

import LiveMetricCards from "@/components/LiveMetricCards";
import LiveQuestionAnalysis from "@/components/LiveQuestionAnalysis";

// ============================================
// METRIC DEFINITIONS
// ============================================

const METRIC_KEYS: {
  key: keyof Omit<
    AdvancedMetricSummary,
    "diagnosis_counts"
  >;
  label: string;
}[] = [
  {
    key: "precision_at_k",
    label: "Precision@K",
  },
  {
    key: "recall_at_k",
    label: "Recall@K",
  },
  {
    key: "reciprocal_rank",
    label: "MRR",
  },
  {
    key: "exact_match",
    label: "Exact Match",
  },
  {
    key: "citation_validity",
    label: "Citation Validity",
  },
  {
    key: "semantic_similarity",
    label: "Semantic Similarity",
  },
  {
    key: "faithfulness_score",
    label: "Faithfulness",
  },
];

const DIAGNOSIS_LABELS: Record<string, string> = {
  retrieval_failure: "Retrieval Failure",
  generation_failure: "Generation Failure",
  answer_quality_issue: "Answer Quality Issue",
  no_detected_failure: "No Detected Failure",
  insufficient_evidence: "Insufficient Evidence",
};

// ============================================
// HELPERS
// ============================================

function formatDate(value: string) {
  return new Date(value).toLocaleString();
}

function formatMetric(
  value: number | null | undefined
) {
  if (value === null || value === undefined) {
    return "N/A";
  }

  return `${(value * 100).toFixed(1)}%`;
}

function metricDelta(
  current: number | null | undefined,
  previous: number | null | undefined
) {
  if (
    current === null ||
    current === undefined ||
    previous === null ||
    previous === undefined
  ) {
    return null;
  }

  return (current - previous) * 100;
}

function getDiagnosisStyle(type: string) {
  if (type === "no_detected_failure") {
    return "border-emerald-200 bg-emerald-50 text-emerald-800";
  }

  if (
    type === "retrieval_failure" ||
    type === "generation_failure"
  ) {
    return "border-red-200 bg-red-50 text-red-800";
  }

  return "border-amber-200 bg-amber-50 text-amber-800";
}

// ============================================
// ADVANCED METRIC CARD
// ============================================

function AdvancedMetricCard({
  title,
  value,
  description,
  variant,
}: {
  title: string;
  value: number | null | undefined;
  description: string;
  variant: "blue" | "emerald";
}) {
  const styles =
    variant === "blue"
      ? "border-blue-200 bg-blue-50 text-blue-700"
      : "border-emerald-200 bg-emerald-50 text-emerald-700";

  return (
    <div className={`rounded-xl border p-5 ${styles}`}>
      <div className="flex items-center gap-2">
        {variant === "blue" ? (
          <Sparkles className="h-5 w-5" />
        ) : (
          <ShieldCheck className="h-5 w-5" />
        )}

        <h4 className="font-semibold">
          {title}
        </h4>
      </div>

      <p className="mt-4 text-3xl font-bold">
        {formatMetric(value)}
      </p>

      <p className="mt-2 text-xs opacity-80">
        {description}
      </p>

      {value != null && (
        <div className="mt-4 h-2 overflow-hidden rounded-full bg-white/70">
          <div
            className="h-full rounded-full bg-current transition-all"
            style={{
              width: `${Math.min(
                100,
                Math.max(0, value * 100)
              )}%`,
            }}
          />
        </div>
      )}
    </div>
  );
}

// ============================================
// DIAGNOSIS DISTRIBUTION
// ============================================

function DiagnosisDistribution({
  run,
}: {
  run: LiveEvaluationRunDetail;
}) {
  const counts =
    run.summary.diagnosis_counts ?? {};

  const entries = Object.entries(counts).filter(
    ([, count]) => count > 0
  );

  const evaluatedCount = entries.reduce(
    (total, [, count]) => total + count,
    0
  );

  return (
    <section className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
      <div className="mb-4 flex items-center gap-2">
        <BarChart3 className="h-5 w-5 text-blue-600" />

        <h3 className="text-lg font-semibold">
          Automatic Failure Diagnosis
        </h3>
      </div>

      {entries.length === 0 ? (
        <p className="text-sm text-gray-500">
          Diagnosis results are unavailable for
          this run. Older evaluations may not
          contain advanced metrics.
        </p>
      ) : (
        <>
          <p className="mb-5 text-sm text-gray-500">
            {evaluatedCount} question(s) classified
            using retrieval and answer-quality signals.
          </p>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {entries.map(([type, count]) => (
              <div
                key={type}
                className={`rounded-lg border p-4 ${getDiagnosisStyle(
                  type
                )}`}
              >
                <p className="text-xs font-medium">
                  {DIAGNOSIS_LABELS[type] ?? type}
                </p>

                <p className="mt-2 text-2xl font-bold">
                  {count}
                </p>

                <p className="mt-1 text-xs opacity-75">
                  {evaluatedCount > 0
                    ? `${(
                        (count / evaluatedCount) *
                        100
                      ).toFixed(1)}% of classified questions`
                    : "N/A"}
                </p>
              </div>
            ))}
          </div>

          <p className="mt-4 text-xs text-gray-500">
            These are heuristic diagnoses, not
            definitive correctness judgments.
          </p>
        </>
      )}
    </section>
  );
}

// ============================================
// CLAIM SUMMARY
// ============================================

function ClaimSummary({
  run,
}: {
  run: LiveEvaluationRunDetail;
}) {
  const evaluatedResults = run.results.filter(
    (result) => result.supported_claims != null
  );

  const supported = evaluatedResults.reduce(
    (sum, result) =>
      sum + (result.supported_claims ?? 0),
    0
  );

  const contradicted = evaluatedResults.reduce(
    (sum, result) =>
      sum + (result.contradicted_claims ?? 0),
    0
  );

  const unverifiable = evaluatedResults.reduce(
    (sum, result) =>
      sum + (result.unverifiable_claims ?? 0),
    0
  );

  const items = [
    {
      label: "Supported Claims",
      value: supported,
      style:
        "border-emerald-200 bg-emerald-50 text-emerald-800",
    },
    {
      label: "Contradicted Claims",
      value: contradicted,
      style:
        "border-red-200 bg-red-50 text-red-800",
    },
    {
      label: "Unverifiable Claims",
      value: unverifiable,
      style:
        "border-amber-200 bg-amber-50 text-amber-800",
    },
  ];

  return (
    <section className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
      <div className="mb-4 flex items-center gap-2">
        <ShieldCheck className="h-5 w-5 text-blue-600" />

        <h3 className="text-lg font-semibold">
          Faithfulness Claim Analysis
        </h3>
      </div>

      {evaluatedResults.length === 0 ? (
        <p className="text-sm text-gray-500">
          Claim-level faithfulness results are
          unavailable for this run.
        </p>
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-3">
            {items.map((item) => (
              <div
                key={item.label}
                className={`rounded-lg border p-4 ${item.style}`}
              >
                <p className="text-xs font-medium">
                  {item.label}
                </p>

                <p className="mt-2 text-3xl font-bold">
                  {item.value}
                </p>
              </div>
            ))}
          </div>

          <p className="mt-4 text-xs text-gray-500">
            Counts are produced by the local
            faithfulness judge across{" "}
            {evaluatedResults.length} evaluated
            question(s).
          </p>
        </>
      )}
    </section>
  );
}

// ============================================
// MAIN PAGE
// ============================================

export default function LiveEvaluationsPage() {
  const [datasets, setDatasets] = useState<
    Dataset[]
  >([]);

  const [runs, setRuns] = useState<
    LiveEvaluationRun[]
  >([]);

  const [datasetId, setDatasetId] = useState<
    number | null
  >(null);

  const [topK, setTopK] = useState(3);

  const [selectedRun, setSelectedRun] =
    useState<LiveEvaluationRunDetail | null>(
      null
    );

  const [compareRunId, setCompareRunId] =
    useState<number | null>(null);

  const [compareRun, setCompareRun] =
    useState<LiveEvaluationRunDetail | null>(
      null
    );

  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [selectedForCompare, setSelectedForCompare] =
    useState<number[]>([]);
  const [viewLoading, setViewLoading] =
    useState(false);

  useEffect(() => {
    if (!running) {
      setElapsedSeconds(0);
      return;
    }
    const interval = window.setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(interval);
  }, [running]);

  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // ----------------------------------------
  // LOAD DATA
  // ----------------------------------------

  const loadData = useCallback(async () => {
    try {
      setError("");

      const [datasetList, runList] =
        await Promise.all([
          api.getDatasets(),
          api.getLiveEvaluations(),
        ]);

      setDatasets(datasetList);
      setRuns(runList);

      setDatasetId((current) => {
        if (
          current !== null &&
          datasetList.some(
            (dataset) => dataset.id === current
          )
        ) {
          return current;
        }

        return datasetList.length
          ? datasetList[0].id
          : null;
      });
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to load live evaluations."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadData();
    }, 0);

    return () => window.clearTimeout(timer);
  }, [loadData]);

  // ----------------------------------------
  // RUN EVALUATION
  // ----------------------------------------

  async function handleRun() {
    if (datasetId === null || running) {
      return;
    }

    setRunning(true);
    setError("");
    setNotice("");

    try {
      const created =
        await api.runLiveEvaluation({
          dataset_id: datasetId,
          k: topK,
          relevant_chunk_ids: {},
        });

      const [detail, updatedRuns] =
        await Promise.all([
          api.getLiveEvaluation(created.id),
          api.getLiveEvaluations(),
        ]);

      setSelectedRun(detail);
      setRuns(updatedRuns);
      setCompareRun(null);
      setCompareRunId(null);

      setNotice(
        `Advanced live evaluation #${created.id} completed successfully.`
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Live evaluation failed."
      );
    } finally {
      setRunning(false);
    }
  }

  // ----------------------------------------
  // VIEW RUN
  // ----------------------------------------

  async function viewRun(runId: number) {
    setViewLoading(true);
    setError("");

    try {
      const detail =
        await api.getLiveEvaluation(runId);

      setSelectedRun(detail);
      setCompareRun(null);
      setCompareRunId(null);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to load evaluation details."
      );
    } finally {
      setViewLoading(false);
    }
  }

  // ----------------------------------------
  // COMPARE RUNS
  // ----------------------------------------

  async function handleCompare(id: number) {
    setCompareRunId(id || null);
    setCompareRun(null);

    if (!id) return;

    setViewLoading(true);
    setError("");

    try {
      const detail =
        await api.getLiveEvaluation(id);

      setCompareRun(detail);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to load comparison run."
      );
    } finally {
      setViewLoading(false);
    }
  }

  const comparableRuns = selectedRun
    ? runs.filter(
        (run) =>
          run.id !== selectedRun.id &&
          run.dataset_id ===
            selectedRun.dataset_id
      )
    : [];

  // ----------------------------------------
  // RENDER
  // ----------------------------------------

  return (
    <main className="space-y-8">
      {/* HEADER */}

      <header className="space-y-3">
        <div className="flex items-center gap-3">
          <BrainCircuit className="h-7 w-7 text-slate-900" />

          <h1 className="text-3xl font-semibold tracking-tight text-slate-950">
            Live RAG Evaluation
          </h1>
        </div>

        <p className="max-w-3xl text-sm leading-6 text-slate-500">
          Evaluate locally generated RAG answers
          with retrieval metrics, semantic
          similarity, faithfulness, and automatic
          failure diagnosis.
        </p>

        <div className="flex flex-wrap gap-2">
          <span className="rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700">
            ChromaDB Retrieval
          </span>

          <span className="rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700">
            Local Ollama
          </span>

          <span className="rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700">
            Advanced Evaluation
          </span>
        </div>
      </header>

      {/* MESSAGES */}

      {error && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700"
        >
          <AlertTriangle className="h-5 w-5 shrink-0" />
          <p>{error}</p>
        </div>
      )}

      {notice && (
        <div
          role="status"
          className="flex items-start gap-3 rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-700"
        >
          <CheckCircle2 className="h-5 w-5 shrink-0" />
          <p>{notice}</p>
        </div>
      )}

      {/* RUN EVALUATION */}

      <section className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div className="mb-5 flex items-center gap-2">
          <Activity className="h-5 w-5 text-slate-900" />

          <h2 className="text-xl font-semibold">
            Run Advanced Live Evaluation
          </h2>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          <div>
            <label
              htmlFor="live-dataset"
              className="mb-2 block text-sm font-medium"
            >
              Benchmark Dataset
            </label>

            <select
              id="live-dataset"
              value={datasetId ?? ""}
              disabled={running || loading}
              onChange={(event) =>
                setDatasetId(
                  Number(event.target.value)
                )
              }
              className="w-full rounded-lg border border-gray-300 bg-white p-3 text-gray-900"
            >
              {datasets.length === 0 && (
                <option value="">
                  No datasets available
                </option>
              )}

              {datasets.map((dataset) => (
                <option
                  key={dataset.id}
                  value={dataset.id}
                >
                  {dataset.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="live-top-k"
              className="mb-2 block text-sm font-medium"
            >
              Top-K Retrieval
            </label>

            <select
              id="live-top-k"
              value={topK}
              disabled={running}
              onChange={(event) =>
                setTopK(
                  Number(event.target.value)
                )
              }
              className="w-full rounded-lg border border-gray-300 bg-white p-3 text-gray-900"
            >
              {[1, 2, 3, 4, 5].map((value) => (
                <option
                  key={value}
                  value={value}
                >
                  {value} chunks
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-end">
            <button
              type="button"
              onClick={() => void handleRun()}
              disabled={
                running ||
                loading ||
                datasetId === null
              }
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-slate-900 px-5 py-3 font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {running ? (
                <>
                  <Loader2 className="h-5 w-5 animate-spin" />
                  Evaluating...
                </>
              ) : (
                <>
                  <Play className="h-5 w-5" />
                  Run Live Evaluation
                </>
              )}
            </button>
          </div>
        </div>

        <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-4">
          <p className="text-sm text-slate-700">
            Each benchmark question is processed
            through semantic retrieval, local
            answer generation, semantic similarity,
            faithfulness judging, and failure
            diagnosis.
          </p>

          <p className="mt-2 text-xs text-slate-500">
            Evaluations may take longer on an
            8 GB MacBook because the local model
            runs for both generation and judging.
            Saved human relevance labels are
            loaded automatically.
          </p>
        </div>

        {running && (
          <div className="mt-4 rounded-xl border border-slate-200 bg-white p-4">
            <div className="mb-3 flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-900">
                Running live evaluation pipeline...
              </span>
              <span className="font-mono text-slate-500">
                {elapsedSeconds}s elapsed
              </span>
            </div>
            <div className="grid gap-2 sm:grid-cols-4">
              {[
                "1. Retrieving chunks",
                "2. Generating answers",
                "3. Scoring faithfulness",
                "4. Diagnosing failures",
              ].map((stepLabel, idx) => {
                const activeStage = Math.min(
                  3,
                  Math.floor(elapsedSeconds / 4)
                );
                const done = idx < activeStage;
                const current = idx === activeStage;
                return (
                  <div
                    key={stepLabel}
                    className={`rounded-lg border px-3 py-2 text-xs font-medium ${
                      current
                        ? "border-slate-900 bg-slate-900 text-white"
                        : done
                          ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                          : "border-slate-200 bg-slate-50 text-slate-500"
                    }`}
                  >
                    {stepLabel}
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </section>

      {/* EVALUATION HISTORY */}

      <section className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-semibold">
            Live Evaluation History
          </h2>

          <div className="flex flex-wrap items-center gap-2">
            {selectedForCompare.length === 2 && (() => {
              const first = runs.find(
                (r) => r.id === selectedForCompare[0]
              );
              const query = new URLSearchParams({
                runs: selectedForCompare.join(","),
                ...(first
                  ? { datasetId: String(first.dataset_id) }
                  : {}),
              }).toString();

              return (
                <Link
                  href={`/optimization?${query}`}
                  className="rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  Compare Selected (2) →
                </Link>
              );
            })()}

            <button
              type="button"
              onClick={() => void loadData()}
              disabled={running || loading}
              className="flex items-center gap-2 rounded-lg border px-3 py-2 text-sm hover:bg-gray-50 disabled:opacity-50"
            >
              <RefreshCw className="h-4 w-4" />
              Refresh
            </button>
          </div>
        </div>

        {loading ? (
          <p className="text-gray-500">
            Loading evaluations...
          </p>
        ) : runs.length === 0 ? (
          <p className="text-gray-500">
            No live evaluations yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b bg-slate-50">
                <tr>
                  <th className="w-10 p-3">
                    <span className="sr-only">Compare</span>
                  </th>
                  <th className="p-3">Run</th>
                  <th className="p-3">Dataset</th>
                  <th className="p-3">Model</th>
                  <th className="p-3">Top-K</th>
                  <th className="p-3">Questions</th>
                  <th className="p-3">
                    Similarity
                  </th>
                  <th className="p-3">
                    Faithfulness
                  </th>
                  <th className="p-3">Date</th>
                  <th className="p-3">Action</th>
                </tr>
              </thead>

              <tbody>
                {runs.map((run) => (
                  <tr
                    key={run.id}
                    className={`border-b hover:bg-slate-50 ${
                      selectedRun?.id === run.id
                        ? "bg-slate-100"
                        : ""
                    }`}
                  >
                    <td className="p-3">
                      <input
                        type="checkbox"
                        aria-label={`Select run ${run.id} for comparison`}
                        checked={selectedForCompare.includes(run.id)}
                        onChange={(event) => {
                          setSelectedForCompare((prev) => {
                            if (event.target.checked) {
                              return [...prev.slice(-1), run.id];
                            }
                            return prev.filter((id) => id !== run.id);
                          });
                        }}
                        className="h-4 w-4 accent-slate-900"
                      />
                    </td>
                    <td className="p-3 font-semibold">
                      #{run.id}
                    </td>

                    <td className="p-3">
                      {datasets.find(
                        (dataset) =>
                          dataset.id ===
                          run.dataset_id
                      )?.name ??
                        `Dataset ${run.dataset_id}`}
                    </td>

                    <td className="p-3">
                      {run.model}
                    </td>

                    <td className="p-3">
                      {run.k}
                    </td>

                    <td className="p-3">
                      {run.example_count}
                    </td>

                    <td className="p-3 font-medium">
                      {formatMetric(
                        run.summary
                          .semantic_similarity
                      )}
                    </td>

                    <td className="p-3 font-medium">
                      {formatMetric(
                        run.summary
                          .faithfulness_score
                      )}
                    </td>

                    <td className="whitespace-nowrap p-3">
                      {formatDate(
                        run.created_at
                      )}
                    </td>

                    <td className="p-3">
                      <button
                        type="button"
                        disabled={viewLoading}
                        onClick={() =>
                          void viewRun(run.id)
                        }
                        className="font-medium text-slate-900 hover:underline disabled:opacity-50"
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
      </section>

      {/* SELECTED RUN */}

      {selectedRun && (
        <section className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-2xl font-bold text-gray-900">
                Live Run #{selectedRun.id}
              </h2>

              <p className="mt-1 text-sm text-gray-500">
                {selectedRun.model}
                {" · "}
                {selectedRun.example_count}
                {" questions · "}
                Top-{selectedRun.k}
                {" · "}
                {formatDate(
                  selectedRun.created_at
                )}
              </p>
            </div>

            <span className="rounded-full bg-slate-100 px-3 py-2 text-xs font-semibold text-slate-800">
              Saved Evaluation
            </span>
          </div>

          {/* TOKEN & CONTEXT FOOTPRINT */}

          {selectedRun.results.length > 0 && (() => {
            const totalContextWords = selectedRun.results.reduce(
              (acc, r) =>
                acc +
                r.retrieved_contexts.reduce(
                  (cAcc, ctx) =>
                    cAcc + (ctx.text?.split(/\s+/).filter(Boolean).length ?? 0),
                  0
                ),
              0
            );
            const totalAnswerWords = selectedRun.results.reduce(
              (acc, r) =>
                acc +
                (r.generated_answer?.split(/\s+/).filter(Boolean).length ?? 0),
              0
            );
            const avgContextTokens = Math.round(
              (totalContextWords / selectedRun.results.length) * 1.3
            );
            const avgAnswerTokens = Math.round(
              (totalAnswerWords / selectedRun.results.length) * 1.3
            );

            return (
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <p className="text-xs font-medium text-slate-500">
                    Avg Context Footprint
                  </p>
                  <p className="mt-1 text-xl font-semibold text-slate-900">
                    ~{avgContextTokens} tokens
                  </p>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Per question retrieved input
                  </p>
                </div>

                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <p className="text-xs font-medium text-slate-500">
                    Avg Answer Length
                  </p>
                  <p className="mt-1 text-xl font-semibold text-slate-900">
                    ~{avgAnswerTokens} tokens
                  </p>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Per generated response
                  </p>
                </div>

                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <p className="text-xs font-medium text-slate-500">
                    Est. Run Token Volume
                  </p>
                  <p className="mt-1 text-xl font-semibold text-slate-900">
                    ~{(avgContextTokens + avgAnswerTokens) * selectedRun.results.length}
                  </p>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Across {selectedRun.results.length} questions
                  </p>
                </div>
              </div>
            );
          })()}

          {/* EXISTING RETRIEVAL METRICS */}

          <LiveMetricCards
            summary={selectedRun.summary}
          />

          {/* ADVANCED METRICS */}

          <section>
            <div className="mb-4 flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-slate-900" />

              <h3 className="text-xl font-semibold">
                Advanced Answer Quality
              </h3>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <AdvancedMetricCard
                title="Semantic Similarity"
                value={
                  selectedRun.summary
                    .semantic_similarity
                }
                description="Average embedding similarity between generated and reference answers."
                variant="blue"
              />

              <AdvancedMetricCard
                title="Faithfulness"
                value={
                  selectedRun.summary
                    .faithfulness_score
                }
                description="Average support score assigned by the local faithfulness judge."
                variant="emerald"
              />
            </div>
          </section>

          {/* DIAGNOSIS DISTRIBUTION */}

          <DiagnosisDistribution
            run={selectedRun}
          />

          {/* CLAIM COUNTS */}

          <ClaimSummary run={selectedRun} />

          {/* RUN COMPARISON */}

          <section className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
            <h3 className="mb-4 text-lg font-semibold">
              Compare Live Runs
            </h3>

            <select
              value={compareRunId ?? ""}
              disabled={viewLoading}
              onChange={(event) =>
                void handleCompare(
                  Number(event.target.value)
                )
              }
              className="w-full max-w-md rounded-lg border border-gray-300 bg-white p-3 text-gray-900"
            >
              <option value="">
                Select another run
              </option>

              {comparableRuns.map((run) => (
                <option
                  key={run.id}
                  value={run.id}
                >
                  Run #{run.id} · Top-{run.k} ·{" "}
                  {run.model}
                </option>
              ))}
            </select>

            {viewLoading && (
              <p className="mt-3 flex items-center gap-2 text-sm text-gray-500">
                <Loader2 className="h-4 w-4 animate-spin" />
                Loading run...
              </p>
            )}

            {compareRun && (
              <div className="mt-5 overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b bg-gray-50">
                      <th className="p-3">
                        Metric
                      </th>

                      <th className="p-3">
                        Run #{selectedRun.id}
                      </th>

                      <th className="p-3">
                        Run #{compareRun.id}
                      </th>

                      <th className="p-3">
                        Difference
                      </th>
                    </tr>
                  </thead>

                  <tbody>
                    {METRIC_KEYS.map(
                      (metric) => {
                        const current =
                          selectedRun.summary[
                            metric.key
                          ];

                        const previous =
                          compareRun.summary[
                            metric.key
                          ];

                        const delta =
                          metricDelta(
                            current,
                            previous
                          );

                        return (
                          <tr
                            key={metric.key}
                            className="border-b"
                          >
                            <td className="p-3 font-medium">
                              {metric.label}
                            </td>

                            <td className="p-3">
                              {formatMetric(
                                current
                              )}
                            </td>

                            <td className="p-3">
                              {formatMetric(
                                previous
                              )}
                            </td>

                            <td className="p-3">
                              {delta === null
                                ? "N/A"
                                : `${
                                    delta > 0
                                      ? "+"
                                      : ""
                                  }${delta.toFixed(
                                    1
                                  )} pp`}
                            </td>
                          </tr>
                        );
                      }
                    )}
                  </tbody>
                </table>

                <p className="mt-3 text-xs leading-5 text-gray-500">
                  Differences are shown in
                  percentage points (pp), with
                  the selected run minus the
                  comparison run. Scores may not
                  be directly comparable when
                  retrieval settings, relevance
                  labels, document versions, or
                  judge behavior differ.
                </p>
              </div>
            )}
          </section>

          {/* QUESTION ANALYSIS */}

          <section>
            <div className="mb-4 flex items-center gap-2">
              <BrainCircuit className="h-5 w-5 text-blue-600" />

              <h3 className="text-xl font-semibold">
                Question-Level Analysis
              </h3>
            </div>

            <p className="mb-4 text-sm text-gray-500">
              Expand a question to inspect
              generated answers, reference
              answers, evidence, faithfulness
              claims, diagnosis, and
              recommendations.
            </p>

            <LiveQuestionAnalysis
              results={selectedRun.results}
            />
          </section>

          {/* LIMITATIONS */}

          <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4">
            <AlertTriangle className="h-5 w-5 shrink-0 text-amber-700" />

            <p className="text-sm leading-6 text-amber-900">
              Automated evaluation provides
              diagnostic signals rather than
              guaranteed factual correctness.
              Semantic similarity can miss
              numerical contradictions, and
              the local faithfulness judge may
              misclassify claims. Review
              important answers against
              retrieved source documents.
            </p>
          </div>

          <div className="flex items-center gap-2 text-xs text-gray-500">
            <Clock3 className="h-4 w-4" />
            Evaluation data is loaded from
            saved backend results.
          </div>
        </section>
      )}
    </main>
  );
}
