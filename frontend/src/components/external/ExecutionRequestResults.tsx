
"use client";

import { useState } from "react";

import {
  AlertCircle,
  Clock,
  Search,
} from "lucide-react";

import {
  Panel,
  EmptyState,
} from "@/components/ui/StudioUI";

import {
  EvidenceDetails,
} from "@/components/ui/AssessmentUI";

import ExecutionStatusBadge from "./ExecutionStatusBadge";

import type {
  ExternalExecutionResult,
} from "@/types/external-execution";

type ResultFilter =
  | "all"
  | "success"
  | "failed";

function formatDuration(
  seconds: number | null
): string {
  if (
    seconds === null ||
    !Number.isFinite(seconds) ||
    seconds < 0
  ) {
    return "Unavailable";
  }

  if (seconds < 1) {
    return `${(seconds * 1000).toFixed(2)} ms`;
  }

  return `${seconds.toFixed(3)} s`;
}

export default function ExecutionRequestResults({
  results,
}: {
  results: ExternalExecutionResult[];
}) {
  const [filter, setFilter] =
    useState<ResultFilter>("all");

  const [search, setSearch] =
    useState("");

  const query = search.trim().toLowerCase();

  const filteredResults = results.filter(
    (result) => {
      const matchesStatus =
        filter === "all" ||
        result.status === filter;

      const searchableText = [
        result.question,
        result.error_code ?? "",
        result.error_message ?? "",
        String(result.example_id),
      ]
        .join(" ")
        .toLowerCase();

      return (
        matchesStatus &&
        searchableText.includes(query)
      );
    }
  );

  return (
    <Panel
      title="Individual request outcomes"
      description="Inspect collected responses, request durations and external API failures."
    >
      <div className="mb-5 grid gap-3 sm:grid-cols-[1fr_200px]">
        <label className="block">
          <span className="studio-label">
            Search requests
          </span>

          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />

            <input
              type="search"
              value={search}
              onChange={(event) =>
                setSearch(event.target.value)
              }
              placeholder="Question or error code"
              className="studio-input pl-9"
            />
          </div>
        </label>

        <label className="block">
          <span className="studio-label">
            Request status
          </span>

          <select
            value={filter}
            onChange={(event) =>
              setFilter(
                event.target.value as ResultFilter
              )
            }
            className="studio-input"
          >
            <option value="all">
              All requests
            </option>

            <option value="success">
              Successful
            </option>

            <option value="failed">
              Failed
            </option>
          </select>
        </label>
      </div>

      <p className="mb-4 text-xs text-slate-500">
        Showing {filteredResults.length} of{" "}
        {results.length} recorded requests
      </p>

      {filteredResults.length === 0 ? (
        <EmptyState
          title="No matching requests"
          description="No recorded request outcomes match the current filters."
        />
      ) : (
        <div className="space-y-4">
          {filteredResults.map((result) => (
            <article
              key={result.id}
              className="rounded-lg border border-slate-200 p-4"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <p className="text-xs text-slate-500">
                    Example #{result.example_id}
                    {" · "}
                    Request #{result.id}
                  </p>

                  <h3 className="mt-2 break-words text-sm font-semibold text-slate-900">
                    {result.question}
                  </h3>
                </div>

                <ExecutionStatusBadge
                  status={result.status}
                />
              </div>

              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                <div className="rounded-lg bg-slate-50 p-3">
                  <p className="text-xs text-slate-500">
                    HTTP status
                  </p>

                  <p className="mt-1 text-sm font-medium">
                    {result.http_status_code ??
                      "Unavailable"}
                  </p>
                </div>

                <div className="rounded-lg bg-slate-50 p-3">
                  <p className="flex items-center gap-1.5 text-xs text-slate-500">
                    <Clock className="h-3.5 w-3.5" />
                    Observed request duration
                  </p>

                  <p className="mt-1 text-sm font-medium">
                    {formatDuration(
                      result.request_duration_seconds
                    )}
                  </p>
                </div>
              </div>

              {result.status === "failed" && (
                <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-4">
                  <div className="flex items-start gap-2">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />

                    <div className="min-w-0">
                      <p className="break-words font-mono text-xs text-red-700">
                        {result.error_code ??
                          "Unknown error"}
                      </p>

                      <p className="mt-2 break-words text-sm text-red-800">
                        {result.error_message ??
                          "No error details available."}
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {result.normalized_trace && (
                <div className="mt-4 space-y-3">
                  <div className="rounded-lg border border-slate-200 p-4">
                    <p className="text-xs font-medium text-slate-500">
                      Generated answer
                    </p>

                    <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6 text-slate-800">
                      {result.normalized_trace
                        .generated_answer ||
                        "(Empty generated answer)"}
                    </p>
                  </div>

                  <EvidenceDetails
                    title="Inspect normalized trace and evidence"
                    data={
                      result.normalized_trace
                    }
                  />
                </div>
              )}
            </article>
          ))}
        </div>
      )}
    </Panel>
  );
}
