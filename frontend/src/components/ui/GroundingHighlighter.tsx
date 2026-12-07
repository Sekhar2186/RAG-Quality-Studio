"use client";

import { useMemo, useState } from "react";
import { CheckCircle2, AlertTriangle, Link2 } from "lucide-react";

export interface GroundingContextItem {
  title?: string;
  text: string;
  score?: number | null;
}

const STOPWORDS = new Set([
  "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
  "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
  "being", "have", "has", "had", "do", "does", "did", "will", "would",
  "could", "should", "may", "might", "that", "this", "these", "those",
  "it", "its", "as", "if", "not", "no", "can", "into", "than", "then",
]);

function tokenize(text: string): string[] {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, " ")
    .split(/\s+/)
    .filter((word) => word.length > 2 && !STOPWORDS.has(word));
}

function splitSentences(text: string): string[] {
  const parts = text
    .split(/(?<=[.!?])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);
  return parts.length > 0 ? parts : text.trim() ? [text.trim()] : [];
}

export default function GroundingHighlighter({
  answer,
  contexts,
}: {
  answer: string;
  contexts: GroundingContextItem[];
}) {
  const [selectedSentence, setSelectedSentence] = useState<number | null>(null);

  const analysis = useMemo(() => {
    const contextTokens = contexts.map((ctx) => new Set(tokenize(ctx.text)));
    const sentences = splitSentences(answer);

    return sentences.map((sentence) => {
      const tokens = tokenize(sentence);
      if (tokens.length === 0) {
        return {
          sentence,
          grounded: true,
          bestChunkIndex: contexts.length > 0 ? 0 : -1,
          overlap: 1,
        };
      }

      let bestChunkIndex = -1;
      let bestOverlap = 0;

      contextTokens.forEach((ctxSet, idx) => {
        const matches = tokens.filter((token) => ctxSet.has(token)).length;
        const ratio = matches / tokens.length;
        if (ratio > bestOverlap) {
          bestOverlap = ratio;
          bestChunkIndex = idx;
        }
      });

      return {
        sentence,
        grounded: bestOverlap >= 0.35,
        bestChunkIndex,
        overlap: bestOverlap,
      };
    });
  }, [answer, contexts]);

  const highlightedChunk =
    selectedSentence !== null
      ? analysis[selectedSentence]?.bestChunkIndex ?? -1
      : -1;

  const groundedCount = analysis.filter((s) => s.grounded).length;

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Link2 className="h-4 w-4 text-slate-900" />
          <h4 className="text-sm font-semibold text-slate-900">
            Side-by-side grounding check
          </h4>
        </div>

        <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium text-slate-700">
          {groundedCount}/{analysis.length} sentences supported
        </span>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Generated Answer (click a sentence to highlight source)
          </p>

          <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
            {analysis.length === 0 ? (
              <p className="text-sm text-slate-500">No answer text.</p>
            ) : (
              analysis.map((item, idx) => {
                const isSelected = selectedSentence === idx;
                return (
                  <button
                    key={idx}
                    type="button"
                    onClick={() =>
                      setSelectedSentence(isSelected ? null : idx)
                    }
                    className={`flex w-full items-start gap-2 rounded-lg border p-2.5 text-left text-sm transition-colors ${
                      isSelected
                        ? "border-slate-900 bg-white shadow-xs"
                        : item.grounded
                          ? "border-emerald-200 bg-emerald-50/60 hover:bg-emerald-50"
                          : "border-amber-200 bg-amber-50/70 hover:bg-amber-50"
                    }`}
                  >
                    {item.grounded ? (
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                    ) : (
                      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                    )}

                    <div className="min-w-0 flex-1">
                      <p className="leading-relaxed text-slate-800">
                        {item.sentence}
                      </p>
                      <p className="mt-1 text-[11px] font-medium text-slate-500">
                        {item.grounded && item.bestChunkIndex >= 0
                          ? `Supported by Chunk ${item.bestChunkIndex + 1} (${Math.round(item.overlap * 100)}% overlap)`
                          : "Low lexical overlap with retrieved chunks"}
                      </p>
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </div>

        <div className="space-y-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Retrieved Chunks ({contexts.length})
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
                          Score {ctx.score.toFixed(3)}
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
