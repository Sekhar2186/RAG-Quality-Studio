
"use client";

import {
  AlertCircle,
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Clock3,
  Info,
  Lightbulb,
  Search,
  ShieldCheck,
  ShieldX,
} from "lucide-react";

import type {
  LiveEvaluationResult,
  RAGDiagnosis,
  FaithfulnessClaim,
} from "@/lib/api";
import GroundingHighlighter from "@/components/ui/GroundingHighlighter";

interface Props {
  results: LiveEvaluationResult[];
}

function percentage(value?: number | null) {
  if (value === null || value === undefined) {
    return "N/A";
  }

  return `${(value * 100).toFixed(1)}%`;
}

function diagnosisLabel(
  diagnosis?: RAGDiagnosis | null
) {
  if (!diagnosis) return "Not evaluated";

  switch (diagnosis.failure_type) {
    case "retrieval_failure":
      return "Retrieval Failure";
    case "generation_failure":
      return "Generation Failure";
    case "answer_quality_issue":
      return "Answer Quality Issue";
    case "no_detected_failure":
      return "No Detected Failure";
    case "insufficient_evidence":
      return "Insufficient Evidence";
    default:
      return "Unknown";
  }
}

function diagnosisStyle(
  diagnosis?: RAGDiagnosis | null
) {
  if (!diagnosis) {
    return "border-gray-200 bg-gray-50 text-gray-700";
  }

  switch (diagnosis.failure_type) {
    case "retrieval_failure":
    case "generation_failure":
      return "border-red-200 bg-red-50 text-red-800";

    case "answer_quality_issue":
      return "border-orange-200 bg-orange-50 text-orange-800";

    case "no_detected_failure":
      if (diagnosis.answer_status === "review_recommended") {
        return "border-amber-200 bg-amber-50 text-amber-800";
      }
      return "border-emerald-200 bg-emerald-50 text-emerald-800";

    default:
      return "border-amber-200 bg-amber-50 text-amber-800";
  }
}

function ClaimIcon({
  verdict,
}: {
  verdict: FaithfulnessClaim["verdict"];
}) {
  if (verdict === "supported") {
    return (
      <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600" />
    );
  }

  if (verdict === "contradicted") {
    return (
      <ShieldX className="h-5 w-5 shrink-0 text-red-600" />
    );
  }

  return (
    <AlertTriangle className="h-5 w-5 shrink-0 text-amber-600" />
  );
}

function claimLabel(
  verdict: FaithfulnessClaim["verdict"]
) {
  if (verdict === "supported") return "Supported";
  if (verdict === "contradicted") return "Contradicted";
  return "Not Enough Information";
}

function MetricBox({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note?: string;
}) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-4">
      <p className="text-xs font-medium text-gray-500">
        {label}
      </p>

      <p className="mt-2 text-xl font-bold text-gray-900">
        {value}
      </p>

      {note && (
        <p className="mt-1 text-xs text-gray-500">
          {note}
        </p>
      )}
    </div>
  );
}

