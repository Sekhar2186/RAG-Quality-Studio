
"use client";

import {
  CheckCircle2,
  AlertCircle,
  Clock,
  FileText,
  Quote,
} from "lucide-react";

import type {
  ConnectionTestResponse,
} from "@/types/external-connection";

interface ConnectionTestResultProps {
  result: ConnectionTestResponse;
}

export default function ConnectionTestResult({
  result,
}: ConnectionTestResultProps) {
  const trace = result.trace;

  return (
    <div className="space-y-5">
      <div
        role="status"
        className={`flex items-start gap-3 rounded-lg border p-4 ${
          result.success
            ? "border-emerald-200 bg-emerald-50 text-emerald-800"
            : "border-red-200 bg-red-50 text-red-800"
        }`}
      >
        {result.success ? (
          <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" />
        ) : (
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
        )}

        <div>
          <p className="font-semibold">
            {result.success
              ? "Connection test successful"
              : "Connection test failed"}
          </p>

          <p className="mt-1 text-sm leading-6">
            {result.success
              ? "The endpoint returned a response compatible with the configured adapter."
              : result.error_message ??
                "The external request was unsuccessful."}
          </p>

          {result.error_code && (
            <p className="mt-2 font-mono text-xs">
              {result.error_code}
            </p>
          )}
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <p className="text-xs font-medium text-slate-500">
            External HTTP status
          </p>

          <p className="mt-2 text-xl font-semibold text-slate-900">
            {result.http_status_code ?? "Unavailable"}
          </p>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
            <Clock className="h-4 w-4" />
            Observed request duration
          </div>

          <p className="mt-2 text-xl font-semibold text-slate-900">
            {result.request_duration_seconds !== null
              ? `${result.request_duration_seconds.toFixed(3)} s`
              : "Unavailable"}
          </p>
        </div>
      </div>

      {trace && (
        <>
          <section className="rounded-lg border border-slate-200 p-4">
            <h3 className="text-sm font-semibold">
              Question
            </h3>

            <p className="mt-2 whitespace-pre-wrap break-words text-sm text-slate-600">
              {trace.question}
            </p>

            <h3 className="mt-5 text-sm font-semibold">
              Generated answer
            </h3>

            <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6 text-slate-700">
              {trace.generated_answer ||
                "(Empty generated answer)"}
            </p>
          </section>

          <section className="space-y-3">
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-indigo-600" />

              <h3 className="font-semibold">
                Retrieved contexts
              </h3>
            </div>

            {trace.retrieved_contexts === null ? (
              <p className="text-sm text-slate-500">
                Retrieval evidence was not provided.
              </p>
            ) : trace.retrieved_contexts.length === 0 ? (
              <p className="text-sm text-slate-500">
                The endpoint returned an empty
                context list.
              </p>
            ) : (
              trace.retrieved_contexts.map(
                (context, index) => (
                  <article
                    key={`${context.id}-${index}`}
                    className="rounded-lg border border-slate-200 bg-slate-50 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="break-all text-xs font-semibold text-indigo-700">
                        {context.id}
                      </p>

                      {context.score !== null && (
                        <span className="text-xs text-slate-500">
                          Score: {context.score.toFixed(4)}
                        </span>
                      )}
                    </div>

                    <p className="mt-3 whitespace-pre-wrap break-words text-sm leading-6 text-slate-700">
                      {context.text}
                    </p>
                  </article>
                )
              )
            )}
          </section>

          <section className="space-y-3">
            <div className="flex items-center gap-2">
              <Quote className="h-4 w-4 text-indigo-600" />

              <h3 className="font-semibold">
                Citation IDs
              </h3>
            </div>

            {trace.citation_ids === null ? (
              <p className="text-sm text-slate-500">
                Citation information was not provided.
              </p>
            ) : trace.citation_ids.length === 0 ? (
              <p className="text-sm text-slate-500">
                No citations returned.
              </p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {trace.citation_ids.map(
                  (citation, index) => (
                    <span
                      key={`${citation}-${index}`}
                      className="break-all rounded-md border border-indigo-100 bg-indigo-50 px-3 py-1 text-xs text-indigo-700"
                    >
                      {citation}
                    </span>
                  )
                )}
              </div>
            )}
          </section>

          <section className="rounded-lg border border-slate-200 p-4">
            <p className="text-sm font-medium">
              Reported generation duration
            </p>

            <p className="mt-2 text-sm text-slate-600">
              {trace.generation_time_seconds !== null
                ? `${trace.generation_time_seconds.toFixed(3)} seconds`
                : "Not provided by the external application"}
            </p>
          </section>

          <details className="rounded-lg border border-slate-200">
            <summary className="cursor-pointer p-4 text-sm font-medium">
              Inspect normalized trace JSON
            </summary>

            <pre className="max-h-96 overflow-auto border-t border-slate-200 bg-slate-50 p-4 text-xs text-slate-700">
              {JSON.stringify(trace, null, 2)}
            </pre>
          </details>
        </>
      )}

      <p className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs leading-5 text-slate-500">
        A successful connection test establishes
        connectivity and response compatibility.
        It does not establish answer correctness,
        retrieval quality or deployment readiness.
      </p>
    </div>
  );
}
