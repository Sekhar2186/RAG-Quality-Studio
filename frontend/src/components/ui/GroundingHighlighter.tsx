"use client";

import { useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  Info,
  Link2,
  XCircle,
} from "lucide-react";

import {
  analyzeSentenceGrounding,
  type GroundingClaimItem,
  type GroundingContextItem,
  type LexicalMatchStatus,
  type SentenceVerificationStatus,
} from "@/lib/groundingAnalysis";

export type { GroundingClaimItem, GroundingContextItem };

function verificationBadge(status: SentenceVerificationStatus) {
  switch (status) {
    case "supported":
      return {
        label: "Supported (provisional)",
        cardTone: "border-emerald-200 bg-emerald-50/50 hover:bg-emerald-50",
        pillTone: "border-emerald-200 bg-emerald-100 text-emerald-800",
        Icon: CheckCircle2,
        iconTone: "text-emerald-600",
      };
    case "contradicted":
      return {
        label: "Contradicted (provisional)",
        cardTone: "border-red-200 bg-red-50/60 hover:bg-red-50",
        pillTone: "border-red-200 bg-red-100 text-red-800",
        Icon: XCircle,
        iconTone: "text-red-600",
      };
    case "mixed_evidence_support":
      return {
        label: "Mixed evidence support (provisional)",
        cardTone: "border-amber-200 bg-amber-50/60 hover:bg-amber-50",
        pillTone: "border-amber-200 bg-amber-100 text-amber-800",
        Icon: AlertTriangle,
        iconTone: "text-amber-600",
      };
    case "insufficient_evidence":
      return {
        label: "Insufficient evidence (provisional)",
        cardTone: "border-amber-200 bg-amber-50/60 hover:bg-amber-50",
        pillTone: "border-amber-200 bg-amber-100 text-amber-800",
        Icon: AlertTriangle,
        iconTone: "text-amber-600",
      };
    case "evaluator_review_required":
      return {
        label: "Evaluator review required",
        cardTone: "border-amber-200 bg-amber-50/50 hover:bg-amber-50",
        pillTone: "border-amber-200 bg-amber-100 text-amber-800",
        Icon: AlertTriangle,
        iconTone: "text-amber-600",
      };
    case "abstention":
      return {
        label: "Abstention / evidence scope",
        cardTone: "border-slate-200 bg-slate-100/70 hover:bg-slate-100",
        pillTone: "border-slate-200 bg-slate-200 text-slate-700",
        Icon: Info,
        iconTone: "text-slate-600",
      };
    case "verification_unavailable":
    default:
      return {
        label: "Verification unavailable",
        cardTone: "border-slate-200 bg-white hover:bg-slate-50",
        pillTone: "border-slate-200 bg-slate-100 text-slate-700",
        Icon: HelpCircle,
        iconTone: "text-slate-500",
      };
  }
}

function lexicalLabel(status: LexicalMatchStatus): string {
  switch (status) {
    case "potential_evidence_match":
      return "Potential evidence match";
    case "low_lexical_overlap":
      return "Low lexical overlap";
    case "no_candidate_evidence_match":
    default:
      return "No candidate evidence match";
  }
}

