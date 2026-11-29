"use client";

import type {
  EvaluationConfiguration,
} from "@/types/external-rag";

interface EvaluationOptionsProps {
  config: EvaluationConfiguration;
  onChange: (
    config: EvaluationConfiguration
  ) => void;
  disabled?: boolean;
}

const options = [
  {
    key: "include_semantic",
    title: "Semantic similarity",
    description:
      "Compare generated and reference answers using local embeddings.",
  },
  {
    key: "include_faithfulness",
    title: "Faithfulness evaluation",
    description:
      "Extract claims and verify them against retrieved evidence using Ollama.",
  },
  {
    key: "include_diagnosis",
    title: "Failure intelligence",
    description:
      "Identify retrieval, generation and citation failures.",
  },
  {
    key: "include_advice",
    title: "Improvement advisor",
    description:
      "Generate prioritized recommendations and validation targets.",
  },
] as const;

export default function EvaluationOptions({
  config,
  onChange,
  disabled = false,
}: EvaluationOptionsProps) {
  return (
    <fieldset
      disabled={disabled}
      className="space-y-4"
    >
      <label className="block max-w-xs">
        <span className="studio-label">
          Retrieval Top-K
        </span>

        <input
          type="number"
          min={1}
          max={100}
          step={1}
          required
          value={config.k}
          className="studio-input"
          onChange={(event) =>
            onChange({
              ...config,
              k: Number(event.target.value),
            })
          }
        />

        <p className="mt-1 text-xs text-slate-500">
          Number of retrieval positions considered
          by ranking metrics.
        </p>
      </label>

      <div className="grid gap-3 md:grid-cols-2">
        {options.map((option) => (
          <label
            key={option.key}
            className="flex cursor-pointer items-start gap-3 rounded-lg border border-slate-200 p-4"
          >
            <input
              type="checkbox"
              checked={config[option.key]}
              className="mt-1 h-4 w-4 accent-indigo-600"
              onChange={(event) => {
                const next = {
                  ...config,
                  [option.key]:
                    event.target.checked,
                };

                if (
                  option.key === "include_advice" &&
                  event.target.checked
                ) {
                  next.include_diagnosis = true;
                }

                if (
                  option.key === "include_diagnosis" &&
                  !event.target.checked
                ) {
                  next.include_advice = false;
                }

                onChange(next);
              }}
            />

            <div>
              <p className="text-sm font-medium">
                {option.title}
              </p>

              <p className="mt-1 text-xs leading-5 text-slate-500">
                {option.description}
              </p>
            </div>
          </label>
        ))}
      </div>
    </fieldset>
  );
}