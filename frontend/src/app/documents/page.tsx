"use client";

import {
  useEffect,
  useState,
  type FormEvent,
} from "react";

import {
  api,
  type Project,
} from "@/lib/api";

import {
  PageHeader,
  Panel,
  MetricCard,
  LoadingState,
  ErrorState,
  EmptyState,
} from "@/components/ui/StudioUI";

import {
  asRecord,
  asRecords,
  display,
  errorMessage,
  EvidenceDetails,
} from "@/components/ui/AssessmentUI";

export default function DocumentsPage() {
  const [projects, setProjects] =
    useState<Project[]>([]);

  const [documents, setDocuments] =
    useState<Record<string, unknown>[]>([]);

  const [projectId, setProjectId] = useState("");

  const [file, setFile] = useState<File | null>(null);

  const [selected, setSelected] =
    useState<Record<string, unknown> | null>(null);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;

    Promise.all([
      api.getProjects(),
      api.getDocuments(),
    ])
      .then(([projectData, documentData]) => {
        if (!active) return;

        setProjects(projectData);
        setDocuments(asRecords(documentData));
      })
      .catch((err: unknown) => {
        if (active) setError(errorMessage(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  async function refresh() {
    const data = await api.getDocuments();
    setDocuments(asRecords(data));
  }

  async function upload(event: FormEvent) {
    event.preventDefault();

    if (!projectId || !file) {
      setError("Select a project and document.");
      return;
    }

    setBusy(true);
    setError("");
    setMessage("");

    try {
      await api.uploadDocument(
        Number(projectId),
        file
      );

      await refresh();
      setFile(null);

      setMessage(
        "Document uploaded successfully."
      );
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function inspect(id: number) {
    setBusy(true);
    setError("");
    setSelected(null);

    try {
      const data = await api.getDocument(id);
      setSelected(asRecord(data));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: number) {
    if (
      !window.confirm(
        `Delete document #${id}?`
      )
    ) {
      return;
    }

    setBusy(true);
    setError("");
    setMessage("");

    try {
      await api.deleteDocument(id);

      if (selected?.id === id) {
        setSelected(null);
      }

      await refresh();

      setMessage("Document deleted.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function indexProject() {
    if (!projectId) {
      setError("Select a project before indexing.");
      return;
    }

    setBusy(true);
    setError("");
    setMessage("");

    try {
      await api.indexProject(Number(projectId));

      await refresh();

      setMessage(
        "Project indexing request completed successfully."
      );
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  const filtered = documents.filter(
    (document) =>
      !projectId ||
      document.project_id === Number(projectId)
  );

  const chunks = asRecords(selected?.chunks);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Documents"
        description="Manage source documents and searchable evidence for the built-in RAG application."
      />

      {error && <ErrorState message={error} />}

      {message && (
        <div
          role="status"
          className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800"
        >
          {message}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <MetricCard
          label="Available documents"
          value={loading ? "Loading..." : documents.length}
        />

        <MetricCard
          label="Documents in current selection"
          value={loading ? "Loading..." : filtered.length}
        />
      </div>

      <Panel title="Upload source document">
        <form
          onSubmit={upload}
          className="space-y-4"
        >
          <label className="block">
            <span className="studio-label">
              Project
            </span>

            <select
              className="studio-input"
              value={projectId}
              disabled={busy}
              onChange={(event) => {
                setProjectId(event.target.value);
                setSelected(null);
              }}
            >
              <option value="">All projects</option>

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

          <label className="block">
            <span className="studio-label">
              Document file
            </span>

            <input
              type="file"
              accept=".pdf,.txt"
              disabled={busy}
              className="studio-input"
              onChange={(event) =>
                setFile(
                  event.target.files?.[0] ?? null
                )
              }
            />
          </label>

          <div className="flex flex-wrap gap-3">
            <button
              type="submit"
              disabled={busy || !projectId || !file}
              className="studio-button-primary"
            >
              Upload document
            </button>

            <button
              type="button"
              disabled={busy || !projectId}
              className="studio-button-secondary"
              onClick={indexProject}
            >
              Index project documents
            </button>
          </div>
        </form>
      </Panel>

      {busy && (
        <LoadingState
          message="Processing document request..."
        />
      )}

      {loading ? (
        <LoadingState message="Loading documents..." />
      ) : (
        <Panel title="Document library">
          {filtered.length === 0 ? (
            <EmptyState
              title="No documents found"
              description="Select a project and upload a PDF or text document."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="p-3">Document</th>
                    <th className="p-3">Project</th>
                    <th className="p-3">Chunks</th>
                    <th className="p-3">Actions</th>
                  </tr>
                </thead>

                <tbody>
                  {filtered.map((document, index) => (
                    <tr
                      key={String(document.id ?? index)}
                      className="border-b border-slate-100"
                    >
                      <td className="p-3">
                        {display(
                          document.filename ??
                            document.name ??
                            document.title
                        )}
                      </td>

                      <td className="p-3">
                        {projects.find(
                          (project) =>
                            project.id === document.project_id
                        )?.name ??
                          display(document.project_id)}
                      </td>

                      <td className="p-3">
                        {display(document.chunk_count)}
                      </td>

                      <td className="p-3">
                        <div className="flex gap-4">
                          <button
                            disabled={busy}
                            className="text-indigo-600"
                            onClick={() =>
                              inspect(Number(document.id))
                            }
                          >
                            Inspect
                          </button>

                          <button
                            disabled={busy}
                            className="text-red-600"
                            onClick={() =>
                              remove(Number(document.id))
                            }
                          >
                            Delete
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>
      )}

      {selected && (
        <Panel title="Document inspection">
          <div className="space-y-4">
            <h3 className="font-semibold">
              {display(
                selected.filename ??
                  selected.name ??
                  selected.title
              )}
            </h3>

            {chunks.map((chunk, index) => (
              <article
                key={index}
                className="rounded-lg border border-slate-200 p-4"
              >
                <p className="mb-2 text-xs text-slate-400">
                  Chunk {index + 1}
                </p>

                <p className="whitespace-pre-wrap text-sm leading-6 text-slate-700">
                  {display(
                    chunk.text ?? chunk.content
                  )}
                </p>

                <div className="mt-3">
                  <EvidenceDetails
                    title="Chunk metadata"
                    data={chunk}
                  />
                </div>
              </article>
            ))}

            <EvidenceDetails
              title="Complete document record"
              data={selected}
            />

            <button
              className="studio-button-secondary"
              onClick={() => setSelected(null)}
            >
              Close inspection
            </button>
          </div>
        </Panel>
      )}
    </div>
  );
}