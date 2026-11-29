"use client";

import { useEffect, useState } from "react";

import {
  Download,
  FileText,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Database,
  Eye,
  Search,
  CheckCircle2,
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

import { reportsApi } from "@/lib/api";

import type {
  AssessmentReportSummary,
  AssessmentReportDetail,
  ExportFormat,
  ReportType,
} from "@/types/reports";

const PAGE_SIZE = 50;

const REPORT_TYPES: ReportType[] = [
  "evaluation",
  "comparison",
  "readiness",
];

const EXPORT_FORMATS: ExportFormat[] = [
  "pdf",
  "csv",
  "json",
];

const REPORT_LABELS: Record<ReportType, string> = {
  evaluation: "External evaluation",
  comparison: "Optimization comparison",
  readiness: "Deployment readiness",
};

const REPORT_COLORS: Record<ReportType, string> = {
  evaluation:
    "bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300",
  comparison:
    "bg-violet-100 text-violet-700 dark:bg-violet-950 dark:text-violet-300",
  readiness:
    "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
};

function errorMessage(error: unknown) {
  return error instanceof Error
    ? error.message
    : "An unexpected error occurred.";
}

function formatDate(value: string) {
  const normalized =
    value.endsWith("Z") ||
    /[+-]\d{2}:\d{2}$/.test(value)
      ? value
      : `${value}Z`;

  const date = new Date(normalized);

  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString();
}

export default function ReportHistory() {
  const [reports, setReports] =
    useState<AssessmentReportSummary[]>([]);

  const [filter, setFilter] =
    useState<ReportType | "all">("all");

  const [projectId, setProjectId] =
    useState<number | undefined>(undefined);

  const [projectInput, setProjectInput] =
    useState("");

  const [search, setSearch] = useState("");

  const [offset, setOffset] = useState(0);

  const [refreshKey, setRefreshKey] = useState(0);

  const [loading, setLoading] = useState(true);

  const [busy, setBusy] = useState(false);

  const [error, setError] = useState("");

  const [message, setMessage] = useState("");

  const [selected, setSelected] =
    useState<AssessmentReportDetail | null>(null);

  const [integrity, setIntegrity] =
    useState<Record<number, boolean>>({});

  const [pendingDelete, setPendingDelete] =
    useState<AssessmentReportSummary | null>(null);

  useEffect(() => {
    let cancelled = false;

    reportsApi
      .list(
        projectId,
        filter === "all" ? undefined : filter,
        offset,
      )
      .then((result) => {
        if (!cancelled) {
          setReports(result);
          setError("");
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setReports([]);
          setError(errorMessage(error));
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [projectId, filter, offset, refreshKey]);

  function refresh() {
    setLoading(true);
    setError("");
    setIntegrity({});
    setSelected(null);
    setRefreshKey((value) => value + 1);
  }

  async function perform(
    action: () => Promise<void>,
  ) {
    setBusy(true);
    setError("");
    setMessage("");

    try {
      await action();
    } catch (error) {
      setError(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  function applyProjectFilter() {
    const value = projectInput.trim();

    if (
      value &&
      (
        !/^\d+$/.test(value) ||
        !Number.isSafeInteger(Number(value)) ||
        Number(value) <= 0
      )
    ) {
      setError("Enter a valid positive project ID.");
      return;
    }

    setProjectId(
      value ? Number(value) : undefined,
    );

    setOffset(0);
    setMessage("");
    refresh();
  }

  function download(
    report: AssessmentReportSummary,
    format: ExportFormat,
  ) {
    void perform(async () => {
      await reportsApi.download(
        report.id,
        report.report_type,
        format,
      );

      setMessage(
        `Report #${report.id} exported as ${format.toUpperCase()}.`,
      );
    });
  }

  function verify(reportId: number) {
    void perform(async () => {
      const result = await reportsApi.verify(
        reportId,
      );

      setIntegrity((previous) => ({
        ...previous,
        [reportId]: result.integrity_verified,
      }));

      if (result.integrity_verified) {
        setMessage(
          `Report #${reportId}: payload integrity verified.`,
        );
      } else {
        setError(
          `Report #${reportId}: integrity verification failed.`,
        );
      }
    });
  }

  function inspect(reportId: number) {
    void perform(async () => {
      const report = await reportsApi.get(
        reportId,
      );

      setSelected(report);

      setIntegrity((previous) => ({
        ...previous,
        [reportId]: report.integrity_verified,
      }));
    });
  }

  function confirmDelete() {
    if (!pendingDelete) {
      return;
    }

    const reportId = pendingDelete.id;

    void perform(async () => {
      await reportsApi.remove(reportId);

      setPendingDelete(null);

      if (selected?.id === reportId) {
        setSelected(null);
      }

      setMessage(`Report #${reportId} deleted.`);

      if (reports.length === 1 && offset > 0) {
        setOffset((value) =>
          Math.max(0, value - PAGE_SIZE),
        );
      }

      refresh();
    });
  }

  const query = search.trim().toLowerCase();

  const visibleReports = reports.filter((report) => {
    const text = [
      report.title,
      REPORT_LABELS[report.report_type],
      `report ${report.id}`,
      `project ${report.project_id}`,
      `runs ${report.source_run_ids.join(" ")}`,
      ...report.source_run_ids.map(
        (runId) => `run ${runId}`,
      ),
    ]
      .join(" ")
      .toLowerCase();

    return text.includes(query);
  });

  return (
    <section className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-900 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Database className="h-5 w-5 text-blue-500" />

            <h2 className="text-xl font-semibold">
              Saved assessment history
            </h2>
          </div>

          <p className="mt-2 text-sm text-slate-500">
            Persistent assessment records stored in SQLite.
          </p>
        </div>

        <button
          className="studio-button-secondary"
          onClick={() => {
            setMessage("");
            refresh();
          }}
          disabled={loading || busy}
        >
          <RefreshCw
            className={`h-4 w-4 ${
              loading ? "animate-spin" : ""
            }`}
          />

          Refresh
        </button>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        {REPORT_TYPES.map((reportType) => (
          <div
            key={reportType}
            className="rounded-xl border border-slate-200 p-4 dark:border-slate-700"
          >
            <p className="text-xs text-slate-500">
              {REPORT_LABELS[reportType]}
            </p>

            <p className="mt-2 text-2xl font-semibold">
              {loading
                ? "—"
                : reports.filter(
                    (report) =>
                      report.report_type === reportType,
                  ).length}
            </p>

            <p className="mt-1 text-xs text-slate-500">
              On loaded page
            </p>
          </div>
        ))}
      </div>

      <div className="grid gap-3 lg:grid-cols-3">
        <div>
          <label
            htmlFor="report-search"
            className="studio-label"
          >
            Search loaded reports
          </label>

          <div className="relative mt-1">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />

            <input
              id="report-search"
              className="studio-input w-full pl-9"
              placeholder="Title, report or run ID"
              value={search}
              onChange={(event) =>
                setSearch(event.target.value)
              }
            />
          </div>
        </div>

        <div>
          <label
            htmlFor="report-type"
            className="studio-label"
          >
            Report type
          </label>

          <select
            id="report-type"
            className="studio-input mt-1 w-full"
            value={filter}
            disabled={loading || busy}
            onChange={(event) => {
              setFilter(
                event.target.value as ReportType | "all",
              );

              setOffset(0);
              setMessage("");
              refresh();
            }}
          >
            <option value="all">
              All report types
            </option>

            {REPORT_TYPES.map((reportType) => (
              <option
                key={reportType}
                value={reportType}
              >
                {REPORT_LABELS[reportType]}
              </option>
            ))}
          </select>
        </div>

        <form
          onSubmit={(event) => {
            event.preventDefault();
            applyProjectFilter();
          }}
        >
          <label
            htmlFor="report-project"
            className="studio-label"
          >
            Project ID
          </label>

          <div className="mt-1 flex gap-2">
            <input
              id="report-project"
              className="studio-input min-w-0 flex-1"
              inputMode="numeric"
              placeholder="All projects"
              value={projectInput}
              onChange={(event) =>
                setProjectInput(event.target.value)
              }
            />

            <button
              type="submit"
              className="studio-button-secondary"
              disabled={loading || busy}
            >
              Apply
            </button>
          </div>
        </form>
      </div>

      <p className="text-xs text-slate-500">
        Search applies to the loaded page.
        Project and report-type filters are applied
        by the backend.
      </p>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-red-300 bg-red-50 p-4 text-sm text-red-800"
        >
          {error}
        </div>
      )}

      {message && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-emerald-300 bg-emerald-50 p-4 text-sm text-emerald-800"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" />

          {message}
        </div>
      )}

      {loading ? (
        <div className="rounded-xl border border-slate-200 p-10 text-center text-sm text-slate-500 dark:border-slate-700">
          Loading saved assessments...
        </div>
      ) : visibleReports.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 p-10 text-center dark:border-slate-700">
          <FileText className="mx-auto mb-4 h-10 w-10 text-slate-400" />

          <h3 className="font-semibold">
            {error
              ? "Reports could not be loaded"
              : "No matching reports"}
          </h3>

          <p className="mt-2 text-sm text-slate-500">
            {error
              ? "Refresh to try again."
              : "Adjust the filters or create a new assessment."}
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {visibleReports.map((report) => (
            <article
              key={report.id}
              className="rounded-xl border border-slate-200 p-5 transition-colors hover:border-blue-300 dark:border-slate-700"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <span
                    className={`inline-flex rounded-md px-2.5 py-1 text-xs font-medium ${
                      REPORT_COLORS[report.report_type]
                    }`}
                  >
                    {REPORT_LABELS[report.report_type]}
                  </span>

                  <h3 className="mt-3 wrap-break-word font-semibold">
                    {report.title}
                  </h3>

                  <p className="mt-2 text-xs leading-5 text-slate-500">
                    Report #{report.id}
                    {" · "}
                    Project #{report.project_id}
                    {" · "}
                    Runs {report.source_run_ids.join(", ")}
                  </p>

                  <p className="mt-1 text-xs text-slate-500">
                    {formatDate(report.created_at)}
                  </p>

                  {integrity[report.id] !== undefined && (
                    <p
                      className={`mt-2 flex items-center gap-1.5 text-xs font-medium ${
                        integrity[report.id]
                          ? "text-emerald-600"
                          : "text-red-600"
                      }`}
                    >
                      {integrity[report.id] ? (
                        <CheckCircle2 className="h-4 w-4" />
                      ) : (
                        <AlertTriangle className="h-4 w-4" />
                      )}

                      {integrity[report.id]
                        ? "Payload verified"
                        : "Integrity verification failed"}
                    </p>
                  )}
                </div>

                <button
                  className="studio-button-secondary"
                  disabled={busy}
                  onClick={() =>
                    setPendingDelete(report)
                  }
                  aria-label={`Delete report ${report.id}`}
                >
                  <Trash2 className="h-4 w-4 text-red-500" />
                </button>
              </div>

              <div className="mt-5 flex flex-wrap gap-2 border-t border-slate-100 pt-4 dark:border-slate-800">
                {EXPORT_FORMATS.map((format) => (
                  <button
                    key={format}
                    disabled={busy}
                    className={
                      format === "pdf"
                        ? "studio-button"
                        : "studio-button-secondary"
                    }
                    onClick={() =>
                      download(report, format)
                    }
                  >
                    <Download className="h-4 w-4" />

                    {format.toUpperCase()}
                  </button>
                ))}

                <button
                  className="studio-button-secondary"
                  disabled={busy}
                  onClick={() => verify(report.id)}
                >
                  <ShieldCheck className="h-4 w-4" />

                  Verify
                </button>

                <button
                  className="studio-button-secondary"
                  disabled={busy}
                  onClick={() => inspect(report.id)}
                >
                  <Eye className="h-4 w-4" />

                  Inspect
                </button>
              </div>
            </article>
          ))}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          className="studio-button-secondary"
          disabled={offset === 0 || loading || busy}
          onClick={() => {
            setOffset((value) =>
              Math.max(0, value - PAGE_SIZE),
            );

            setMessage("");
            refresh();
          }}
        >
          <ChevronLeft className="h-4 w-4" />

          Previous
        </button>

        <p className="text-xs text-slate-500">
          Page {Math.floor(offset / PAGE_SIZE) + 1}
          {" · "}
          {loading
            ? "Loading"
            : `${visibleReports.length} displayed`}
        </p>

        <button
          className="studio-button-secondary"
          disabled={
            reports.length < PAGE_SIZE ||
            loading ||
            busy
          }
          onClick={() => {
            setOffset((value) => value + PAGE_SIZE);

            setMessage("");
            refresh();
          }}
        >
          Next

          <ChevronRight className="h-4 w-4" />
        </button>
      </div>

      {selected && (
        <div className="space-y-4 rounded-xl border border-slate-200 p-5 dark:border-slate-700">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="font-semibold">
              Report #{selected.id} — Saved evidence
            </h3>

            <button
              className="studio-button-secondary"
              onClick={() => setSelected(null)}
            >
              Close
            </button>
          </div>

          <p className="text-sm">
            {selected.title}
          </p>

          <p className="text-sm">
            Payload integrity:{" "}

            <span
              className={
                selected.integrity_verified
                  ? "font-medium text-emerald-600"
                  : "font-medium text-red-600"
              }
            >
              {selected.integrity_verified
                ? "Verified"
                : "Verification failed"}
            </span>
          </p>

          <p className="break-all font-mono text-xs text-slate-500">
            SHA-256: {selected.payload_hash}
          </p>

          <pre className="max-h-125 overflow-auto rounded-xl bg-slate-950 p-4 text-xs leading-relaxed text-slate-200">
            {JSON.stringify(
              selected.payload,
              null,
              2,
            )}
          </pre>
        </div>
      )}

      {pendingDelete && (
        <div
          role="dialog"
          aria-labelledby="delete-report-title"
          className="rounded-xl border border-red-300 bg-red-50 p-5 text-slate-900"
        >
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-5 w-5 text-red-600" />

            <h3
              id="delete-report-title"
              className="font-semibold"
            >
              Delete saved report?
            </h3>
          </div>

          <p className="mt-3 text-sm">
            Report #{pendingDelete.id}:{" "}
            {pendingDelete.title}
          </p>

          <p className="mt-2 text-sm text-slate-600">
            This permanently deletes the saved
            assessment snapshot. The original RAG
            runs will remain available.
          </p>

          <div className="mt-4 flex flex-wrap gap-3">
            <button
              className="studio-button-secondary"
              disabled={busy}
              onClick={() => setPendingDelete(null)}
            >
              Cancel
            </button>

            <button
              className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
              disabled={busy}
              onClick={confirmDelete}
            >
              {busy ? "Deleting..." : "Delete report"}
            </button>
          </div>
        </div>
      )}

      <p className="text-xs leading-5 text-slate-500">
        Exports use saved assessment evidence and do not
        rerun AI models. Integrity checks establish
        payload consistency, not factual correctness
        or deployment safety.
      </p>
    </section>
  );
}