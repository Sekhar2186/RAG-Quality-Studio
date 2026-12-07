
"use client";

import { useEffect, useState } from "react";
import { api, Project } from "@/lib/api";
import { useToast } from "@/context/ToastContext";

export default function ProjectsPage() {
  const toast = useToast();
  const [projects, setProjects] = useState<Project[]>([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState("");

  async function loadProjects() {
    try {
      setProjects(await api.getProjects());
      setError("");
    } catch {
      setError("Failed to load projects.");
    }
  }

  useEffect(() => {
    api.getProjects()
      .then(setProjects)
      .catch(() => setError("Failed to load projects."));
  }, []);

  async function createProject(e: React.FormEvent) {
    e.preventDefault();

    try {
      await api.createProject({ name, description });

      setName("");
      setDescription("");
      toast.success("Project created.");

      await loadProjects();
    } catch {
      setError("Failed to create project.");
      toast.error("Failed to create project.");
    }
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-bold">
          Projects
        </h1>
        <p className="text-slate-500 mt-2">
          Manage your RAG evaluation workspaces.
        </p>
      </div>

      {error && (
        <p className="text-red-600">{error}</p>
      )}

      <form
        onSubmit={createProject}
        className="bg-white border border-slate-200 rounded-2xl p-6 space-y-4"
      >
        <h2 className="text-xl font-semibold">
          Create New Project
        </h2>

        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Project name"
          required
          className="w-full border rounded-lg p-3"
        />

        <textarea
          value={description}
          onChange={(e) =>
            setDescription(e.target.value)
          }
          placeholder="Project description"
          className="w-full border rounded-lg p-3"
        />

        <button
          type="submit"
          className="bg-slate-900 hover:bg-slate-800 text-white px-5 py-3 rounded-lg"
        >
          Create Project
        </button>
      </form>

      <div className="grid md:grid-cols-2 gap-5">
        {projects.map((project) => (
          <div
            key={project.id}
            className="bg-white border border-slate-200 rounded-2xl p-6"
          >
            <h3 className="font-semibold text-lg">
              {project.name}
            </h3>

            <p className="text-slate-500 mt-2">
              {project.description || "No description"}
            </p>

            <p className="text-xs text-slate-400 mt-5">
              Project ID: {project.id}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
