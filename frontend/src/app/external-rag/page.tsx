"use client";

import Link from "next/link";

import {
    useEffect,
    useState,
} from "react";

import type { FormEvent } from "react";

import {
    Upload,
    Eye,
    Play,
    FileJson,
} from "lucide-react";

import {
    api,
    externalApi,
} from "@/lib/api";

import type { Project } from "@/lib/api";

import type {
    ExternalRun,
    ExternalRunDetail,
} from "@/types/external-rag";

import {
    PageHeader,
    Panel,
    MetricCard,
    LoadingState,
    ErrorState,
    EmptyState,
} from "@/components/ui/StudioUI";

import {
    formatDate,
    formatMetric,
    getErrorMessage,
} from "@/lib/formatters";

export default function ExternalRAGPage() {
    const [projects, setProjects] =
        useState<Project[]>([]);

    const [runs, setRuns] =
        useState<ExternalRun[]>([]);

    const [projectId, setProjectId] =
        useState("");

    const [file, setFile] =
        useState<File | null>(null);

    const [fileKey, setFileKey] = useState(0);

    const [selectedRun, setSelectedRun] =
        useState<ExternalRunDetail | null>(null);

    const [loading, setLoading] =
        useState(true);

    const [busy, setBusy] =
        useState(false);

    const [error, setError] =
        useState("");

    const [success, setSuccess] =
        useState("");

    useEffect(() => {
        let active = true;

        Promise.all([
            api.getProjects(),
            externalApi.getRuns(),
        ])
            .then(([projectData, runData]) => {
                if (!active) return;

                setProjects(projectData);
                setRuns(runData);
            })
            .catch((err) => {
                if (active) {
                    setError(getErrorMessage(err));
                }
            })
            .finally(() => {
                if (active) setLoading(false);
            });

        return () => {
            active = false;
        };
    }, []);

    const filteredRuns = projectId
        ? runs.filter(
            (run) =>
                run.project_id === Number(projectId)
        )
        : runs;

    async function importTraces(
        event: FormEvent<HTMLFormElement>
    ) {
        event.preventDefault();

        if (!projectId || !file || busy) return;

        setError("");
        setSuccess("");

        if (!/\.(json|csv)$/i.test(file.name)) {
            setError("Select a JSON or CSV file.");
            return;
        }

        if (file.size > 5 * 1024 * 1024) {
            setError(
                "The maximum supported file size is 5 MB."
            );
            return;
        }

        setBusy(true);

        try {
            await externalApi.importRun(
                Number(projectId),
                file
            );

            setSuccess("Trace import completed.");
            setFile(null);
            setFileKey((value) => value + 1);

            const updated =
                await externalApi.getRuns();

            setRuns(updated);
        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
            setBusy(false);
        }
    }

    async function inspectRun(runId: number) {
        setBusy(true);
        setError("");
        setSelectedRun(null);

        try {
            const detail =
                await externalApi.getRun(runId);

            setSelectedRun(detail);
        } catch (err) {
            setError(getErrorMessage(err));
        } finally {
            setBusy(false);
        }
    }

    if (loading) {
        return (
            <LoadingState message="Loading external runs..." />
        );
    }

    return (
        <div className="space-y-7">
            <PageHeader
                title="External trace management"
                description="Import and inspect execution traces from external RAG applications independently of their frameworks or language models."
            />

            {error && (
                <ErrorState message={error} />
            )}

            {success && (
                <div
                    role="status"
                    className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-700"
                >
                    {success}
                </div>
            )}

            <div className="grid gap-4 md:grid-cols-3">
                <MetricCard
                    label="External runs"
                    value={filteredRuns.length}
                />

                <MetricCard
                    label="Imported traces"
                    value={filteredRuns.reduce(
                        (total, run) =>
                            total + run.trace_count,
                        0
                    )}
                />

                <MetricCard
                    label="Supported formats"
                    value="JSON / CSV"
                    description="Maximum 5 MB per import"
                />
            </div>

            <Panel
                title="Import external traces"
                description="Select a project and upload a supported trace collection."
            >
                <form
                    onSubmit={importTraces}
                    className="space-y-5"
                >
                    <div className="grid gap-4 md:grid-cols-2">
                        <label>
                            <span className="studio-label">
                                Project
                            </span>

                            <select
                                className="studio-input"
                                value={projectId}
                                disabled={busy}
                                onChange={(event) => {
                                    setProjectId(event.target.value);
                                    setSelectedRun(null);
                                }}
                                required
                            >
                                <option value="">
                                    Select project
                                </option>

                                {projects.map((project) => (
                                    <option
                                        key={project.id}
                                        value={project.id}
                                    >
                                        {project.name}
                                    </option>
                                ))}
                            </select>
                        </label>

                        <label>
                            <span className="studio-label">
                                Trace file
                            </span>

                            <input
                                key={fileKey}
                                type="file"
                                accept=".json,.csv"
                                className="studio-input"
                                disabled={busy}
                                onChange={(event) =>
                                    setFile(
                                        event.target.files?.[0] ??
                                        null
                                    )
                                }
                                required
                            />
                        </label>
                    </div>

                    {projects.length === 0 && (
                        <Link
                            href="/projects"
                            className="text-sm font-medium text-indigo-600"
                        >
                            Create a project before importing traces.
                        </Link>
                    )}

                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                        <div className="flex items-center gap-2">
                            <FileJson
                                size={18}
                                className="text-indigo-600"
                            />

                            <p className="text-sm font-medium">
                                Supported trace information
                            </p>
                        </div>

                        <p className="mt-2 text-xs leading-6 text-slate-500">
                            Questions, generated answers, reference
                            answers, retrieved contexts, citation IDs,
                            relevant context IDs, generation latency
                            and optional benchmark metadata.
                            Missing evidence may prevent certain
                            metrics from being evaluated.
                        </p>
                    </div>

                    <button
                        type="submit"
                        className="studio-button"
                        disabled={
                            busy || !projectId || !file
                        }
                    >
                        <Upload size={16} />

                        {busy
                            ? "Processing..."
                            : "Import trace collection"}
                    </button>
                </form>
            </Panel>

            <Panel
                title="Imported runs"
                description="Stored external RAG execution data"
            >
                {filteredRuns.length === 0 ? (
                    <EmptyState
                        title="No runs available"
                        description="Import a trace collection or select another project."
                    />
                ) : (
                    <div className="overflow-x-auto">
                        <table className="studio-table">
                            <thead>
                                <tr>
                                    <th>Run ID</th>
                                    <th>Source</th>
                                    <th>Format</th>
                                    <th>Traces</th>
                                    <th>Imported</th>
                                    <th>Actions</th>
                                </tr>
                            </thead>

                            <tbody>
                                {filteredRuns.map((run) => (
                                    <tr key={run.id}>
                                        <td>#{run.id}</td>

                                        <td>
                                            <p className="font-medium">
                                                {run.source_name}
                                            </p>

                                            <p className="mt-1 text-xs text-slate-500">
                                                Project #{run.project_id}
                                            </p>
                                        </td>

                                        <td className="uppercase">
                                            {run.source_type}
                                        </td>

                                        <td>{run.trace_count}</td>

                                        <td>
                                            {formatDate(run.created_at)}
                                        </td>

                                        <td>
                                            <div className="flex gap-2">
                                                <button
                                                    type="button"
                                                    disabled={busy}
                                                    onClick={() =>
                                                        inspectRun(run.id)
                                                    }
                                                    className="studio-button-secondary"
                                                >
                                                    <Eye size={15} />
                                                    Inspect
                                                </button>

                                                <Link
                                                    href={`/evaluation-studio?run=${run.id}`}
                                                    className="studio-button"
                                                >
                                                    <Play size={14} />
                                                    Evaluate
                                                </Link>
                                            </div>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </Panel>

            {selectedRun && (
                <Panel
                    title={`Run #${selectedRun.id}: ${selectedRun.source_name}`}
                    description={`${selectedRun.trace_count} stored traces`}
                >
                    <div className="space-y-3">
                        {selectedRun.traces.map((trace) => (
                            <details
                                key={trace.id}
                                className="rounded-lg border border-slate-200"
                            >
                                <summary className="cursor-pointer p-4 text-sm font-medium">
                                    #{trace.id} — {trace.question}
                                </summary>

                                <div className="space-y-4 border-t border-slate-100 p-4">
                                    <div className="grid gap-3 md:grid-cols-2">
                                        <div className="rounded-lg bg-slate-50 p-4">
                                            <p className="text-xs font-semibold text-slate-500">
                                                Generated answer
                                            </p>

                                            <p className="mt-2 whitespace-pre-wrap text-sm">
                                                {trace.generated_answer ||
                                                    "Empty answer"}
                                            </p>
                                        </div>

                                        <div className="rounded-lg bg-slate-50 p-4">
                                            <p className="text-xs font-semibold text-slate-500">
                                                Reference answer
                                            </p>

                                            <p className="mt-2 whitespace-pre-wrap text-sm">
                                                {trace.reference_answer ??
                                                    "Not provided"}
                                            </p>
                                        </div>
                                    </div>

                                    <div>
                                        <p className="text-xs font-semibold text-slate-500">
                                            Generation latency
                                        </p>

                                        <p className="mt-1 text-sm">
                                            {formatMetric(
                                                "generation_time_seconds",
                                                trace.generation_time_seconds
                                            )}
                                        </p>
                                    </div>

                                    <div>
                                        <p className="mb-2 text-xs font-semibold text-slate-500">
                                            Retrieved contexts
                                        </p>

                                        {trace.retrieved_contexts
                                            ?.length ? (
                                            trace.retrieved_contexts.map(
                                                (context) => (
                                                    <div
                                                        key={context.id}
                                                        className="mb-2 rounded-lg border border-slate-200 p-3"
                                                    >
                                                        <p className="text-xs font-medium text-indigo-600">
                                                            {context.id}
                                                        </p>

                                                        <p className="mt-2 whitespace-pre-wrap text-sm">
                                                            {context.text}
                                                        </p>
                                                    </div>
                                                )
                                            )
                                        ) : (
                                            <p className="text-sm text-slate-500">
                                                No retrieved contexts available.
                                            </p>
                                        )}
                                    </div>

                                    <p className="wrap-break-word text-sm">
                                        <strong>Citations: </strong>

                                        {trace.citation_ids?.join(", ") ||
                                            "None provided"}
                                    </p>

                                    <p className="wrap-break-word text-sm">
                                        <strong>Relevant contexts: </strong>

                                        {trace.relevant_context_ids?.join(
                                            ", "
                                        ) || "None provided"}
                                    </p>

                                    <details>
                                        <summary className="cursor-pointer text-xs font-medium text-slate-500">
                                            Trace metadata
                                        </summary>

                                        <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-950 p-3 text-xs text-slate-200">
                                            {JSON.stringify(
                                                trace.metadata,
                                                null,
                                                2
                                            )}
                                        </pre>
                                    </details>
                                </div>
                            </details>
                        ))}
                    </div>
                </Panel>
            )}
        </div>
    );
}