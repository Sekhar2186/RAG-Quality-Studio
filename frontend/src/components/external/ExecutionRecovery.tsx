
"use client";

import Link from "next/link";

import {
  useRef,
  useState,
} from "react";

import {
  Database,
  RefreshCw,
  ShieldAlert,
  CheckCircle2,
  Loader2,
} from "lucide-react";

import {
  Panel,
  ErrorState,
} from "@/components/ui/StudioUI";

import {
  EvidenceDetails,
} from "@/components/ui/AssessmentUI";

import EvaluationOptions from "@/components/ui/EvaluationOptions";

import {
  externalExecutionsApi,
  externalAssessmentsApi,
} from "@/lib/api";

import {
  getErrorMessage,
  formatLabel,
} from "@/lib/formatters";

import {
  DEFAULT_ASSESSMENT_OPTIONS,
} from "@/types/external-assessment";

import type {
  ExternalAssessmentOptions,
  ExternalAssessmentResponse,
} from "@/types/external-assessment";

import type {
  ExternalExecutionDetail,
} from "@/types/external-execution";

export default function ExecutionRecovery({
  execution,
  onUpdated,
  onBusyChange,
}: {
  execution: ExternalExecutionDetail;
  onUpdated: (
    execution: ExternalExecutionDetail
  ) => void;
  onBusyChange: (busy: boolean) => void;
}) {
  const [config, setConfig] =
    useState<ExternalAssessmentOptions>({
      ...DEFAULT_ASSESSMENT_OPTIONS,
    });

  const [busy, setBusy] =
    useState<"persist" | "evaluate" | null>(
      null
    );

  const [confirmed, setConfirmed] =
    useState(false);

  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [assessment, setAssessment] =
    useState<ExternalAssessmentResponse | null>(
      null
    );

  const submitting = useRef(false);

  const eligible =
    execution.status === "completed" &&
    execution.total_count > 0 &&
    execution.completed_count ===
      execution.total_count &&
    execution.successful_count ===
      execution.total_count &&
    execution.failed_count === 0 &&
    execution.results.length ===
      execution.total_count &&
    execution.results.every(
      (result) =>
        result.status === "success" &&
        result.normalized_trace !== null
    );

  const validConfig =
    Number.isInteger(config.k) &&
    config.k >= 1 &&
    config.k <= 100 &&
    (!config.include_advice ||
      config.include_diagnosis);

  async function recoverTraces() {
    if (
      submitting.current ||
      !eligible ||
      execution.external_run_id !== null
    ) {
      return;
    }

    submitting.current = true;
    setBusy("persist");
    onBusyChange(true);
    setError("");
    setNotice("");

    try {
      const updated =
        await externalExecutionsApi.persist(
          execution.id
        );

      onUpdated(updated);

      setNotice(
        updated.external_run_id !== null
          ? `Trace persistence completed. External run #${updated.external_run_id} is linked.`
          : "Persistence returned without a linked external run. Inspect the execution before continuing."
      );
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      submitting.current = false;
      setBusy(null);
      onBusyChange(false);
    }
  }

  async function evaluateStoredResponses() {
    if (
      submitting.current ||
      !eligible ||
      !validConfig ||
      !confirmed
    ) {
      return;
    }

    const proceed = window.confirm(
      `Evaluate stored responses from execution #${execution.id}? No benchmark questions will be resent. A successful evaluation creates a new report.`
    );

    if (!proceed) return;

    submitting.current = true;
    setBusy("evaluate");
    onBusyChange(true);
    setError("");
    setNotice("");
    setAssessment(null);

    try {
      const result =
        await externalAssessmentsApi.evaluate(
          execution.id,
          config
        );

      setAssessment(result);

      try {
        const updated =
          await externalExecutionsApi.get(
            execution.id
          );

        onUpdated(updated);
      } catch (refreshError) {
        setNotice(
          `Evaluation returned an outcome, but refreshing the execution failed: ${getErrorMessage(refreshError)}`
        );
      }
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      submitting.current = false;
      setBusy(null);
      setConfirmed(false);
      onBusyChange(false);
    }
  }

  return (
    <Panel
      title="Execution recovery"
      description="Recover eligible assessment stages using previously collected benchmark responses."
    >
      {!eligible ? (
        <div className="space-y-4">
          <div className="flex items-start gap-3 rounded-lg border border-amber-200 bg-amber-50 p-4">
            <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />

            <div>
              <p className="text-sm font-semibold text-amber-900">
                Recovery unavailable
              </p>

              <p className="mt-2 text-sm leading-6 text-amber-800">
                Only fully successful benchmarks
                with all normalized responses
                available can be recovered.
              </p>

              <p className="mt-2 text-sm leading-6 text-amber-800">
                For failed or partially completed
                executions, inspect the individual
                request errors before starting a
                new assessment.
              </p>
            </div>
          </div>

          <Link
            href="/external-assessments"
            className="studio-button-primary inline-flex items-center gap-2"
          >
            Open Automated Assessment
          </Link>
        </div>
      ) : (
        <div className="space-y-6">
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-emerald-800">
              <CheckCircle2 className="h-4 w-4" />
              Benchmark eligible for recovery
            </div>

            <p className="mt-2 text-sm text-emerald-700">
              All selected benchmark requests
              completed successfully.
            </p>
          </div>

          <section className="space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">
              1. Trace persistence
            </h3>

            {execution.external_run_id !== null ? (
              <p className="text-sm text-slate-600">
                External run #
                {execution.external_run_id}
                {" is already linked."}
              </p>
            ) : (
              <>
                <p className="text-sm leading-6 text-slate-500">
                  Recover the external trace run
                  without repeating the benchmark.
                </p>

                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={recoverTraces}
                  className="studio-button-secondary inline-flex items-center gap-2 disabled:opacity-50"
                >
                  {busy === "persist" ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Database className="h-4 w-4" />
                  )}

                  {busy === "persist"
                    ? "Recovering traces..."
                    : "Recover trace persistence"}
                </button>
              </>
            )}
          </section>

          <section className="space-y-4 border-t border-slate-200 pt-5">
            <h3 className="text-sm font-semibold text-slate-900">
              2. Evaluate stored responses
            </h3>

            <p className="text-sm leading-6 text-slate-500">
              Select the evaluation configuration
              explicitly. The original assessment
              options may not be recoverable from
              execution history.
            </p>

            <EvaluationOptions
              config={config}
              disabled={busy !== null}
              onChange={(next) => {
                setConfig(next);
                setConfirmed(false);
              }}
            />

            <label className="flex items-start gap-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
              <input
                type="checkbox"
                checked={confirmed}
                disabled={busy !== null}
                onChange={(event) =>
                  setConfirmed(
                    event.target.checked
                  )
                }
                className="mt-1 h-4 w-4 accent-indigo-600"
              />

              <span className="text-sm leading-6 text-slate-700">
                I confirm these evaluation options
                and understand that a successful
                evaluation creates a new report.
              </span>
            </label>

            <button
              type="button"
              disabled={
                busy !== null ||
                !confirmed ||
                !validConfig
              }
              onClick={evaluateStoredResponses}
              className="studio-button-primary inline-flex items-center gap-2 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {busy === "evaluate" ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <RefreshCw className="h-4 w-4" />
              )}

              {busy === "evaluate"
                ? "Evaluating stored responses..."
                : "Evaluate stored responses"}
            </button>

            {busy === "evaluate" && (
              <p
                role="status"
                className="text-xs text-slate-500"
              >
                Evaluation may take time when
                local embedding or faithfulness
                models are enabled.
              </p>
            )}
          </section>
        </div>
      )}

      {error && (
        <div className="mt-5">
          <ErrorState message={error} />
        </div>
      )}

      {notice && (
        <p
          role="status"
          className="mt-5 rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700"
        >
          {notice}
        </p>
      )}

      {assessment && (
        <div className="mt-6 space-y-4 border-t border-slate-200 pt-5">
          <h3 className="font-semibold text-slate-900">
            Recovery outcome
          </h3>

          <dl className="grid gap-4 sm:grid-cols-2">
            {[
              {
                label: "Assessment",
                value: formatLabel(
                  assessment.assessment_status
                ),
              },
              {
                label: "Trace persistence",
                value: formatLabel(
                  assessment.persistence_status
                ),
              },
              {
                label: "Quality evaluation",
                value: formatLabel(
                  assessment.evaluation_status
                ),
              },
              {
                label: "Report ID",
                value:
                  assessment.report_id ??
                  "Unavailable",
              },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-lg bg-slate-50 p-3"
              >
                <dt className="text-xs text-slate-500">
                  {item.label}
                </dt>

                <dd className="mt-1 text-sm font-medium">
                  {item.value}
                </dd>
              </div>
            ))}
          </dl>

          {assessment.error_message && (
            <ErrorState
              message={
                assessment.error_message
              }
            />
          )}

          {assessment.warnings.map(
            (warning, index) => (
              <p
                key={index}
                className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800"
              >
                {warning}
              </p>
            )
          )}

          {assessment.report_id !== null && (
            <Link
              href="/reports"
              className="studio-button-secondary inline-flex"
            >
              Open Reports
            </Link>
          )}

          <EvidenceDetails
            title="Inspect complete recovery response"
            data={assessment}
          />
        </div>
      )}
    </Panel>
  );
}