export default function GroundingHighlighter({
  answer,
  contexts,
  claims,
  verificationReliable = true,
  semanticSimilarity,
  faithfulnessScore,
}: {
  answer: string;
  contexts: GroundingContextItem[];
  claims?: GroundingClaimItem[] | null;
  verificationReliable?: boolean;
  semanticSimilarity?: number | null;
  faithfulnessScore?: number | null;
}) {
  const [selectedSentence, setSelectedSentence] = useState<number | null>(null);

  const analysis = useMemo(
    () =>
      analyzeSentenceGrounding({
        answer,
        contexts,
        claims,
        verificationReliable,
      }),
    [answer, contexts, claims, verificationReliable]
  );

  const highlightedChunk =
    selectedSentence !== null
      ? analysis[selectedSentence]?.bestChunkIndex ?? -1
      : -1;

  const supportedSentences = analysis.filter(
    (item) => item.verificationStatus === "supported"
  ).length;
  const lexicalCandidates = analysis.filter(
    (item) => item.lexicalStatus === "potential_evidence_match"
  ).length;
  const hasVerifiedClaims =
    verificationReliable && Array.isArray(claims) && claims.length > 0;

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Link2 className="h-4 w-4 text-slate-900" />
          <h4 className="text-sm font-semibold text-slate-900">
            Side-by-side evidence &amp; grounding view
          </h4>
          <span
            title="Lexical overlap identifies potentially relevant evidence by shared words, but does not prove factual correctness or entailment."
            className="inline-flex cursor-help items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-600"
          >
            <Info className="h-3 w-3" />
            Lexical ≠ factual support
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          {typeof semanticSimilarity === "number" && (
            <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 font-medium text-slate-700">
              Semantic similarity: {(semanticSimilarity * 100).toFixed(1)}%
            </span>
          )}
          {typeof faithfulnessScore === "number" && (
            <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 font-medium text-slate-700">
              Diagnostic faithfulness: {(faithfulnessScore * 100).toFixed(1)}%
            </span>
          )}
          <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 font-medium text-slate-700">
            {hasVerifiedClaims
              ? `${supportedSentences}/${analysis.length} sentences supported (claim-verified)`
              : `${lexicalCandidates}/${analysis.length} lexical candidate matches (unverified)`}
          </span>
        </div>
      </div>

      <p className="mb-4 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
        Lexical overlap identifies potentially relevant candidate passages by
        shared words, but does not prove factual correctness or entailment.
        Factual support is determined only by claim-level verification.
      </p>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Generated Answer (click a sentence to highlight candidate source)
          </p>

          <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
            {analysis.length === 0 ? (
              <p className="text-sm text-slate-500">No answer text.</p>
            ) : (
              analysis.map((item, idx) => {
                const isSelected = selectedSentence === idx;
                const badge = verificationBadge(item.verificationStatus);
                const Icon = badge.Icon;

                return (
                  <button
                    key={idx}
                    type="button"
                    onClick={() =>
                      setSelectedSentence(isSelected ? null : idx)
                    }
                    className={`flex w-full items-start gap-2.5 rounded-lg border p-3 text-left text-sm transition-colors ${
                      isSelected
                        ? "border-slate-900 bg-white shadow-xs"
                        : badge.cardTone
                    }`}
                  >
                    <Icon
                      className={`mt-0.5 h-4 w-4 shrink-0 ${badge.iconTone}`}
                    />

                    <div className="min-w-0 flex-1 space-y-1.5">
                      <p className="leading-relaxed text-slate-900">
                        {item.sentence}
                      </p>

                      <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                        <span
                          className={`rounded-full border px-2 py-0.5 font-medium ${badge.pillTone}`}
                        >
                          {badge.label}
                        </span>

                        <span className="rounded-full border border-slate-200 bg-white px-2 py-0.5 text-slate-600">
                          {lexicalLabel(item.lexicalStatus)}
                          {item.bestChunkIndex >= 0
                            ? ` · Candidate: Chunk ${item.bestChunkIndex + 1} (${Math.round(item.lexicalOverlap * 100)}% lexical overlap)`
                            : ""}
                        </span>
                      </div>
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </div>

        <div className="space-y-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Retrieved Candidate Sources ({contexts.length})
          </p>

          <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
            {contexts.length === 0 ? (
              <p className="rounded-lg border border-slate-200 p-3 text-sm text-slate-500">
                No retrieved contexts recorded.
              </p>
            ) : (
              contexts.map((ctx, idx) => {
                const active = highlightedChunk === idx;
                return (
                  <div
                    key={idx}
                    className={`rounded-lg border p-3 text-xs transition-colors ${
                      active
                        ? "border-slate-900 bg-slate-50 ring-1 ring-slate-900"
                        : "border-slate-200 bg-white"
                    }`}
                  >
                    <div className="mb-1.5 flex items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900">
                        {ctx.title || `Chunk ${idx + 1}`}
                      </span>
                      {typeof ctx.score === "number" && (
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-600">
                          Retrieval score {ctx.score.toFixed(3)}
                        </span>
                      )}
                    </div>
                    <p className="whitespace-pre-wrap leading-5 text-slate-700">
                      {ctx.text}
                    </p>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
