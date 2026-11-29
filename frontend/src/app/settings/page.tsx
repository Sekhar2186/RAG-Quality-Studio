"use client";

import { useState } from "react";

import {
  externalApi,
} from "@/lib/api";

import {
  useAssessments,
} from "@/context/AssessmentContext";

import {
  PageHeader,
  Panel,
  MetricCard,
  StatusBadge,
  ErrorState,
} from "@/components/ui/StudioUI";

import {
  EvidenceDetails,
  errorMessage,
} from "@/components/ui/AssessmentUI";

export default function SettingsPage() {
  const {
    evaluation,
    comparison,
    readiness,
    clearAssessments,
  } = useAssessments();

  const [health, setHealth] =
    useState<unknown>(null);

  const [status, setStatus] =
    useState("not_checked");

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const backendUrl =
    process.env.NEXT_PUBLIC_API_URL ??
    "http://127.0.0.1:8000";

  async function checkConnection() {
    setBusy(true);
    setError("");
    setStatus("checking");
    setHealth(null);

    try {
      const response =
        await externalApi.checkHealth();

      setHealth(response);
      setStatus("reachable");
    } catch (err) {
      setStatus("unreachable");
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  function clearWorkspace() {
    if (
      !window.confirm(
        "Clear current evaluation, comparison and readiness results? Imported traces will not be deleted."
      )
    ) {
      return;
    }

    clearAssessments();

    setMessage(
      "Current assessment workspace cleared."
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Inspect backend connectivity, local evaluator architecture and workspace configuration."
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

      <Panel title="Backend connectivity">
        <div className="space-y-4">
          <div>
            <p className="studio-label">
              Backend API URL
            </p>

            <code className="block rounded-lg bg-slate-100 p-3 text-sm">
              {backendUrl}
            </code>
          </div>

          <div className="flex items-center gap-3">
            <StatusBadge status={status} />

            <button
              disabled={busy}
              className="studio-button-primary"
              onClick={checkConnection}
            >
              {busy
                ? "Checking..."
                : "Check backend connection"}
            </button>
          </div>

          {health !== null && (
            <EvidenceDetails
              title="Backend health response"
              data={health}
            />
          )}

          <p className="text-xs leading-5 text-slate-500">
            Backend connectivity does not independently
            verify database integrity, embedding model
            availability or Ollama execution.
          </p>

          <a
            href={`${backendUrl}/docs`}
            target="_blank"
            rel="noreferrer"
            className="text-sm font-medium text-indigo-600"
          >
            Open backend API documentation →
          </a>
        </div>
      </Panel>

      <Panel
        title="Evaluator architecture"
        description="Designed local evaluation stack. Runtime model settings are controlled by the backend."
      >
        <div className="grid gap-4 md:grid-cols-2">
          <MetricCard
            label="Deterministic evaluation"
            value="Python"
            description="Retrieval, ranking, exact match and citation metrics."
          />

          <MetricCard
            label="Embedding architecture"
            value="MiniLM"
            description="Local semantic similarity evaluation."
          />

          <MetricCard
            label="Claim verification"
            value="Ollama"
            description="Question-aware extraction and evidence-based verification."
          />

          <MetricCard
            label="Backend storage"
            value="SQLite"
            description="Project, dataset, document and imported trace records."
          />
        </div>

        <p className="mt-4 text-sm text-slate-500">
          The configured evaluator model and its runtime
          availability are not independently verified
          by this settings page.
        </p>
      </Panel>

      <Panel title="Assessment workspace">
        <div className="grid gap-4 sm:grid-cols-3">
          <MetricCard
            label="Evaluation"
            value={evaluation ? "Available" : "Empty"}
          />

          <MetricCard
            label="Comparison"
            value={comparison ? "Available" : "Empty"}
          />

          <MetricCard
            label="Readiness"
            value={readiness ? "Available" : "Empty"}
          />
        </div>

        <div className="mt-5">
          <button
            disabled={
              !evaluation &&
              !comparison &&
              !readiness
            }
            className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm font-medium text-red-700"
            onClick={clearWorkspace}
          >
            Clear assessment workspace
          </button>

          <p className="mt-3 text-xs text-slate-500">
            This clears temporary frontend assessment
            results only. It does not delete projects,
            documents, datasets or imported traces.
          </p>
        </div>
      </Panel>

      <Panel title="About RAG Quality Studio">
        <div className="space-y-3 text-sm leading-6 text-slate-600">
          <p>
            An independent evaluation and failure
            intelligence platform for Retrieval-Augmented
            Generation systems.
          </p>

          <p>
            The platform measures quality, investigates
            failures, recommends improvements, compares
            versions and assesses readiness under
            explicit policies.
          </p>

          <p>
            Missing evidence is not interpreted as zero.
            AI-assisted judgments remain provisional,
            and readiness verdicts do not constitute
            production safety certification.
          </p>
        </div>
      </Panel>
    </div>
  );
}