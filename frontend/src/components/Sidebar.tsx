"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

import {
  Activity,
  BarChart3,
  BookOpen,
  BrainCircuit,
  Database,
  FolderKanban,
  LayoutDashboard,
  SlidersHorizontal,
  FileText,
  Files,
  Upload,
  Search,
  Lightbulb,
  ShieldCheck,
  GitCompare,
  Settings,
  Menu,
  X,
  Server,
  ScanSearch,
  Network,
  ClipboardCheck,
  History,
} from "lucide-react";

const navigation = [
  {
    label: "Workspace",
    items: [
      {
        name: "Overview",
        href: "/",
        icon: LayoutDashboard,
      },
      {
        name: "Projects",
        href: "/projects",
        icon: FolderKanban,
      },
      {
        name: "Documents",
        href: "/documents",
        icon: Files,
      },
      {
        name: "Datasets",
        href: "/datasets",
        icon: Database,
      },
      {
        name: "External Traces",
        href: "/external-rag",
        icon: Upload,
      },
      {
        name: "External Connections",
        href: "/external-connections",
        icon: Network,
      },
    ],
  },
  {
    label: "Evaluation",
    items: [
      {
        name: "Evaluation Studio",
        href: "/evaluation-studio",
        icon: BarChart3,
      },
      {
        name: "Automated Assessment",
        href: "/external-assessments",
        icon: ClipboardCheck,
      },
      {
        name: "Execution History",
        href: "/external-executions",
        icon: History,
      },
      {
        name: "Trace Inspector",
        href: "/trace-inspector",
        icon: Search,
      },
      {
        name: "Dataset Evaluation",
        href: "/evaluations",
        icon: Activity,
      },
      {
        name: "Live Evaluation",
        href: "/live-evaluations",
        icon: BrainCircuit,
      },
      {
        name: "Relevance Labeling",
        href: "/relevance",
        icon: BookOpen,
      },
    ],
  },
  {
    label: "Intelligence",
    items: [
      {
        name: "Failure Intelligence",
        href: "/failures",
        icon: ScanSearch,
      },
      {
        name: "Improvement Advisor",
        href: "/advisor",
        icon: Lightbulb,
      },
      {
        name: "Version Comparison",
        href: "/comparison",
        icon: GitCompare,
      },
      {
        name: "Top-K Optimization",
        href: "/optimization",
        icon: SlidersHorizontal,
      },
      {
        name: "Deployment Readiness",
        href: "/readiness",
        icon: ShieldCheck,
      },
    ],
  },
  {
    label: "Management",
    items: [
      {
        name: "Reports",
        href: "/reports",
        icon: FileText,
      },
      {
        name: "Settings",
        href: "/settings",
        icon: Settings,
      },
    ],
  },
];

export default function Sidebar() {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] =
    useState(false);

  return (
    <>
      <div className="sticky top-0 z-30 flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 text-slate-900 lg:hidden">
        <Link
          href="/"
          className="flex items-center gap-2"
        >
          <BrainCircuit className="h-6 w-6 text-slate-900" />

          <span className="font-semibold">
            RAG Quality Studio
          </span>
        </Link>

        <button
          type="button"
          aria-label="Toggle navigation"
          aria-expanded={mobileOpen}
          onClick={() =>
            setMobileOpen((current) => !current)
          }
          className="rounded-lg p-2 text-slate-600 hover:bg-slate-100"
        >
          {mobileOpen ? <X /> : <Menu />}
        </button>
      </div>

      {mobileOpen && (
        <button
          type="button"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
          className="fixed inset-0 z-30 bg-slate-950/50 lg:hidden"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex h-dvh w-64 shrink-0 flex-col border-r border-slate-200 bg-white text-slate-900 transition-transform duration-200 lg:sticky lg:top-0 lg:translate-x-0 ${mobileOpen
            ? "translate-x-0"
            : "-translate-x-full"
          }`}
      >
        <div className="border-b border-slate-200 px-5 py-6">
          <Link
            href="/"
            onClick={() => setMobileOpen(false)}
            className="flex items-center gap-3"
          >
            <div className="rounded-xl bg-slate-900 p-2.5 text-white">
              <BrainCircuit className="h-6 w-6" />
            </div>

            <div>
              <p className="text-base font-semibold text-slate-900">
                RAG Quality
              </p>

              <p className="text-sm text-slate-500">
                Studio
              </p>
            </div>
          </Link>

          <p className="mt-4 text-xs leading-5 text-slate-500">
            Evaluate. Diagnose. Improve.
          </p>
        </div>

        <nav
          aria-label="Main navigation"
          className="flex-1 space-y-6 overflow-y-auto px-3 py-5"
        >
          {navigation.map((section) => (
            <div key={section.label}>
              <p className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-widest text-slate-400">
                {section.label}
              </p>

              <div className="space-y-1">
                {section.items.map((item) => {
                  const Icon = item.icon;

                  const active =
                    pathname === item.href ||
                    (item.href !== "/" &&
                      pathname.startsWith(
                        `${item.href}/`
                      ));

                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      aria-current={
                        active ? "page" : undefined
                      }
                      onClick={() =>
                        setMobileOpen(false)
                      }
                      className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13px] font-medium ${active
                          ? "bg-slate-900 text-white"
                          : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                        }`}
                    >
                      <Icon className="h-[17px] w-[17px] shrink-0" />

                      <span>{item.name}</span>
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-slate-200 px-5 py-4">
          <div className="flex items-center gap-3">
            <Server className="h-4 w-4 text-slate-400" />

            <div>
              <p className="text-xs font-medium text-slate-700">
                Local workspace
              </p>

              <p className="mt-1 text-[11px] text-slate-500">
                Independent RAG evaluation
              </p>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}