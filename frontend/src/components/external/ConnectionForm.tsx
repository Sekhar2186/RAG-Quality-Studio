
"use client";

import type { FormEvent } from "react";

import {
  Save,
  X,
  Network,
  ArrowRightLeft,
} from "lucide-react";

import type {
  ExternalConnectionCreate,
  ResponseMapping,
} from "@/types/external-connection";

interface ConnectionFormProps {
  value: ExternalConnectionCreate;
  onChange: (
    value: ExternalConnectionCreate
  ) => void;
  onSubmit: () => Promise<void>;
  onCancel: () => void;
  busy?: boolean;
  editing?: boolean;
}

const responseFields: {
  key: keyof ResponseMapping;
  label: string;
  description: string;
  required: boolean;
  placeholder: string;
}[] = [
  {
    key: "answer_path",
    label: "Answer path",
    description:
      "JSON path containing the generated answer.",
    required: true,
    placeholder: "answer",
  },
  {
    key: "contexts_path",
    label: "Retrieved contexts path",
    description:
      "JSON path containing retrieved evidence.",
    required: false,
    placeholder: "retrieved_contexts",
  },
  {
    key: "citations_path",
    label: "Citations path",
    description:
      "JSON path containing citation IDs.",
    required: false,
    placeholder: "citation_ids",
  },
  {
    key: "generation_time_path",
    label: "Generation time path",
    description:
      "Optional generation duration in seconds.",
    required: false,
    placeholder: "generation_time_seconds",
  },
  {
    key: "context_id_field",
    label: "Context ID field",
    description:
      "Identifier inside each retrieved context.",
    required: true,
    placeholder: "id",
  },
  {
    key: "context_text_field",
    label: "Context text field",
    description:
      "Evidence text inside each context.",
    required: true,
    placeholder: "text",
  },
  {
    key: "context_score_field",
    label: "Context score field",
    description:
      "Optional retrieval similarity score.",
    required: false,
    placeholder: "score",
  },
];

