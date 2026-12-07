
"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";

import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Database,
  Loader2,
  RefreshCw,
  Save,
} from "lucide-react";

import {
  api,
  type Dataset,
  type RelevanceLabelingDataset,
} from "@/lib/api";


export default function RelevancePage() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);

  const [datasetId, setDatasetId] =
    useState<number | null>(null);

  const [labelingData, setLabelingData] =
    useState<RelevanceLabelingDataset | null>(null);

  const [questionIndex, setQuestionIndex] = useState(0);

  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  const [loading, setLoading] = useState(true);
  const [datasetLoading, setDatasetLoading] = useState(false);
  const [saving, setSaving] = useState(false);

  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [dirty, setDirty] = useState(false);


  const loadLabelingData = useCallback(
    async (id: number) => {
      setDatasetLoading(true);
      setError("");
      setNotice("");

      try {
        const data = await api.getRelevanceDataset(id);

        setLabelingData(data);
        setQuestionIndex(0);

        const first = data.examples[0];

        setSelectedIds(
          first ? [...first.relevant_chunk_ids] : []
        );

        setDirty(false);
      } catch (err) {
        setLabelingData(null);

        setError(
          err instanceof Error
            ? err.message
            : "Could not load relevance data."
        );
      } finally {
        setDatasetLoading(false);
      }
    },
    []
  );


  const loadDatasets = useCallback(async () => {
    try {
      setError("");

      const result = await api.getDatasets();
      const firstId = result[0]?.id ?? null;

      setDatasets(result);
      setDatasetId(firstId);

      if (firstId !== null) {
        await loadLabelingData(firstId);
      } else {
        setLabelingData(null);
        setSelectedIds([]);
        setQuestionIndex(0);
        setDirty(false);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not load datasets."
      );
    } finally {
      setLoading(false);
    }
  }, [loadLabelingData]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadDatasets();
    }, 0);

    return () => window.clearTimeout(timer);
  }, [loadDatasets]);


  const examples = labelingData?.examples ?? [];
  const currentExample = examples[questionIndex];

  const savedCount = examples.filter(
    (example) =>
      example.labels_saved && example.labels_current
  ).length;

  const allSaved =
    examples.length > 0 &&
    savedCount === examples.length;


  function changeQuestion(nextIndex: number) {
    if (
      nextIndex < 0 ||
      nextIndex >= examples.length ||
      saving
    ) {
      return;
    }

    if (dirty) {
      const confirmed = window.confirm(
        "You have unsaved labels. Discard your changes?"
      );

      if (!confirmed) return;
    }

    const nextExample = examples[nextIndex];

    setQuestionIndex(nextIndex);
    setSelectedIds([
      ...nextExample.relevant_chunk_ids,
    ]);

    setDirty(false);
    setNotice("");
    setError("");
  }


  function changeDataset(nextId: number) {
    if (
      nextId === datasetId ||
      loading ||
      datasetLoading ||
      saving
    ) {
      return;
    }

    if (dirty) {
      const confirmed = window.confirm(
        "You have unsaved labels. Discard your changes?"
      );

      if (!confirmed) return;
    }

    setLabelingData(null);
    setDatasetId(nextId);
    setQuestionIndex(0);
    setSelectedIds([]);
    setDirty(false);
    setNotice("");

    void loadLabelingData(nextId);
  }


  function toggleChunk(
    chunkId: string,
    checked: boolean
  ) {
    setSelectedIds((previous) => {
      if (checked) {
        return previous.includes(chunkId)
          ? previous
          : [...previous, chunkId];
      }

      return previous.filter(
        (id) => id !== chunkId
      );
    });

    setDirty(true);
    setNotice("");
  }


  async function saveLabels() {
    if (!currentExample || saving) return;

    if (currentExample.chunks.length === 0) {
      setError(
        "No document chunks found. Upload a document first."
      );
      return;
    }

    setSaving(true);
    setError("");
    setNotice("");

    try {
      const relevantIds = currentExample.chunks
        .filter((chunk) =>
          selectedIds.includes(chunk.vector_id)
        )
        .map((chunk) => chunk.vector_id);

      const reviewedIds = currentExample.chunks.map(
        (chunk) => chunk.vector_id
      );

      await api.saveRelevanceLabels(
        currentExample.example_id,
        {
          relevant_chunk_ids: relevantIds,
          reviewed_chunk_ids: reviewedIds,
        }
      );

      if (datasetId !== null) {
        const updated = await api.getRelevanceDataset(
          datasetId
        );

        setLabelingData(updated);

        const updatedExample =
          updated.examples.find(
            (example) =>
              example.example_id ===
              currentExample.example_id
          );

        if (updatedExample) {
          const updatedIndex =
            updated.examples.findIndex(
              (example) =>
                example.example_id ===
                currentExample.example_id
            );

          setQuestionIndex(updatedIndex);
          setSelectedIds([
            ...updatedExample.relevant_chunk_ids,
          ]);
        }
      }

      setDirty(false);
      setNotice(
        "Relevance labels saved successfully."
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to save labels."
      );
    } finally {
      setSaving(false);
    }
  }


  function handleRefresh() {
    if (datasetId === null) return;

    if (dirty) {
      const confirmed = window.confirm(
        "Discard unsaved changes and reload?"
      );

      if (!confirmed) return;
    }

    void loadLabelingData(datasetId);
  }

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable)
      ) {
        return;
      }

      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "s") {
        event.preventDefault();
        if (!saving && currentExample && currentExample.chunks.length > 0) {
          void saveLabels();
        }
        return;
      }

      if (event.key === "ArrowLeft" && questionIndex > 0 && !saving) {
        event.preventDefault();
        changeQuestion(questionIndex - 1);
      } else if (
        event.key === "ArrowRight" &&
        questionIndex < examples.length - 1 &&
        !saving
      ) {
        event.preventDefault();
        changeQuestion(questionIndex + 1);
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
    };
  });


  return (
    <main className="space-y-8">
      <header>
        <div className="flex items-center gap-3">
          <BookOpen className="h-7 w-7 text-slate-900" />

          <h1 className="text-3xl font-semibold tracking-tight text-slate-950">
            Retrieval Relevance Labeling
          </h1>
        </div>

        <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-500">
          Review document chunks and create human
          relevance labels for your RAG benchmark.
        </p>
      </header>


      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}


      {notice && (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-700"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}


      <section className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="w-full max-w-md">
            <label
              htmlFor="relevance-dataset"
              className="mb-2 block text-sm font-semibold"
            >
              Select Benchmark Dataset
            </label>

            <select
              id="relevance-dataset"
              value={datasetId ?? ""}
              disabled={loading || datasetLoading || saving}
              onChange={(event) =>
                changeDataset(
                  Number(event.target.value)
                )
              }
              className="w-full rounded-lg border border-gray-300 bg-white p-3 text-gray-900"
            >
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

          <button
            onClick={handleRefresh}
            disabled={
              datasetLoading ||
              saving ||
              datasetId === null
            }
            className="flex items-center gap-2 rounded-lg border px-4 py-3 text-sm hover:bg-gray-50 disabled:opacity-50"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
        </div>
      </section>


      {(loading || datasetLoading) && (
        <div className="flex items-center gap-3 rounded-xl border bg-white p-6 text-gray-600">
          <Loader2 className="h-5 w-5 animate-spin" />
          Loading relevance data...
        </div>
      )}


      {!loading &&
        !datasetLoading &&
        datasets.length === 0 && (
          <section className="rounded-xl border bg-white p-6">
            <p className="text-gray-600">
              No datasets found. Create a benchmark
              dataset before labeling.
            </p>
          </section>
        )}


      {!datasetLoading &&
        labelingData &&
        examples.length === 0 && (
          <section className="rounded-xl border bg-white p-6">
            <p className="text-gray-600">
              This dataset has no evaluation questions.
              Import examples first.
            </p>
          </section>
        )}


      {!datasetLoading &&
        currentExample && (
          <>
            <section className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-xl font-semibold">
                    Labeling Progress
                  </h2>

                  <p className="mt-1 text-sm text-gray-500">
                    {savedCount} of {examples.length} questions
                    have current saved labels.
                  </p>
                </div>

                <span
                  className={
                    allSaved
                      ? "rounded-full bg-green-100 px-3 py-1 text-sm font-medium text-green-700"
                      : "rounded-full bg-blue-100 px-3 py-1 text-sm font-medium text-blue-700"
                  }
                >
                  {allSaved
                    ? "All questions labeled"
                    : "Labeling in progress"}
                </span>
              </div>

              <div className="h-3 overflow-hidden rounded-full bg-gray-100">
                <div
                  className="h-full rounded-full bg-slate-900 transition-all"
                  style={{
                    width: `${
                      examples.length
                        ? (savedCount / examples.length) * 100
                        : 0
                    }%`,
                  }}
                />
              </div>
            </section>


            <section className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
              <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-xl font-semibold">
                  Question {questionIndex + 1} of{" "}
                  {examples.length}
                </h2>

                <span
                  className={
                    currentExample.labels_current
                      ? "rounded-full bg-green-100 px-3 py-1 text-xs font-semibold text-green-700"
                      : "rounded-full bg-amber-100 px-3 py-1 text-xs font-semibold text-amber-700"
                  }
                >
                  {currentExample.labels_current
                    ? "Labels current"
                    : currentExample.labels_saved
                    ? "Labels outdated"
                    : "Not labeled"}
                </span>
              </div>

              <div className="space-y-4">
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-5">
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-600">
                    Benchmark Question
                  </p>

                  <p className="text-lg font-semibold text-gray-900">
                    {currentExample.question}
                  </p>
                </div>

                <div className="rounded-lg bg-gray-50 p-5">
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-gray-600">
                    Reference Answer
                  </p>

                  <p className="whitespace-pre-wrap text-gray-800">
                    {currentExample.reference_answer}
                  </p>
                </div>
              </div>
            </section>


            <section className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
              <div className="mb-5">
                <div className="flex items-center gap-2">
                  <Database className="h-5 w-5 text-slate-900" />

                  <h2 className="text-xl font-semibold">
                    Review Document Chunks
                  </h2>
                </div>

                <p className="mt-2 text-sm text-gray-600">
                  Read every chunk and select those
                  containing information relevant to
                  the benchmark question.
                </p>
              </div>


              {currentExample.chunks.length === 0 ? (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
                  No document chunks available for this
                  project. Upload documents before labeling.
                </div>
              ) : (
                <div className="space-y-4">
                  {currentExample.chunks.map(
                    (chunk, index) => {
                      const checked =
                        selectedIds.includes(
                          chunk.vector_id
                        );

                      return (
                        <label
                          key={chunk.vector_id}
                          className={`block cursor-pointer rounded-xl border p-5 transition-colors ${
                            checked
                              ? "border-slate-900 bg-slate-50"
                              : "border-gray-200 bg-white hover:border-slate-400"
                          }`}
                        >
                          <div className="flex items-start gap-3">
                            <input
                              type="checkbox"
                              checked={checked}
                              disabled={saving}
                              onChange={(event) =>
                                toggleChunk(
                                  chunk.vector_id,
                                  event.target.checked
                                )
                              }
                              className="mt-1 h-5 w-5 accent-slate-900"
                            />

                            <div className="min-w-0 flex-1">
                              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                                <div>
                                  <p className="font-semibold text-gray-900">
                                    Chunk {index + 1}
                                  </p>

                                  <p className="mt-1 text-xs text-gray-500">
                                    ID: {chunk.vector_id}
                                  </p>
                                </div>

                                {checked && (
                                  <span className="rounded-full bg-blue-100 px-3 py-1 text-xs font-medium text-blue-700">
                                    Relevant
                                  </span>
                                )}
                              </div>

                              <p className="whitespace-pre-wrap text-sm leading-6 text-gray-700">
                                {chunk.text}
                              </p>

                              <p className="mt-3 text-xs text-gray-500">
                                Document {chunk.document_id}
                                {" · "}
                                Chunk index {chunk.chunk_index}
                              </p>
                            </div>
                          </div>
                        </label>
                      );
                    }
                  )}
                </div>
              )}


              <div className="mt-6 flex flex-wrap items-center justify-between gap-4 border-t pt-5">
                <div>
                  <p className="font-semibold text-gray-900">
                    {selectedIds.length} relevant chunks
                    selected
                  </p>

                  <p className="mt-1 text-xs text-gray-500">
                    You may save zero relevant chunks
                    if none answer the question.
                  </p>
                </div>

                <button
                  onClick={() => void saveLabels()}
                  disabled={
                    saving ||
                    currentExample.chunks.length === 0
                  }
                  className="flex items-center gap-2 rounded-lg bg-slate-900 px-5 py-3 font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {saving ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Saving...
                    </>
                  ) : (
                    <>
                      <Save className="h-4 w-4" />
                      Save Relevance Labels
                    </>
                  )}
                </button>
              </div>
            </section>


            <div className="flex items-center justify-between gap-4">
              <button
                onClick={() =>
                  changeQuestion(questionIndex - 1)
                }
                disabled={
                  questionIndex === 0 || saving
                }
                className="flex items-center gap-2 rounded-lg border px-4 py-3 text-sm font-medium hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <ChevronLeft className="h-4 w-4" />
                Previous
              </button>

              <span className="text-sm text-slate-500">
                Question {questionIndex + 1} /{" "}
                {examples.length}
                <span className="ml-2 hidden text-xs text-slate-400 sm:inline">
                  (←/→ to navigate · ⌘S to save)
                </span>
              </span>

              <button
                onClick={() =>
                  changeQuestion(questionIndex + 1)
                }
                disabled={
                  questionIndex === examples.length - 1 ||
                  saving
                }
                className="flex items-center gap-2 rounded-lg border px-4 py-3 text-sm font-medium hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40"
              >
                Next
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>


            {allSaved && (
              <section className="rounded-xl border border-green-200 bg-green-50 p-6">
                <div className="flex items-start gap-3">
                  <CheckCircle2 className="h-6 w-6 shrink-0 text-green-600" />

                  <div>
                    <h3 className="text-lg font-semibold text-green-900">
                      All benchmark questions labeled
                    </h3>

                    <p className="mt-2 text-sm text-green-800">
                      Your saved relevance labels are
                      ready for live retrieval evaluation.
                    </p>

                    <Link
                      href="/live-evaluations"
                      className="mt-4 inline-block rounded-lg bg-green-700 px-5 py-3 text-sm font-semibold text-white hover:bg-green-800"
                    >
                      Go to Live RAG Evaluation
                    </Link>
                  </div>
                </div>
              </section>
            )}
          </>
        )}
    </main>
  );
}
