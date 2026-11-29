
const API_URL =
  process.env.NEXT_PUBLIC_API_URL ??
  "http://127.0.0.1:8000";

export interface Project {
  id: number;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export interface Dataset {
  id: number;
  project_id: number;
  name: string;
  description: string | null;
  created_at: string;
}

export interface MetricSummary {
  precision_at_k: number | null;
  recall_at_k: number | null;
  reciprocal_rank: number | null;
  exact_match: number | null;
  citation_validity: number | null;
}

export interface EvaluationRun {
  id: number;
  dataset_id: number;
  k: number;
  example_count: number;
  summary: MetricSummary;
  created_at: string;
}

async function request<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
  });

  if (!response.ok) {
    throw new Error(
      `API request failed: ${response.status}`
    );
  }

  return response.json();
}

export const api = {
  getProjects: () =>
    request<Project[]>("/api/projects/"),

  createProject: (data: {
    name: string;
    description?: string;
  }) =>
    request<Project>("/api/projects/", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  getDatasets: () =>
    request<Dataset[]>("/api/datasets/"),

  getEvaluations: () =>
    request<EvaluationRun[]>("/api/evaluations/"),

  runEvaluation: (datasetId: number, k = 3) =>
    request<EvaluationRun>("/api/evaluations/run", {
      method: "POST",
      body: JSON.stringify({
        dataset_id: datasetId,
        k,
      }),
    }),
};
