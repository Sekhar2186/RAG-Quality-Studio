"use client";

import Link from "next/link";

import {
  Database,
  FileText,
  ShieldCheck,
  Download,
  ArrowRight,
  BarChart3,
  GitCompare,
  ClipboardCheck,
} from "lucide-react";

import { useAssessments } from "@/context/AssessmentContext";

import {
  PageHeader,
  Panel,
  MetricCard,
} from "@/components/ui/StudioUI";

import {
  downloadJSON,
} from "@/components/ui/AssessmentUI";

import ReportHistory from "@/components/ReportHistory";

const workflows = [
  {
    title: "External evaluation",
    description:
      "Measure retrieval, answer quality, citations and grounding.",
    href: "/evaluation-studio",
    icon: BarChart3,
  },
  {
    title: "Optimization comparison",
    description:
      "Compare baseline and optimized RAG versions.",
    href: "/comparison",
    icon: GitCompare,
  },
  {
    title: "Deployment readiness",
    description:
      "Assess quality gates, evidence and deployment risks.",
    href: "/readiness",
    icon: ClipboardCheck,
  },
];

export default function ReportsPage() {
  const {
    evaluation,
    comparison,
    readiness,
  } = useAssessments();

  const availableCount = [
    evaluation,
    comparison,
    readiness,
  ].filter(Boolean).length;

  function exportWorkspace() {
    downloadJSON(
      `rag-quality-workspace-${Date.now()}.json`,
      {
        product: "RAG Quality Studio",
        exported_at: new Date().toISOString(),
        evaluation,
        comparison,
        readiness,
        limitations: [
          "Contains current session assessments only.",
          "Assessments may originate from different runs.",
          "AI-assisted evaluation scores are provisional.",
          "This export does not authorize deployment.",
        ],
      },
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reports & Evidence"
        description="Manage persistent assessment snapshots, export professional reports and verify saved evaluation evidence."
        actions={
          <button
            disabled={availableCount === 0}
            className="studio-button-secondary"
            onClick={exportWorkspace}
          >
            <Download className="h-4 w-4" />
            Export current session
          </button>
        }
      />

      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex flex-wrap items-center gap-2 text-xs font-medium uppercase tracking-widest text-blue-600">
          <Database className="h-4 w-4" />
          Assessment evidence repository
        </div>

        <h2 className="mt-4 text-2xl font-semibold sm:text-3xl">
          Quality evidence, preserved.
        </h2>

        <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-600">
          Every successful external assessment is saved
          as a persistent snapshot. Review historical
          results and export reports without rerunning
          evaluation models.
        </p>

        <div className="mt-6 flex flex-wrap gap-3">
          {[
            "SQLite persistence",
            "SHA-256 verification",
            "PDF / CSV / JSON",
          ].map((item) => (
            <span
              key={item}
              className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700"
            >
              {item}
            </span>
          ))}
        </div>
      </section>

      <div className="grid gap-4 sm:grid-cols-3">
        <MetricCard
          label="Report storage"
          value="Persistent"
          description="SQLite assessment snapshots"
          icon={<Database className="h-5 w-5" />}
        />

        <MetricCard
          label="Export formats"
          value="3"
          description="PDF, CSV and JSON"
          icon={<FileText className="h-5 w-5" />}
        />

        <MetricCard
          label="Integrity verification"
          value="SHA-256"
          description="Saved payload consistency"
          icon={<ShieldCheck className="h-5 w-5" />}
        />
      </div>

      <ReportHistory />

      <Panel
        title="Create a new assessment"
        description="Successful assessments automatically create saved reports."
      >
        <div className="grid gap-4 lg:grid-cols-3">
          {workflows.map((workflow) => {
            const Icon = workflow.icon;

            return (
              <Link
                key={workflow.href}
                href={workflow.href}
                className="group rounded-xl border border-slate-200 bg-white p-5 transition-colors hover:border-blue-500 hover:bg-slate-50"
              >
                <div className="flex items-center justify-between">
                  <Icon className="h-6 w-6 text-blue-500" />

                  <ArrowRight className="h-4 w-4 text-slate-400 group-hover:text-blue-500" />
                </div>

                <h3 className="mt-4 font-semibold">
                  {workflow.title}
                </h3>

                <p className="mt-2 text-sm leading-6 text-slate-500">
                  {workflow.description}
                </p>
              </Link>
            );
          })}
        </div>
      </Panel>

      <Panel
        title="Current session"
        description="Temporary workspace results are separate from persistent report history."
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-2xl font-semibold">
              {availableCount}/3
            </p>

            <p className="mt-1 text-sm text-slate-500">
              Assessment types available in this session
            </p>
          </div>

          <button
            className="studio-button-secondary"
            disabled={availableCount === 0}
            onClick={exportWorkspace}
          >
            <Download className="h-4 w-4" />
            Export session JSON
          </button>
        </div>
      </Panel>

      <Panel title="Evidence and interpretation boundaries">
        <div className="space-y-3 text-sm leading-6 text-slate-500">
          <p>
            Saved reports remain available after browser
            refresh and application restart unless deleted.
          </p>

          <p>
            Integrity verification checks whether the
            stored payload matches its recorded hash.
            It does not establish factual correctness
            or authenticity.
          </p>

          <p>
            Automated evaluation judgments remain
            provisional. Saved snapshots are not complete
            reproducible experiment records and do not
            certify production safety.
          </p>
        </div>
      </Panel>
    </div>
  );
}
