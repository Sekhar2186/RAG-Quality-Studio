
"use client";

import { useEffect, useState } from "react";
import {
  api,
  Dataset,
  Project,
  DatasetDetail,
  DocumentRecord,
} from "@/lib/api";
import { useToast } from "@/context/ToastContext";

import {
  Database,
  Upload,
  Plus,
  FileJson,
  Sparkles,
} from "lucide-react";

export default function DatasetsPage() {
  const toast = useToast();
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

  const [genProjectId, setGenProjectId] = useState("");
  const [genDocs, setGenDocs] = useState<DocumentRecord[]>([]);
  const [genDocId, setGenDocId] = useState("");
  const [genCount, setGenCount] = useState(5);
  const [genLoading, setGenLoading] = useState(false);
  const [generatedPairs, setGeneratedPairs] = useState<
    { question: string; reference_answer: string }[]
  >([]);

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
      toast.success("Dataset created.");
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
      toast.success(
        `Imported ${result.imported_count} examples.`
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Upload failed"
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleGenProjectChange(nextProjectId: string) {
    setGenProjectId(nextProjectId);
    setGenDocId("");
    setGeneratedPairs([]);
    if (!nextProjectId) {
      setGenDocs([]);
      return;
    }
    try {
      const docs = await api.getDocuments(Number(nextProjectId));
      setGenDocs(docs);
      if (docs.length > 0) {
        setGenDocId(String(docs[0].id));
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load documents"
      );
    }
  }

  async function generateSyntheticPairs() {
    if (!genDocId) return;
    setGenLoading(true);
    setError("");
    try {
      const doc = await api.getDocument(Number(genDocId));
      const chunks = (doc.chunks ?? []).filter(
        (chunk) => chunk.text.trim().length > 40
      );
      if (chunks.length === 0) {
        toast.error("Selected document has no text chunks.");
        setGenLoading(false);
        return;
      }

      const selectedChunks = chunks.slice(0, genCount);
      const pairs = selectedChunks.map((chunk, idx) => {
        const clean = chunk.text.replace(/\s+/g, " ").trim();
        const sentences = clean
          .split(/(?<=[.!?])\s+/)
          .filter((s) => s.length > 15);
        const answer =
          sentences.slice(0, 2).join(" ") || clean.slice(0, 220);
        const topic =
          clean
            .replace(/[^a-zA-Z0-9\s]/g, "")
            .split(/\s+/)
            .filter((w) => w.length > 3)
            .slice(0, 5)
            .join(" ") || `section ${idx + 1}`;

        return {
          question: `What does ${doc.filename} state about ${topic.toLowerCase()}?`,
          reference_answer: answer,
        };
      });

      setGeneratedPairs(pairs);
      toast.success(`Generated ${pairs.length} draft Q&A pairs.`);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to generate test cases"
      );
    } finally {
      setGenLoading(false);
    }
  }

  async function importGeneratedPairs() {
    if (!selectedId || generatedPairs.length === 0) return;
    setBusy(true);
    setError("");
    try {
      const jsonFile = new File(
        [JSON.stringify(generatedPairs, null, 2)],
        "synthetic-dataset.json",
        { type: "application/json" }
      );
      const result = await api.importDataset(Number(selectedId), jsonFile);
      const updated = await api.getDataset(Number(selectedId));
      setSelectedDataset(updated);
      setGeneratedPairs([]);
      setSuccess(`Imported ${result.imported_count} synthetic examples.`);
      toast.success(`Imported ${result.imported_count} synthetic examples.`);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to import synthetic examples"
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

      <div className="bg-white border border-slate-200 rounded-2xl p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Sparkles className="text-slate-900" size={20} />
          <h2 className="text-xl font-semibold">
            Synthetic Test Case Generator
          </h2>
        </div>

        <p className="text-sm text-slate-500">
          Generate draft Q&amp;A benchmark pairs directly from uploaded project
          documents, review or edit them, and import into the selected dataset.
        </p>

        <div className="grid gap-4 md:grid-cols-3">
          <select
            value={genProjectId}
            onChange={(e) => void handleGenProjectChange(e.target.value)}
            className="w-full border border-slate-200 rounded-lg p-3 text-sm"
          >
            <option value="">Select project</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>

          <select
            value={genDocId}
            onChange={(e) => setGenDocId(e.target.value)}
            disabled={genDocs.length === 0}
            className="w-full border border-slate-200 rounded-lg p-3 text-sm disabled:opacity-50"
          >
            <option value="">Select document</option>
            {genDocs.map((d) => (
              <option key={d.id} value={d.id}>
                {d.filename} ({d.chunk_count} chunks)
              </option>
            ))}
          </select>

          <div className="flex items-center gap-2">
            <select
              value={genCount}
              onChange={(e) => setGenCount(Number(e.target.value))}
              className="border border-slate-200 rounded-lg p-3 text-sm"
            >
              <option value={3}>3 pairs</option>
              <option value={5}>5 pairs</option>
              <option value={10}>10 pairs</option>
            </select>

            <button
              type="button"
              disabled={!genDocId || genLoading}
              onClick={() => void generateSyntheticPairs()}
              className="flex-1 bg-slate-900 hover:bg-slate-800 text-white px-4 py-3 rounded-lg text-sm font-medium disabled:opacity-50"
            >
              {genLoading ? "Generating..." : "Generate Drafts"}
            </button>
          </div>
        </div>

        {generatedPairs.length > 0 && (
          <div className="space-y-3 border-t border-slate-200 pt-4">
            {generatedPairs.map((pair, idx) => (
              <div
                key={idx}
                className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2"
              >
                <input
                  value={pair.question}
                  onChange={(e) =>
                    setGeneratedPairs((prev) =>
                      prev.map((item, i) =>
                        i === idx
                          ? { ...item, question: e.target.value }
                          : item
                      )
                    )
                  }
                  className="w-full border border-slate-200 bg-white rounded-lg p-2 text-sm font-medium"
                />
                <textarea
                  rows={2}
                  value={pair.reference_answer}
                  onChange={(e) =>
                    setGeneratedPairs((prev) =>
                      prev.map((item, i) =>
                        i === idx
                          ? { ...item, reference_answer: e.target.value }
                          : item
                      )
                    )
                  }
                  className="w-full border border-slate-200 bg-white rounded-lg p-2 text-xs text-slate-700"
                />
              </div>
            ))}

            <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
              <p className="text-xs text-slate-500">
                {selectedId
                  ? `Ready to import into dataset #${selectedId}`
                  : "Select a target dataset above to import these examples."}
              </p>

              <button
                type="button"
                disabled={!selectedId || busy}
                onClick={() => void importGeneratedPairs()}
                className="bg-slate-900 hover:bg-slate-800 text-white px-4 py-2.5 rounded-lg text-sm font-medium disabled:opacity-50"
              >
                {busy ? "Importing..." : `Import ${generatedPairs.length} Examples`}
              </button>
            </div>
          </div>
        )}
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
