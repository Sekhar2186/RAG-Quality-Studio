
"use client";

import { useState } from "react";

import {
  DatasetDetail,
  EvaluationRunDetail,
} from "@/lib/api";

import {
  ChevronDown,
  ChevronUp,
  CheckCircle2,
  XCircle,
} from "lucide-react";

interface Props {
  run: EvaluationRunDetail;
  dataset: DatasetDetail;
}

function formatScore(value: number | null) {
  return value === null
    ? "N/A"
    : `${(value * 100).toFixed(1)}%`;
}

export default function EvaluationDetails({
  run,
  dataset,
}: Props) {
  const [expanded, setExpanded] =
    useState<number | null>(null);

  const exampleMap = new Map(
    dataset.examples.map((example) => [
      example.id,
      example,
    ])
  );

  return (
    <div className="bg-white border rounded-2xl p-6">
      <h2 className="text-xl font-semibold mb-2">
        Question-Level Analysis
      </h2>

      <p className="text-sm text-slate-500 mb-6">
        Inspect individual examples and their metric scores.
      </p>

      <div className="space-y-4">
        {run.results.map((result, index) => {
          const example = exampleMap.get(
            result.example_id
          );

          const isExpanded = expanded === result.id;

          if (!example) {
            return (
              <div
                key={result.id}
                className="border rounded-xl p-4 text-amber-700"
              >
                Example #{result.example_id} is no longer
                available in the dataset.
              </div>
            );
          }

          return (
            <div
              key={result.id}
              className="border border-slate-200 rounded-xl overflow-hidden"
            >
              <button
                onClick={() =>
                  setExpanded(
                    isExpanded ? null : result.id
                  )
                }
                className="w-full p-4 flex items-center justify-between text-left hover:bg-slate-50"
              >
                <div className="flex items-center gap-3">
                  {result.exact_match === 1 ? (
                    <CheckCircle2
                      className="text-green-600"
                      size={22}
                    />
                  ) : (
                    <XCircle
                      className="text-red-500"
                      size={22}
                    />
                  )}

                  <div>
                    <p className="font-semibold">
                      {index + 1}. {example.question}
                    </p>

                    <p className="text-xs text-slate-500 mt-1">
                      Exact Match:{" "}
                      {formatScore(result.exact_match)}
                    </p>
                  </div>
                </div>

                {isExpanded ? (
                  <ChevronUp size={20} />
                ) : (
                  <ChevronDown size={20} />
                )}
              </button>

              {isExpanded && (
                <div className="border-t p-5 space-y-5 bg-slate-50">
                  <div className="grid md:grid-cols-2 gap-4">
                    <div className="bg-white border rounded-xl p-4">
                      <p className="text-sm font-semibold mb-2">
                        Reference Answer
                      </p>
                      <p className="text-sm">
                        {example.reference_answer}
                      </p>
                    </div>

                    <div className="bg-white border rounded-xl p-4">
                      <p className="text-sm font-semibold mb-2">
                        Generated Answer
                      </p>
                      <p className="text-sm">
                        {example.generated_answer}
                      </p>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
                    {[
                      ["Precision", result.precision_at_k],
                      ["Recall", result.recall_at_k],
                      ["MRR", result.reciprocal_rank],
                      ["Exact Match", result.exact_match],
                      ["Citation", result.citation_validity],
                    ].map(([label, value]) => (
                      <div
                        key={String(label)}
                        className="bg-white border rounded-lg p-3"
                      >
                        <p className="text-xs text-slate-500">
                          {label}
                        </p>
                        <p className="font-bold mt-1">
                          {formatScore(value as number | null)}
                        </p>
                      </div>
                    ))}
                  </div>

                  <div>
                    <h3 className="font-semibold mb-3">
                      Retrieved Contexts
                    </h3>

                    <div className="space-y-3">
                      {example.retrieved_contexts.map(
                        (context, rank) => {
                          const relevant =
                            example.relevant_context_ids.includes(
                              context.id
                            );

                          const cited =
                            example.citation_ids.includes(
                              context.id
                            );

                          return (
                            <div
                              key={context.id}
                              className="bg-white border rounded-lg p-4"
                            >
                              <div className="flex flex-wrap gap-2 mb-2">
                                <span className="text-xs bg-slate-100 px-2 py-1 rounded">
                                  Rank {rank + 1}
                                </span>

                                <span className="text-xs bg-slate-100 px-2 py-1 rounded">
                                  {context.id}
                                </span>

                                {relevant && (
                                  <span className="text-xs bg-green-100 text-green-700 px-2 py-1 rounded">
                                    Relevant
                                  </span>
                                )}

                                {cited && (
                                  <span className="text-xs bg-blue-100 text-blue-700 px-2 py-1 rounded">
                                    Cited
                                  </span>
                                )}
                              </div>

                              <p className="text-sm">
                                {context.text}
                              </p>
                            </div>
                          );
                        }
                      )}
                    </div>
                  </div>

                  <div className="text-sm text-slate-600">
                    <strong>Relevant context IDs:</strong>{" "}
                    {example.relevant_context_ids.join(", ") ||
                      "None"}
                    <p className="mt-2">
                      <strong>Citation IDs:</strong>{" "}
                      {example.citation_ids.join(", ") ||
                        "None"}
                    </p>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      <p className="text-xs text-slate-500 mt-5">
        The pass/fail icon reflects normalized exact match
        only. It is not a semantic correctness or
        faithfulness judgment.
      </p>
    </div>
  );
}
