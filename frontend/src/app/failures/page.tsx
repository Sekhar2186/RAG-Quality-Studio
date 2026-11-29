"use client";

import { useState } from "react";
import Link from "next/link";

import {
  PageHeader,
  Panel,
  MetricCard,
  StatusBadge,
  EmptyState,
} from "@/components/ui/StudioUI";

import {
  EvidenceDetails,
  MissingEvaluation,
  label,
  percentage,
} from "@/components/ui/AssessmentUI";

import {
  useAssessments,
} from "@/context/AssessmentContext";

export default function FailuresPage() {
  const { evaluation } = useAssessments();

  const [failureFilter, setFailureFilter] =
    useState("all");

  const [severityFilter, setSeverityFilter] =
    useState("all");

  const [search, setSearch] = useState("");

  if (!evaluation) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Failure intelligence"
          description="Identify and investigate evidence-backed RAG failures."
        />
        <MissingEvaluation />
      </div>
    );
  }

  const diagnosed = evaluation.results.filter(
    (result) => result.diagnosis
  );

  const distribution: Record<string, number> = {};
  const categories: Record<string, number> = {};
  const severities: Record<string, number> = {};

  let findingCount = 0;

  for (const result of diagnosed) {
    const diagnosis = result.diagnosis!;

    distribution[diagnosis.failure_type] =
      (distribution[diagnosis.failure_type] ?? 0) + 1;

    for (const finding of diagnosis.findings) {
      findingCount++;

      const category =
        finding.category ?? "unspecified";

      const severity =
        finding.severity ?? "unspecified";

      categories[category] =
        (categories[category] ?? 0) + 1;

      severities[severity] =
        (severities[severity] ?? 0) + 1;
    }
  }

  const affected = diagnosed.filter(
    (result) =>
      result.diagnosis!.findings.length > 0
  ).length;

  const filtered = diagnosed.filter((result) => {
    const diagnosis = result.diagnosis!;

    const matchesFailure =
      failureFilter === "all" ||
      diagnosis.failure_type === failureFilter;

    const matchesSeverity =
      severityFilter === "all" ||
      diagnosis.findings.some(
        (finding) =>
          finding.severity === severityFilter
      );

    const matchesSearch =
      result.question
        .toLowerCase()
        .includes(search.toLowerCase());

    return (
      matchesFailure &&
      matchesSeverity &&
      matchesSearch
    );
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Failure intelligence"
        description="Investigate retrieval, generation, citation and evaluator failures using actual evaluation evidence."
        actions={
          <Link
            href="/evaluation-studio"
            className="studio-button-secondary"
          >
            Evaluation Studio
          </Link>
        }
      />

      <Panel title="Assessment source">
        <p className="text-sm text-slate-700">
          {evaluation.source_name} · Run #
          {evaluation.run_id} · Top-K {evaluation.k}
        </p>
      </Panel>

      {diagnosed.length === 0 ? (
        <EmptyState
          title="Diagnosis unavailable"
          description="Execute the evaluation with Failure Intelligence enabled."
        />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard
              label="Diagnosed traces"
              value={`${diagnosed.length}/${evaluation.trace_count}`}
            />
            <MetricCard
              label="Traces with findings"
              value={affected}
            />
            <MetricCard
              label="Total findings"
              value={findingCount}
            />
            <MetricCard
              label="Evaluator reviews"
              value={
                evaluation.faithfulness_summary
                  .requires_review_count
              }
            />
          </div>

          <div className="grid gap-4 xl:grid-cols-2">
            <Panel title="Primary failure distribution">
              <div className="space-y-4">
                {Object.entries(distribution).map(
                  ([name, count]) => (
                    <div key={name}>
                      <div className="mb-2 flex justify-between text-sm">
                        <span>{label(name)}</span>
                        <span>{count}</span>
                      </div>

                      <div className="h-3 overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-indigo-600"
                          style={{
                            width: `${
                              (count / diagnosed.length) *
                              100
                            }%`,
                          }}
                        />
                      </div>
                    </div>
                  )
                )}
              </div>
            </Panel>

            <Panel title="Findings by category">
              <div className="space-y-4">
                {Object.entries(categories).map(
                  ([name, count]) => (
                    <div key={name}>
                      <div className="mb-2 flex justify-between text-sm">
                        <span>{label(name)}</span>
                        <span>{count}</span>
                      </div>

                      <div className="h-3 overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-indigo-500"
                          style={{
                            width: `${
                              (count /
                                Math.max(findingCount, 1)) *
                              100
                            }%`,
                          }}
                        />
                      </div>
                    </div>
                  )
                )}

                {findingCount === 0 && (
                  <p className="text-sm text-slate-500">
                    No findings reported.
                  </p>
                )}
              </div>
            </Panel>
          </div>

          <Panel title="Finding severity">
            <div className="flex flex-wrap gap-3">
              {Object.entries(severities).map(
                ([severity, count]) => (
                  <div
                    key={severity}
                    className="flex items-center gap-3 rounded-lg border border-slate-200 p-3"
                  >
                    <StatusBadge status={severity} />
                    <strong>{count}</strong>
                  </div>
                )
              )}
            </div>
          </Panel>

          <Panel title="Investigate traces">
            <div className="grid gap-3 md:grid-cols-3">
              <input
                className="studio-input"
                placeholder="Search questions..."
                value={search}
                onChange={(event) =>
                  setSearch(event.target.value)
                }
              />

              <select
                className="studio-input"
                value={failureFilter}
                onChange={(event) =>
                  setFailureFilter(event.target.value)
                }
              >
                <option value="all">
                  All failure types
                </option>

                {Object.keys(distribution).map(
                  (name) => (
                    <option key={name} value={name}>
                      {label(name)}
                    </option>
                  )
                )}
              </select>

              <select
                className="studio-input"
                value={severityFilter}
                onChange={(event) =>
                  setSeverityFilter(event.target.value)
                }
              >
                <option value="all">
                  All severities
                </option>

                {Object.keys(severities).map(
                  (name) => (
                    <option key={name} value={name}>
                      {label(name)}
                    </option>
                  )
                )}
              </select>
            </div>

            <div className="mt-5 space-y-4">
              {filtered.map((result) => {
                const diagnosis = result.diagnosis!;

                return (
                  <article
                    key={result.trace_id}
                    className="space-y-4 rounded-xl border border-slate-200 p-4"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <p className="text-xs text-slate-400">
                          Trace #{result.trace_id}
                        </p>

                        <h3 className="mt-1 font-semibold">
                          {result.question}
                        </h3>
                      </div>

                      <StatusBadge
                        status={diagnosis.failure_type}
                      />
                    </div>

                    <p className="text-sm text-slate-600">
                      {diagnosis.explanation}
                    </p>

                    <div className="grid gap-3 sm:grid-cols-3">
                      <MetricCard
                        label="Recall"
                        value={percentage(
                          result.metrics.recall_at_k
                        )}
                      />

                      <MetricCard
                        label="Citation validity"
                        value={percentage(
                          result.metrics.citation_validity
                        )}
                      />

                      <MetricCard
                        label="Diagnostic faithfulness"
                        value={percentage(
                          result.faithfulness_reliability
                            ?.diagnostic_score
                        )}
                      />
                    </div>

                    {diagnosis.findings.map(
                      (finding, index) => (
                        <div
                          key={index}
                          className="rounded-lg bg-slate-50 p-4"
                        >
                          <div className="flex flex-wrap items-center gap-2">
                            <strong className="text-sm">
                              {label(finding.code)}
                            </strong>

                            {finding.severity && (
                              <StatusBadge
                                status={finding.severity}
                              />
                            )}
                          </div>

                          <p className="mt-2 text-sm text-slate-600">
                            {finding.message}
                          </p>

                          <div className="mt-3">
                            <EvidenceDetails
                              title="Finding evidence"
                              data={finding}
                            />
                          </div>
                        </div>
                      )
                    )}

                    {result.evaluation_errors.length >
                      0 && (
                      <EvidenceDetails
                        title="Evaluation errors"
                        data={result.evaluation_errors}
                      />
                    )}

                    <Link
                      href={`/trace-inspector?trace=${result.trace_id}`}
                      className="text-sm font-medium text-indigo-600"
                    >
                      Inspect complete trace →
                    </Link>
                  </article>
                );
              })}

              {filtered.length === 0 && (
                <EmptyState
                  title="No matching traces"
                  description="Change the search or selected filters."
                />
              )}
            </div>
          </Panel>
        </>
      )}

      <Panel title="Continue your analysis">
        <Link
          href="/advisor"
          className="studio-button-primary"
        >
          Open Improvement Advisor →
        </Link>
      </Panel>
    </div>
  );
}