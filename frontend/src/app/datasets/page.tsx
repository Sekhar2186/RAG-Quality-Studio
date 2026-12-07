
"use client";

import { useEffect, useState } from "react";
import {
  api,
  Dataset,
  Project,
  DatasetDetail,
} from "@/lib/api";

import {
  Database,
  Upload,
  Plus,
  FileJson,
} from "lucide-react";

export default function DatasetsPage() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [selectedDataset, setSelectedDataset] =
    useState<DatasetDetail | null>(null);

  const [projectId, setProjectId] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");

  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function loadData() {
    const [d, p] = await Promise.all([
      api.getDatasets(),
      api.getProjects(),
    ]);

    setDatasets(d);
    setProjects(p);
  }

  useEffect(() => {
    Promise.all([
      api.getDatasets(),
      api.getProjects(),
    ])
      .then(([d, p]) => {
        setDatasets(d);
        setProjects(p);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  async function selectDataset(id: string) {
    setSelectedId(id);
    setSelectedDataset(null);

    if (!id) return;

    try {
      const detail = await api.getDataset(Number(id));
      setSelectedDataset(detail);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load dataset"
      );
    }
  }

  async function createDataset(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setSuccess("");

    try {
      const created = await api.createDataset({
        project_id: Number(projectId),
        name,
        description,
      });

      await loadData();
      await selectDataset(String(created.id));

      setName("");
      setDescription("");
      setSuccess("Dataset created successfully.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Creation failed"
      );
    } finally {
      setBusy(false);
    }
  }

  async function uploadFile(e: React.FormEvent) {
    e.preventDefault();

    if (!selectedId || !file) return;

    setBusy(true);
    setError("");
    setSuccess("");

    try {
      const result = await api.importDataset(
        Number(selectedId),
        file
      );

      const updated = await api.getDataset(
        Number(selectedId)
      );

      setSelectedDataset(updated);
      setFile(null);

      setSuccess(
        `Successfully imported ${result.imported_count} examples.`
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Upload failed"
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-bold">
          Dataset Management
        </h1>
        <p className="text-slate-500 mt-2">
          Create datasets and upload evaluation examples.
        </p>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 p-4 rounded-xl">
          {error}
        </div>
      )}

      {success && (
        <div className="bg-green-50 border border-green-200 text-green-700 p-4 rounded-xl">
          {success}
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <form
          onSubmit={createDataset}
          className="bg-white border rounded-2xl p-6 space-y-4"
        >
          <div className="flex items-center gap-2">
            <Plus className="text-slate-900" />
            <h2 className="text-xl font-semibold">
              Create Dataset
            </h2>
          </div>

          <select
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
            required
            className="w-full border rounded-lg p-3"
          >
            <option value="">Select project</option>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.name} (#{project.id})
              </option>
            ))}
          </select>

          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Dataset name"
            required
            className="w-full border rounded-lg p-3"
          />

          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Dataset description"
            className="w-full border rounded-lg p-3"
          />

          <button
            type="submit"
            disabled={busy}
            className="bg-slate-900 hover:bg-slate-800 text-white px-5 py-3 rounded-lg disabled:opacity-50"
          >
            Create Dataset
          </button>
        </form>

        <form
          onSubmit={uploadFile}
          className="bg-white border rounded-2xl p-6 space-y-4"
        >
          <div className="flex items-center gap-2">
            <Upload className="text-slate-900" />
            <h2 className="text-xl font-semibold">
              Upload Evaluation File
            </h2>
          </div>

          <select
            value={selectedId}
            onChange={(e) =>
              selectDataset(e.target.value)
            }
            className="w-full border rounded-lg p-3"
          >
            <option value="">Select dataset</option>
            {datasets.map((dataset) => (
              <option key={dataset.id} value={dataset.id}>
                {dataset.name} (#{dataset.id})
              </option>
            ))}
          </select>

          <label className="block border-2 border-dashed border-slate-300 rounded-xl p-8 text-center cursor-pointer hover:border-slate-900">
            <FileJson
              size={32}
              className="mx-auto text-slate-900 mb-3"
            />

            <p className="font-medium">
              {file ? file.name : "Choose JSON or CSV file"}
            </p>

            <p className="text-sm text-slate-500 mt-2">
              Maximum 5 MB · Up to 1,000 examples per import
            </p>

            <input
              type="file"
              accept=".json,.csv"
              className="mt-4 w-full text-sm"
              onChange={(e) =>
                setFile(e.target.files?.[0] ?? null)
              }
            />
          </label>

          <button
            type="submit"
            disabled={!selectedId || !file || busy}
            className="bg-slate-900 hover:bg-slate-800 text-white px-5 py-3 rounded-lg disabled:opacity-50"
          >
            {busy ? "Processing..." : "Import Examples"}
          </button>
        </form>
      </div>

      <div className="bg-white border rounded-2xl p-6">
        <div className="flex items-center gap-2 mb-5">
          <Database className="text-slate-900" />
          <h2 className="text-xl font-semibold">
            Dataset Overview
          </h2>
        </div>

        {selectedDataset ? (
          <div className="space-y-3">
            <p>
              <strong>Name:</strong>{" "}
              {selectedDataset.name}
            </p>
            <p>
              <strong>Dataset ID:</strong>{" "}
              {selectedDataset.id}
            </p>
            <p>
              <strong>Examples:</strong>{" "}
              {selectedDataset.examples.length}
            </p>

            <div className="border-t pt-4">
              <h3 className="font-semibold mb-3">
                Questions
              </h3>

              {selectedDataset.examples.map(
                (example, index) => (
                  <div
                    key={example.id}
                    className="border-b py-3 text-sm"
                  >
                    {index + 1}. {example.question}
                  </div>
                )
              )}
            </div>
          </div>
        ) : (
          <p className="text-slate-500">
            Select a dataset to view its details.
          </p>
        )}
      </div>
    </div>
  );
}
