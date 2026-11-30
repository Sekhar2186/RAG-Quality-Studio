
"use client";

import {
  useEffect,
  useState,
} from "react";

import type { FormEvent } from "react";

import Link from "next/link";

import {
  Plus,
  RefreshCw,
  Network,
  Pencil,
  Trash2,
  FlaskConical,
  ArrowRight,
  Loader2,
} from "lucide-react";

import {
  api,
  externalConnectionsApi,
} from "@/lib/api";

import type { Project } from "@/lib/api";

import {
  createDefaultConnection,
} from "@/types/external-connection";

import type {
  ExternalConnection,
  ExternalConnectionCreate,
  ConnectionTestResponse,
} from "@/types/external-connection";

import {
  PageHeader,
  Panel,
} from "@/components/ui/StudioUI";

import ConnectionForm from
  "@/components/external/ConnectionForm";

import ConnectionTestResult from
  "@/components/external/ConnectionTestResult";

interface WorkspaceData {
  projects: Project[];
  connections: ExternalConnection[];
}

function errorMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : "An unexpected error occurred.";
}

export default function ExternalConnectionsPage() {
  const [workspace, setWorkspace] =
    useState<WorkspaceData | null>(null);

  const [projectId, setProjectId] =
    useState("");

  const [refresh, setRefresh] =
    useState(0);

  const [loadingError, setLoadingError] =
    useState("");

  const [error, setError] =
    useState("");

  const [message, setMessage] =
    useState("");

  const [busy, setBusy] =
    useState(false);

  const [form, setForm] =
    useState<ExternalConnectionCreate | null>(
      null
    );

  const [editingId, setEditingId] =
    useState<number | null>(null);

  const [testConnection, setTestConnection] =
    useState<ExternalConnection | null>(null);

  const [testQuestion, setTestQuestion] =
    useState("");

  const [testResult, setTestResult] =
    useState<ConnectionTestResponse | null>(
      null
    );

  useEffect(() => {
    let active = true;

    async function loadWorkspace() {
      try {
        const [projects, connections] =
          await Promise.all([
            api.getProjects(),
            externalConnectionsApi.list(),
          ]);

        if (!active) return;

        setWorkspace({
          projects,
          connections,
        });

        setProjectId((current) =>
          projects.some(
            (project) =>
              String(project.id) === current
          )
            ? current
            : String(projects[0]?.id ?? "")
        );

        setLoadingError("");
      } catch (err) {
        if (active) {
          setLoadingError(errorMessage(err));
        }
      }
    }

    loadWorkspace();

    return () => {
      active = false;
    };
  }, [refresh]);

  const connections =
    workspace?.connections.filter(
      (connection) =>
        String(connection.project_id) ===
        projectId
    ) ?? [];

  function clearFeedback() {
    setError("");
    setMessage("");
  }

  function closeForm() {
    setForm(null);
    setEditingId(null);
  }

  function closeTest() {
    setTestConnection(null);
    setTestQuestion("");
    setTestResult(null);
  }

  function changeProject(next: string) {
    setProjectId(next);
    closeForm();
    closeTest();
    clearFeedback();
  }

  function openCreateForm() {
    if (!projectId || busy) return;

    clearFeedback();
    closeTest();
    setEditingId(null);

    setForm(
      createDefaultConnection(
        Number(projectId)
      )
    );
  }

  function openEditForm(
    connection: ExternalConnection
  ) {
    if (busy) return;

    clearFeedback();
    closeTest();

    setEditingId(connection.id);

    setForm({
      project_id: connection.project_id,
      name: connection.name,
      description: connection.description,
      endpoint_url: connection.endpoint_url,
      http_method: connection.http_method,
      timeout_seconds:
        connection.timeout_seconds,
      request_mapping: {
        ...connection.request_mapping,
      },
      response_mapping: {
        ...connection.response_mapping,
      },
    });
  }

  async function saveConnection() {
    if (!form || busy) return;

    clearFeedback();

    if (!form.name.trim()) {
      setError("Connection name is required.");
      return;
    }

    if (!form.endpoint_url.trim()) {
      setError("Endpoint URL is required.");
      return;
    }

    if (
      !Number.isInteger(
        form.timeout_seconds
      ) ||
      form.timeout_seconds < 1 ||
      form.timeout_seconds > 120
    ) {
      setError(
        "Timeout must be an integer between 1 and 120."
      );
      return;
    }

    setBusy(true);

    try {
      const payload = {
        ...form,
        name: form.name.trim(),
        endpoint_url:
          form.endpoint_url.trim(),
        description:
          form.description?.trim() || null,
      };

      let saved: ExternalConnection;

      if (editingId !== null) {
        saved =
          await externalConnectionsApi.update(
            editingId,
            {
              name: payload.name,
              description:
                payload.description,
              endpoint_url:
                payload.endpoint_url,
              timeout_seconds:
                payload.timeout_seconds,
              request_mapping:
                payload.request_mapping,
              response_mapping:
                payload.response_mapping,
            }
          );
      } else {
        saved =
          await externalConnectionsApi.create(
            payload
          );
      }

      setWorkspace((current) => {
        if (!current) return current;

        return {
          ...current,
          connections: [
            saved,
            ...current.connections.filter(
              (connection) =>
                connection.id !== saved.id
            ),
          ],
        };
      });

      setMessage(
        editingId !== null
          ? "Connection updated successfully."
          : "Connection created successfully."
      );

      closeForm();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function removeConnection(
    connection: ExternalConnection
  ) {
    if (busy) return;

    if (
      !window.confirm(
        `Delete connection "${connection.name}"? Connections with execution history cannot be deleted.`
      )
    ) {
      return;
    }

    clearFeedback();
    setBusy(true);

    try {
      await externalConnectionsApi.remove(
        connection.id
      );

      setWorkspace((current) => {
        if (!current) return current;

        return {
          ...current,
          connections:
            current.connections.filter(
              (item) =>
                item.id !== connection.id
            ),
        };
      });

      if (editingId === connection.id) {
        closeForm();
      }

      if (
        testConnection?.id === connection.id
      ) {
        closeTest();
      }

      setMessage(
        "Connection deleted successfully."
      );
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  function openConnectionTest(
    connection: ExternalConnection
  ) {
    if (busy) return;

    clearFeedback();
    closeForm();

    setTestConnection(connection);
    setTestResult(null);
    setTestQuestion("");
  }

  async function runConnectionTest(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    if (!testConnection || busy) return;

    if (!testQuestion.trim()) {
      setError(
        "Enter a question to test the connection."
      );
      return;
    }

    clearFeedback();
    setTestResult(null);
    setBusy(true);

    try {
      const result =
        await externalConnectionsApi.test(
          testConnection.id,
          {
            question: testQuestion.trim(),
          }
        );

      setTestResult(result);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  function refreshWorkspace() {
    clearFeedback();
    closeForm();
    closeTest();
    setWorkspace(null);
    setLoadingError("");
    setRefresh((current) => current + 1);
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="External Connections"
        description="Register external RAG applications, configure response adapters and validate endpoint connectivity."
      />

      {loadingError && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800"
        >
          <p>{loadingError}</p>

          <button
            className="studio-button-secondary mt-3"
            onClick={refreshWorkspace}
          >
            Retry
          </button>
        </div>
      )}

      {!workspace && !loadingError && (
        <div className="flex items-center gap-3 rounded-lg border border-slate-200 bg-white p-6 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
          Loading external connections...
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800"
        >
          {error}
        </div>
      )}

      {message && (
        <div
          role="status"
          className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800"
        >
          {message}
        </div>
      )}

      {workspace && (
        <>
          <Panel title="Connection workspace">
            <div className="flex flex-wrap items-end gap-4">
              <label className="block min-w-48 flex-1">
                <span className="studio-label">
                  Project
                </span>

                <select
                  className="studio-input"
                  value={projectId}
                  disabled={busy}
                  onChange={(event) =>
                    changeProject(
                      event.target.value
                    )
                  }
                >
                  <option value="">
                    Select a project
                  </option>

                  {workspace.projects.map(
                    (project) => (
                      <option
                        key={project.id}
                        value={project.id}
                      >
                        {project.name}
                      </option>
                    )
                  )}
                </select>
              </label>

              <button
                className="studio-button-secondary"
                disabled={busy}
                onClick={refreshWorkspace}
              >
                <RefreshCw className="h-4 w-4" />
                Refresh
              </button>

              <button
                className="studio-button"
                disabled={
                  busy || !projectId
                }
                onClick={openCreateForm}
              >
                <Plus className="h-4 w-4" />
                New connection
              </button>
            </div>
          </Panel>

          {workspace.projects.length === 0 && (
            <Panel title="No projects available">
              <p className="text-sm text-slate-500">
                Create a project before registering
                an external RAG application.
              </p>

              <Link
                href="/projects"
                className="mt-4 inline-flex items-center gap-2 text-sm font-medium text-indigo-600"
              >
                Open projects
                <ArrowRight className="h-4 w-4" />
              </Link>
            </Panel>
          )}

          {projectId && (
            <div className="grid gap-4 sm:grid-cols-3">
              {[
                {
                  label: "Registered connections",
                  value: connections.length,
                },
                {
                  label: "Supported method",
                  value: "POST",
                },
                {
                  label: "Endpoint policy",
                  value: "Local only",
                },
              ].map((item) => (
                <div
                  key={item.label}
                  className="rounded-xl border border-slate-200 bg-white p-5"
                >
                  <p className="text-sm text-slate-500">
                    {item.label}
                  </p>

                  <p className="mt-2 text-2xl font-semibold text-slate-900">
                    {item.value}
                  </p>
                </div>
              ))}
            </div>
          )}

          {form && (
            <Panel
              title={
                editingId !== null
                  ? "Edit connection"
                  : "Create external connection"
              }
            >
              <ConnectionForm
                value={form}
                onChange={setForm}
                onSubmit={saveConnection}
                onCancel={closeForm}
                busy={busy}
                editing={editingId !== null}
              />
            </Panel>
          )}

          {projectId && (
            <Panel title="Registered connections">
              {connections.length === 0 ? (
                <div className="py-10 text-center">
                  <Network className="mx-auto h-10 w-10 text-slate-300" />

                  <h3 className="mt-4 font-semibold">
                    No external connections
                  </h3>

                  <p className="mt-2 text-sm text-slate-500">
                    Register your first external RAG
                    endpoint to get started.
                  </p>
                </div>
              ) : (
                <div className="grid gap-4 xl:grid-cols-2">
                  {connections.map(
                    (connection) => (
                      <article
                        key={connection.id}
                        className="min-w-0 space-y-4 rounded-xl border border-slate-200 p-5"
                      >
                        <div className="flex items-start gap-3">
                          <div className="rounded-lg bg-indigo-50 p-3">
                            <Network className="h-5 w-5 text-indigo-600" />
                          </div>

                          <div className="min-w-0 flex-1">
                            <h3 className="break-words font-semibold text-slate-900">
                              {connection.name}
                            </h3>

                            <p className="mt-1 text-xs text-slate-500">
                              Connection #{connection.id}
                            </p>
                          </div>

                          <span className="rounded-md bg-slate-100 px-2 py-1 text-xs font-medium text-slate-600">
                            {connection.http_method}
                          </span>
                        </div>

                        {connection.description && (
                          <p className="break-words text-sm leading-6 text-slate-500">
                            {connection.description}
                          </p>
                        )}

                        <div className="rounded-lg bg-slate-50 p-3">
                          <p className="text-xs font-medium text-slate-500">
                            Endpoint
                          </p>

                          <p className="mt-1 break-all font-mono text-xs text-slate-700">
                            {connection.endpoint_url}
                          </p>
                        </div>

                        <div className="grid grid-cols-2 gap-3 text-sm">
                          <div>
                            <p className="text-xs text-slate-500">
                              Timeout
                            </p>

                            <p className="mt-1 font-medium">
                              {connection.timeout_seconds} s
                            </p>
                          </div>

                          <div>
                            <p className="text-xs text-slate-500">
                              Answer path
                            </p>

                            <p className="mt-1 break-all font-medium">
                              {connection.response_mapping.answer_path}
                            </p>
                          </div>
                        </div>

                        <details className="rounded-lg border border-slate-200">
                          <summary className="cursor-pointer p-3 text-xs font-medium">
                            View adapter configuration
                          </summary>

                          <pre className="max-h-64 overflow-auto border-t border-slate-200 bg-slate-50 p-3 text-xs">
                            {JSON.stringify(
                              {
                                request:
                                  connection.request_mapping,
                                response:
                                  connection.response_mapping,
                              },
                              null,
                              2
                            )}
                          </pre>
                        </details>

                        <div className="flex flex-wrap gap-2 border-t border-slate-200 pt-4">
                          <button
                            className="studio-button-secondary"
                            disabled={busy}
                            onClick={() =>
                              openEditForm(
                                connection
                              )
                            }
                          >
                            <Pencil className="h-4 w-4" />
                            Edit
                          </button>

                          <button
                            className="studio-button"
                            disabled={busy}
                            onClick={() =>
                              openConnectionTest(
                                connection
                              )
                            }
                          >
                            <FlaskConical className="h-4 w-4" />
                            Test connection
                          </button>

                          <button
                            className="inline-flex items-center gap-2 rounded-lg border border-red-200 px-3 py-2 text-sm font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
                            disabled={busy}
                            onClick={() =>
                              removeConnection(
                                connection
                              )
                            }
                          >
                            <Trash2 className="h-4 w-4" />
                            Delete
                          </button>
                        </div>
                      </article>
                    )
                  )}
                </div>
              )}
            </Panel>
          )}

          {testConnection && (
            <Panel
              title={`Test connection — ${testConnection.name}`}
            >
              <form
                className="space-y-4"
                onSubmit={runConnectionTest}
              >
                <label className="block">
                  <span className="studio-label">
                    Sample question
                  </span>

                  <textarea
                    className="studio-input min-h-24"
                    required
                    maxLength={10000}
                    disabled={busy}
                    value={testQuestion}
                    placeholder="What is the minimum attendance requirement?"
                    onChange={(event) =>
                      setTestQuestion(
                        event.target.value
                      )
                    }
                  />
                </label>

                <div className="flex flex-wrap gap-3">
                  <button
                    type="submit"
                    className="studio-button"
                    disabled={
                      busy ||
                      !testQuestion.trim()
                    }
                  >
                    {busy ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <FlaskConical className="h-4 w-4" />
                    )}

                    {busy
                      ? "Testing endpoint..."
                      : "Send test request"}
                  </button>

                  <button
                    type="button"
                    className="studio-button-secondary"
                    disabled={busy}
                    onClick={closeTest}
                  >
                    Close
                  </button>
                </div>
              </form>

              {busy && (
                <p
                  role="status"
                  className="mt-4 text-sm text-slate-500"
                >
                  Waiting for the external endpoint.
                  The request may take some time.
                </p>
              )}

              {testResult && (
                <div className="mt-6 border-t border-slate-200 pt-6">
                  <ConnectionTestResult
                    result={testResult}
                  />
                </div>
              )}
            </Panel>
          )}

          <Panel title="Connection security">
            <div className="space-y-2 text-sm leading-6 text-slate-500">
              <p>
                Connections are restricted to
                explicitly allowlisted local HTTP
                endpoints.
              </p>

              <p>
                External redirects and automatic
                request retries are disabled.
              </p>

              <p>
                Connection tests do not create
                benchmark executions or assessment
                reports.
              </p>

              <p>
                Authentication and remote endpoint
                support are not available in this
                version.
              </p>
            </div>
          </Panel>
        </>
      )}
    </div>
  );
}