export default function ConnectionForm({
  value,
  onChange,
  onSubmit,
  onCancel,
  busy = false,
  editing = false,
}: ConnectionFormProps) {
  function updateField<
    K extends keyof ExternalConnectionCreate
  >(
    key: K,
    next: ExternalConnectionCreate[K]
  ) {
    onChange({
      ...value,
      [key]: next,
    });
  }

  function updateResponseField(
    key: keyof ResponseMapping,
    next: string,
    required: boolean
  ) {
    onChange({
      ...value,
      response_mapping: {
        ...value.response_mapping,
        [key]: required
          ? next
          : next || null,
      },
    });
  }

  async function handleSubmit(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    if (busy) return;

    await onSubmit();
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-6"
    >
      <fieldset
        disabled={busy}
        className="space-y-6"
      >
        <section className="space-y-4">
          <div className="flex items-center gap-2">
            <Network className="h-5 w-5 text-indigo-600" />

            <h3 className="font-semibold text-slate-900">
              Connection details
            </h3>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <label className="block">
              <span className="studio-label">
                Connection name
              </span>

              <input
                className="studio-input"
                value={value.name}
                maxLength={150}
                required
                placeholder="University RAG v1"
                onChange={(event) =>
                  updateField(
                    "name",
                    event.target.value
                  )
                }
              />
            </label>

            <label className="block">
              <span className="studio-label">
                HTTP method
              </span>

              <input
                className="studio-input"
                value="POST"
                readOnly
              />
            </label>
          </div>

          <label className="block">
            <span className="studio-label">
              Description
            </span>

            <textarea
              className="studio-input min-h-20"
              value={value.description ?? ""}
              maxLength={2000}
              placeholder="Describe the external RAG application."
              onChange={(event) =>
                updateField(
                  "description",
                  event.target.value || null
                )
              }
            />
          </label>

          <label className="block">
            <span className="studio-label">
              Endpoint URL
            </span>

            <input
              type="url"
              className="studio-input"
              value={value.endpoint_url}
              maxLength={2048}
              required
              placeholder="http://127.0.0.1:9000/ask"
              onChange={(event) =>
                updateField(
                  "endpoint_url",
                  event.target.value
                )
              }
            />

            <p className="mt-1 text-xs leading-5 text-slate-500">
              Only explicitly allowlisted local
              endpoints are supported. Endpoint
              security is enforced by the backend.
            </p>
          </label>

          <label className="block max-w-xs">
            <span className="studio-label">
              Request timeout (seconds)
            </span>

            <input
              type="number"
              min={1}
              max={120}
              step={1}
              required
              className="studio-input"
              value={value.timeout_seconds}
              onChange={(event) =>
                updateField(
                  "timeout_seconds",
                  Number(event.target.value)
                )
              }
            />
          </label>
        </section>

        <section className="space-y-4 border-t border-slate-200 pt-6">
          <div className="flex items-center gap-2">
            <ArrowRightLeft className="h-5 w-5 text-indigo-600" />

            <h3 className="font-semibold text-slate-900">
              Request mapping
            </h3>
          </div>

          <label className="block">
            <span className="studio-label">
              Question field
            </span>

            <input
              className="studio-input"
              required
              maxLength={100}
              value={
                value.request_mapping.question_field
              }
              onChange={(event) =>
                updateField(
                  "request_mapping",
                  {
                    question_field:
                      event.target.value,
                  }
                )
              }
            />

            <p className="mt-1 text-xs text-slate-500">
              Only the benchmark question is sent.
              Reference answers and relevance labels
              remain inside RAG Quality Studio.
            </p>
          </label>

          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
            <p className="mb-2 text-xs font-medium text-slate-500">
              Example outgoing request
            </p>

            <pre className="overflow-x-auto whitespace-pre-wrap break-all text-xs text-slate-700">
              {JSON.stringify(
                {
                  [value.request_mapping
                    .question_field]:
                    "What is the attendance requirement?",
                },
                null,
                2
              )}
            </pre>
          </div>
        </section>

        <section className="space-y-4 border-t border-slate-200 pt-6">
          <h3 className="font-semibold text-slate-900">
            Response mapping
          </h3>

          <p className="text-sm leading-6 text-slate-500">
            Use dot-separated paths for nested JSON
            objects, such as result.answer. Leave
            optional fields empty when the external
            application does not provide them.
          </p>

          <div className="grid gap-4 md:grid-cols-2">
            {responseFields.map((field) => (
              <label
                key={field.key}
                className="block"
              >
                <span className="studio-label">
                  {field.label}
                  {!field.required && (
                    <span className="ml-1 font-normal text-slate-400">
                      (optional)
                    </span>
                  )}
                </span>

                <input
                  className="studio-input"
                  required={field.required}
                  maxLength={
                    field.key.startsWith("context_")
                      ? 100
                      : 200
                  }
                  value={
                    value.response_mapping[
                      field.key
                    ] ?? ""
                  }
                  placeholder={field.placeholder}
                  onChange={(event) =>
                    updateResponseField(
                      field.key,
                      event.target.value,
                      field.required
                    )
                  }
                />

                <p className="mt-1 text-xs leading-5 text-slate-500">
                  {field.description}
                </p>
              </label>
            ))}
          </div>
        </section>
      </fieldset>

      <div className="flex flex-wrap justify-end gap-3 border-t border-slate-200 pt-4">
        <button
          type="button"
          className="studio-button-secondary"
          disabled={busy}
          onClick={onCancel}
        >
          <X className="h-4 w-4" />
          Cancel
        </button>

        <button
          type="submit"
          className="studio-button"
          disabled={busy}
        >
          <Save className="h-4 w-4" />

          {busy
            ? "Saving..."
            : editing
              ? "Save changes"
              : "Create connection"}
        </button>
      </div>
    </form>
  );
}