export default function LiveQuestionAnalysis({
  results,
}: Props) {
  if (results.length === 0) {
    return (
      <div className="rounded-xl border bg-white p-6 text-gray-500">
        No question-level results available.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {results.map((result, index) => {
        const diagnosis = result.diagnosis;
        const claims = result.faithfulness_claims ?? [];

        const hasAdvancedMetrics =
          result.semantic_similarity != null ||
          result.faithfulness_score != null ||
          diagnosis != null;

        const retrievedIds = new Set(
          result.retrieved_contexts
            .map(
              (context) =>
                context.id ?? context.vector_id
            )
            .filter(
              (id): id is string =>
                typeof id === "string"
            )
        );

        return (
          <details
            key={result.id}
            className="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm"
          >
            <summary className="cursor-pointer p-5 hover:bg-gray-50">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-semibold text-blue-600">
                    Question {index + 1}
                  </p>

                  <h3 className="mt-1 font-semibold text-gray-900">
                    {result.question}
                  </h3>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`rounded-full border px-3 py-1 text-xs font-semibold ${diagnosisStyle(
                      diagnosis
                    )}`}
                  >
                    {diagnosisLabel(diagnosis)}
                  </span>

                  <span className="flex items-center gap-1 rounded-full bg-gray-100 px-3 py-1 text-xs text-gray-600">
                    <Clock3 className="h-3 w-3" />
                    {result.generation_time_seconds.toFixed(
                      2
                    )}
                    s
                  </span>
                </div>
              </div>
            </summary>

            <div className="space-y-6 border-t border-gray-200 p-5">
              {/* ANSWERS */}

              <div className="grid gap-4 lg:grid-cols-2">
                <section className="rounded-lg border border-blue-100 bg-blue-50 p-4">
                  <h4 className="mb-2 font-semibold text-blue-900">
                    Reference Answer
                  </h4>

                  <p className="whitespace-pre-wrap text-sm leading-6 text-gray-800">
                    {result.reference_answer}
                  </p>
                </section>

                <section className="rounded-lg border border-emerald-100 bg-emerald-50 p-4">
                  <h4 className="mb-2 font-semibold text-emerald-900">
                    Ollama Generated Answer
                  </h4>

                  <p className="whitespace-pre-wrap text-sm leading-6 text-gray-800">
                    {result.generated_answer}
                  </p>
                </section>
              </div>

              {/* QUESTION METRICS */}

              <section>
                <h4 className="mb-3 text-lg font-semibold text-gray-900">
                  Question Quality Metrics
                </h4>

                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <MetricBox
                    label="Semantic Similarity"
                    value={percentage(
                      result.semantic_similarity
                    )}
                    note="Embedding-based answer comparison"
                  />

                  <MetricBox
                    label="Faithfulness"
                    value={percentage(
                      result.faithfulness_score
                    )}
                    note="LLM-judged evidence support"
                  />

                  <MetricBox
                    label="Recall@K"
                    value={percentage(
                      result.recall_at_k
                    )}
                    note="Relevant evidence retrieved"
                  />

                  <MetricBox
                    label="Precision@K"
                    value={percentage(
                      result.precision_at_k
                    )}
                    note="Relevant share of top-K"
                  />

                  <MetricBox
                    label="MRR"
                    value={percentage(
                      result.reciprocal_rank
                    )}
                  />

                  <MetricBox
                    label="Exact Match"
                    value={
                      result.exact_match === null
                        ? "N/A"
                        : result.exact_match === 1
                        ? "Match"
                        : "No Exact Match"
                    }
                  />

                  <MetricBox
                    label="Citation ID Validity"
                    value={percentage(
                      result.citation_validity
                    )}
                  />

                  <MetricBox
                    label="Generation Time"
                    value={`${result.generation_time_seconds.toFixed(
                      2
                    )}s`}
                  />
                </div>
              </section>

              {/* DIAGNOSIS */}

              <section
                className={`rounded-xl border p-5 ${diagnosisStyle(
                  diagnosis
                )}`}
              >
                <div className="mb-3 flex items-center gap-2">
                  {diagnosis?.failure_type ===
                  "no_detected_failure" &&
                  diagnosis.answer_status !== "review_recommended" ? (
                    <CheckCircle2 className="h-6 w-6" />
                  ) : diagnosis ? (
                    <AlertCircle className="h-6 w-6" />
                  ) : (
                    <Info className="h-6 w-6" />
                  )}

                  <h4 className="text-lg font-bold">
                    Automatic Failure Diagnosis
                  </h4>
                </div>

                {diagnosis ? (
                  <div className="space-y-4">
                    <p className="text-sm font-semibold">
                      {diagnosisLabel(diagnosis)}
                    </p>

                    <p className="text-sm leading-6">
                      {diagnosis.explanation}
                    </p>

                    <div className="grid gap-3 sm:grid-cols-2">
                      <div className="rounded-lg border border-current/10 bg-white/70 p-3">
                        <p className="text-xs opacity-75">
                          Retrieval Status
                        </p>

                        <p className="mt-1 font-semibold capitalize">
                          {diagnosis.retrieval_status.replace(/_/g, " ")}
                        </p>
                      </div>

                      <div className="rounded-lg border border-current/10 bg-white/70 p-3">
                        <p className="text-xs opacity-75">
                          Answer Status
                        </p>

                        <p className="mt-1 font-semibold capitalize">
                          {diagnosis.answer_status.replace(/_/g, " ")}
                        </p>
                      </div>
                    </div>

                    {diagnosis.signals.length > 0 && (
                      <div>
                        <h5 className="mb-2 font-semibold">
                          Diagnostic Signals
                        </h5>

                        <ul className="list-disc space-y-2 pl-5 text-sm">
                          {diagnosis.signals.map(
                            (signal, signalIndex) => (
                              <li key={signalIndex}>
                                {signal}
                              </li>
                            )
                          )}
                        </ul>
                      </div>
                    )}

                    {diagnosis.recommendations.length >
                      0 && (
                      <div className="rounded-lg bg-white/70 p-4">
                        <h5 className="mb-2 flex items-center gap-2 font-semibold">
                          <Lightbulb className="h-4 w-4" />
                          Improvement Recommendations
                        </h5>

                        <ul className="list-disc space-y-2 pl-5 text-sm">
                          {diagnosis.recommendations.map(
                            (
                              recommendation,
                              recommendationIndex
                            ) => (
                              <li
                                key={
                                  recommendationIndex
                                }
                              >
                                {recommendation}
                              </li>
                            )
                          )}
                        </ul>
                      </div>
                    )}

                    <p className="text-xs opacity-75">
                      Thresholds: Recall{" "}
                      {percentage(
                        diagnosis.thresholds.recall_at_k
                      )}
                      {" · "}Similarity{" "}
                      {percentage(
                        diagnosis.thresholds
                          .semantic_similarity
                      )}
                      {" · "}Faithfulness{" "}
                      {percentage(
                        diagnosis.thresholds.faithfulness
                      )}
                    </p>
                  </div>
                ) : (
                  <p className="text-sm">
                    Diagnosis was not recorded for this
                    evaluation. Older runs remain
                    available without advanced metrics.
                  </p>
                )}
              </section>

              {/* FAITHFULNESS CLAIMS */}

              <section className="rounded-xl border border-gray-200 p-5">
                <div className="mb-4 flex items-center gap-2">
                  <ShieldCheck className="h-5 w-5 text-blue-600" />

                  <h4 className="text-lg font-semibold">
                    Claim-Level Faithfulness
                  </h4>
                </div>

                <div className="mb-4 grid gap-3 sm:grid-cols-3">
                  <MetricBox
                    label="Supported Claims"
                    value={
                      result.supported_claims == null
                        ? "N/A"
                        : String(result.supported_claims)
                    }
                  />

                  <MetricBox
                    label="Contradicted Claims"
                    value={
                      result.contradicted_claims == null
                        ? "N/A"
                        : String(
                            result.contradicted_claims
                          )
                    }
                  />

                  <MetricBox
                    label="Unverifiable Claims"
                    value={
                      result.unverifiable_claims == null
                        ? "N/A"
                        : String(
                            result.unverifiable_claims
                          )
                    }
                  />
                </div>

                {claims.length === 0 ? (
                  <p className="text-sm text-gray-500">
                    {hasAdvancedMetrics
                      ? "No individual factual claims were returned by the judge."
                      : "Claim-level evaluation was not performed for this run."}
                  </p>
                ) : (
                  <div className="space-y-3">
                    {claims.map((claim, claimIndex) => (
                      <div
                        key={claimIndex}
                        className="rounded-lg border border-gray-200 bg-gray-50 p-4"
                      >
                        <div className="flex items-start gap-3">
                          <ClaimIcon
                            verdict={claim.verdict}
                          />

                          <div className="min-w-0 flex-1">
                            <p className="text-xs font-semibold uppercase tracking-wide text-gray-500">
                              {claimLabel(
                                claim.verdict
                              )}
                            </p>

                            <p className="mt-2 text-sm font-medium text-gray-900">
                              {claim.claim}
                            </p>

                            <p className="mt-2 text-sm text-gray-600">
                              {claim.reason}
                            </p>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                <p className="mt-4 text-xs text-gray-500">
                  Claim verdicts are produced by a local
                  language model and may contain errors.
                  Verify important claims against the
                  original evidence.
                </p>
              </section>

              {/* SIDE-BY-SIDE GROUNDING */}

              <GroundingHighlighter
                answer={result.generated_answer ?? ""}
                contexts={result.retrieved_contexts.map(
                  (ctx, idx) => ({
                    title:
                      ctx.id ??
                      ctx.vector_id ??
                      `Chunk ${idx + 1}`,
                    text: ctx.text ?? "",
                    score: ctx.similarity,
                  })
                )}
                claims={result.faithfulness_claims}
                verificationReliable={
                  result.faithfulness_score !== null &&
                  result.faithfulness_score !== undefined
                }
                semanticSimilarity={result.semantic_similarity}
                faithfulnessScore={result.faithfulness_score}
              />

              {/* RETRIEVED EVIDENCE */}

              <section>
                <div className="mb-3 flex items-center gap-2">
                  <Search className="h-5 w-5 text-blue-600" />

                  <h4 className="text-lg font-semibold">
                    Retrieved Evidence
                  </h4>
                </div>

                <div className="space-y-3">
                  {result.retrieved_contexts.map(
                    (context, contextIndex) => {
                      const contextId =
                        context.id ??
                        context.vector_id ??
                        `context_${contextIndex + 1}`;

                      const cited =
                        result.citation_ids.includes(
                          contextId
                        );

                      const relevant =
                        result.relevant_context_ids.includes(
                          contextId
                        );

                      return (
                        <div
                          key={`${contextId}-${contextIndex}`}
                          className="rounded-lg border border-gray-200 bg-white p-4"
                        >
                          <div className="mb-3 flex flex-wrap items-center gap-2">
                            <BookOpen className="h-4 w-4 text-gray-500" />

                            <span className="font-semibold text-gray-800">
                              #{contextIndex + 1} ·{" "}
                              {contextId}
                            </span>

                            {cited && (
                              <span className="rounded-full bg-blue-100 px-2 py-1 text-xs text-blue-800">
                                Cited
                              </span>
                            )}

                            {relevant && (
                              <span className="rounded-full bg-emerald-100 px-2 py-1 text-xs text-emerald-800">
                                Human-labeled relevant
                              </span>
                            )}
                          </div>

                          <p className="whitespace-pre-wrap text-sm leading-6 text-gray-700">
                            {context.text}
                          </p>

                          <div className="mt-3 flex flex-wrap gap-4 text-xs text-gray-500">
                            {context.similarity != null && (
                              <span>
                                Retrieval similarity:{" "}
                                {context.similarity.toFixed(
                                  3
                                )}
                              </span>
                            )}

                            {context.document_id != null && (
                              <span>
                                Document{" "}
                                {context.document_id}
                              </span>
                            )}

                            {context.chunk_index != null && (
                              <span>
                                Chunk{" "}
                                {context.chunk_index}
                              </span>
                            )}
                          </div>
                        </div>
                      );
                    }
                  )}
                </div>
              </section>

              {/* CITATIONS */}

              <section className="rounded-lg bg-gray-50 p-4">
                <h4 className="font-semibold text-gray-900">
                  Generated Citation IDs
                </h4>

                <p className="mt-2 text-sm text-gray-700">
                  {result.citation_ids.length
                    ? result.citation_ids.join(", ")
                    : "No citations generated"}
                </p>

                {result.citation_ids.some(
                  (id) => !retrievedIds.has(id)
                ) && (
                  <p className="mt-2 text-sm text-red-700">
                    Some citations reference IDs not
                    present in the retrieved evidence.
                  </p>
                )}
              </section>

              <p className="text-xs leading-5 text-gray-500">
                Exact Match checks normalized text
                equality, not semantic correctness.
                Citation validity checks cited IDs,
                not factual support. Similarity and
                faithfulness scores are automated
                estimates, not guarantees.
              </p>
            </div>
          </details>
        );
      })}
    </div>
  );
}
