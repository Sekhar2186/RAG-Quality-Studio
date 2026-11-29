"use client";

import type {
  ExternalRun,
} from "@/types/external-rag";

import type {
  Project,
} from "@/lib/api";

interface RunSelectorProps {
  projects: Project[];
  runs: ExternalRun[];
  projectId: string;
  runId: string;
  onProjectChange: (value: string) => void;
  onRunChange: (value: string) => void;
  disabled?: boolean;
  label?: string;
}

export default function RunSelector({
  projects,
  runs,
  projectId,
  runId,
  onProjectChange,
  onRunChange,
  disabled = false,
  label = "External RAG run",
}: RunSelectorProps) {
  const filteredRuns = projectId
    ? runs.filter(
        (run) =>
          run.project_id === Number(projectId)
      )
    : runs;

  return (
    <div className="grid gap-4 md:grid-cols-2">
      <label>
        <span className="studio-label">
          Project
        </span>

        <select
          value={projectId}
          disabled={disabled}
          className="studio-input"
          onChange={(event) => {
            onProjectChange(event.target.value);
            onRunChange("");
          }}
        >
          <option value="">
            All projects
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
          {label}
        </span>

        <select
          value={runId}
          disabled={disabled}
          className="studio-input"
          onChange={(event) =>
            onRunChange(event.target.value)
          }
        >
          <option value="">
            Select external run
          </option>

          {filteredRuns.map((run) => (
            <option
              key={run.id}
              value={run.id}
            >
              #{run.id} — {run.source_name}
              {" ("}
              {run.trace_count}
              {" traces)"}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}