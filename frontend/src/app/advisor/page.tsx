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
  asRecord,
  asRecords,
  display,
  label,
  EvidenceDetails,
  EvidenceList,
  MissingEvaluation,
  downloadJSON,
} from "@/components/ui/AssessmentUI";

import {
  useAssessments,
} from "@/context/AssessmentContext";

const sections = [
  {
    key: "rag_improvements",
    title: "RAG system improvements",
    description:
      "Correct retrieval, generation and citation problems.",
  },
  {
    key: "evaluator_improvements",
    title: "Evaluator improvements",
    description:
      "Investigate unreliable or unsuccessful evaluator execution.",
  },
  {
    key: "evaluation_improvements",
    title: "Evaluation coverage improvements",
    description:
      "Collect missing evidence and improve benchmark coverage.",
  },
] as const;

export default function AdvisorPage() {
  const { evaluation } = useAssessments();

  const [priority, setPriority] =
    useState("all");

  if (!evaluation) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Improvement advisor"
          description="Convert detected failures into actionable improvements."
        />

        <MissingEvaluation />
      </div>
    );
  }

  const plan = evaluation.run_improvement_plan;

  if (!plan) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Improvement advisor"
          description="Evidence-backed improvement recommendations."
        />

        <EmptyState
          title="Improvement plan unavailable"
          description="Run an evaluation with Improvement Advisor enabled."
          action={
            <Link
              href="/evaluation-studio"
              className="studio-button-primary"
            >
              Execute evaluation
            </Link>
          }
        />
      </div>
    );
  }

  const groups = sections.map((section) => ({
    ...section,
    recommendations: asRecords(plan[section.key]),
  }));

  const recommendations = groups.flatMap(
    (group) => group.recommendations
  );

  const highPriority = recommendations.filter(
    (item) => item.priority === "high"
  ).length;

  const manualReview = recommendations.filter(
    (item) => item.requires_manual_review === true
  ).length;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Improvement advisor"
        description="Prioritized corrective actions and measurable validation targets derived from evaluation evidence."
        actions={
          <button
            className="studio-button-secondary"
            onClick={() =>
              downloadJSON(
                `improvement-plan-${evaluation.run_id}.json`,
                plan
              )
            }
          >
            Export improvement plan
          </button>
        }
      />

      <Panel title="Assessment source">
        <p className="text-sm text-slate-600">
          {evaluation.source_name} · Run #
          {evaluation.run_id}
        </p>
      </Panel>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Recommendation groups"
          value={recommendations.length}
        />

        <MetricCard
          label="High priority"
          value={highPriority}
        />

        <MetricCard
          label="RAG improvements"
          value={groups[0].recommendations.length}
        />

        <MetricCard
          label="Groups marked for manual review"
          value={manualReview}
        />
      </div>

      <Panel title="Recommendation filter">
        <select
          className="studio-input max-w-xs"
          value={priority}
          onChange={(event) =>
            setPriority(event.target.value)
          }
        >
          <option value="all">All priorities</option>
          <option value="high">High priority</option>
          <option value="medium">Medium priority</option>
          <option value="low">Low priority</option>
        </select>
      </Panel>

      {groups.map((group) => {
        const filtered = group.recommendations.filter(
          (item) =>
            priority === "all" ||
            item.priority === priority
        );

        return (
          <Panel
            key={group.key}
            title={group.title}
            description={group.description}
          >
            {filtered.length === 0 ? (
              <p className="text-sm text-slate-500">
                No matching recommendations reported.
              </p>
            ) : (
              <div className="space-y-4">
                {filtered.map((item, index) => {
                  const checks = asRecords(
                    item.validation_checks
                  );

                  const affectedIds = Array.isArray(
                    item.affected_trace_ids
                  )
                    ? item.affected_trace_ids
                    : [];

                  return (
                    <article
                      key={index}
                      className="space-y-4 rounded-xl border border-slate-200 p-5"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <h3 className="font-semibold">
                          {display(
                            item.title ??
                              label(
                                String(
                                  item.group_code ??
                                    "Recommendation"
                                )
                              )
                          )}
                        </h3>

                        <StatusBadge
                          status={String(
                            item.priority ?? "unspecified"
                          )}
                        />
                      </div>

                      <p className="text-sm text-slate-600">
                        Component:{" "}
                        {label(
                          String(
                            item.component ?? "unspecified"
                          )
                        )}
                      </p>

                      <div className="grid gap-3 sm:grid-cols-2">
                        <MetricCard
                          label="Affected traces"
                          value={display(
                            item.affected_trace_count ??
                              item.affected_count
                          )}
                        />

                        <MetricCard
                          label="Validation checks"
                          value={checks.length}
                        />
                      </div>

                      <div>
                        <h4 className="mb-2 text-sm font-semibold">
                          Recommended actions
                        </h4>

                        <EvidenceList
                          values={
                            item.actions ??
                            item.recommended_actions
                          }
                        />
                      </div>

                      {affectedIds.length > 0 && (
                        <div className="flex flex-wrap gap-2">
                          {affectedIds.map((id, i) => (
                            <Link
                              key={i}
                              href={`/trace-inspector?trace=${id}`}
                              className="rounded-md border border-indigo-200 bg-indigo-50 px-3 py-2 text-xs text-indigo-700"
                            >
                              Trace #{String(id)}
                            </Link>
                          ))}
                        </div>
                      )}

                      {checks.length > 0 && (
                        <div className="overflow-x-auto">
                          <table className="w-full text-left text-sm">
                            <thead className="bg-slate-50 text-slate-500">
                              <tr>
                                <th className="p-3">Trace</th>
                                <th className="p-3">Metric</th>
                                <th className="p-3">Current</th>
                                <th className="p-3">Target</th>
                              </tr>
                            </thead>

                            <tbody>
                              {checks.map((check, i) => {
                                const validation =
                                  asRecord(check.validation);

                                return (
                                  <tr
                                    key={i}
                                    className="border-b border-slate-100"
                                  >
                                    <td className="p-3">
                                      {display(check.trace_id)}
                                    </td>

                                    <td className="p-3">
                                      {label(
                                        String(
                                          check.metric ??
                                            validation.metric ??
                                            "unspecified"
                                        )
                                      )}
                                    </td>

                                    <td className="p-3">
                                      {display(
                                        check.current_value ??
                                          validation.current_value
                                      )}
                                    </td>

                                    <td className="p-3">
                                      {display(
                                        check.target_value ??
                                          check.target ??
                                          validation.target_value ??
                                          validation.target
                                      )}
                                    </td>
                                  </tr>
                                );
                              })}
                            </tbody>
                          </table>
                        </div>
                      )}

                      <EvidenceDetails
                        title="Complete recommendation evidence"
                        data={item}
                      />
                    </article>
                  );
                })}
              </div>
            )}
          </Panel>
        );
      })}

      <Panel title="Validate your improvements">
        <p className="mb-4 text-sm text-slate-600">
          Apply the recommended changes to the external
          RAG application, import its updated traces,
          and compare both versions. Recommendations
          alone do not establish that a problem has
          been resolved.
        </p>

        <Link
          href="/comparison"
          className="studio-button-primary"
        >
          Compare RAG versions →
        </Link>
      </Panel>

      <EvidenceDetails
        title="Complete run improvement plan"
        data={plan}
      />
    </div>
  );
}