"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import {
  Activity,
  BarChart3,
  BookOpen,
  BrainCircuit,
  ChevronDown,
  CircleHelp,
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
  RefreshCw,
  ScanSearch,
  Network,
  ClipboardCheck,
  History,
} from "lucide-react";

import { externalApi } from "@/lib/api";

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

type ConnectionStatus =
  | "checking"
  | "connected"
  | "disconnected";

function isItemActive(pathname: string, href: string) {
  return (
    pathname === href ||
    (href !== "/" && pathname.startsWith(`${href}/`))
  );
}

export default function Sidebar() {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [openMenu, setOpenMenu] = useState<string | null>(null);
  const [status, setStatus] =
    useState<ConnectionStatus>("checking");
  const navRef = useRef<HTMLDivElement>(null);

  async function checkConnection() {
    setStatus("checking");

    try {
      await externalApi.checkHealth();
      setStatus("connected");
    } catch {
      setStatus("disconnected");
    }
  }

  useEffect(() => {
    let active = true;

    externalApi
      .checkHealth()
      .then(() => {
        if (active) setStatus("connected");
      })
      .catch(() => {
        if (active) setStatus("disconnected");
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (
        navRef.current &&
        !navRef.current.contains(event.target as Node)
      ) {
        setOpenMenu(null);
      }
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpenMenu(null);
        setMobileOpen(false);
      }
    }

    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleEscape);

    return () => {
      document.removeEventListener(
        "mousedown",
        handleClickOutside
      );
      document.removeEventListener("keydown", handleEscape);
    };
  }, []);

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-[1800px] items-center justify-between gap-4 px-4 md:px-6 xl:px-8">
        <div className="flex items-center gap-6">
          <Link
            href="/"
            onClick={() => {
              setOpenMenu(null);
              setMobileOpen(false);
            }}
            className="flex items-center gap-2.5 shrink-0"
          >
            <div className="rounded-lg bg-slate-900 p-2 text-white">
              <BrainCircuit className="h-5 w-5" />
            </div>

            <div className="leading-tight">
              <p className="text-sm font-semibold text-slate-900">
                RAG Quality Studio
              </p>
            </div>
          </Link>

          <nav
            ref={navRef}
            aria-label="Main navigation"
            className="hidden items-center gap-1 lg:flex"
          >
            {navigation.map((section) => {
              const sectionActive = section.items.some((item) =>
                isItemActive(pathname, item.href)
              );
              const isOpen = openMenu === section.label;

              return (
                <div key={section.label} className="relative">
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    onClick={() =>
                      setOpenMenu((current) =>
                        current === section.label
                          ? null
                          : section.label
                      )
                    }
                    className={`flex items-center gap-1.5 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors ${
                      sectionActive
                        ? "bg-slate-900 text-white"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`}
                  >
                    <span>{section.label}</span>
                    <ChevronDown
                      className={`h-3.5 w-3.5 transition-transform ${
                        isOpen ? "rotate-180" : ""
                      }`}
                    />
                  </button>

                  {isOpen && (
                    <div className="absolute left-0 top-full mt-2 w-60 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg">
                      {section.items.map((item) => {
                        const Icon = item.icon;
                        const active = isItemActive(
                          pathname,
                          item.href
                        );

                        return (
                          <Link
                            key={item.href}
                            href={item.href}
                            aria-current={
                              active ? "page" : undefined
                            }
                            onClick={() => setOpenMenu(null)}
                            className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors ${
                              active
                                ? "bg-slate-900 text-white"
                                : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                            }`}
                          >
                            <Icon className="h-4 w-4 shrink-0" />
                            <span>{item.name}</span>
                          </Link>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })}
          </nav>
        </div>

        <div className="flex items-center gap-2">
          <div
            role="status"
            className="hidden items-center gap-2 rounded-full border border-slate-200 px-3 py-1.5 sm:flex"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                status === "connected"
                  ? "bg-emerald-500"
                  : status === "disconnected"
                    ? "bg-red-500"
                    : "animate-pulse bg-amber-500"
              }`}
            />

            <span className="text-xs font-medium text-slate-600">
              {status === "connected"
                ? "Backend connected"
                : status === "disconnected"
                  ? "Backend offline"
                  : "Checking backend"}
            </span>
          </div>

          <button
            type="button"
            aria-label="Check backend connection"
            title="Check backend connection"
            onClick={checkConnection}
            disabled={status === "checking"}
            className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"
          >
            <RefreshCw
              className={`h-4 w-4 ${
                status === "checking" ? "animate-spin" : ""
              }`}
            />
          </button>

          <a
            href={`${
              process.env.NEXT_PUBLIC_API_URL ??
              "http://127.0.0.1:8000"
            }/docs`}
            target="_blank"
            rel="noopener noreferrer"
            title="Backend API documentation"
            aria-label="Backend API documentation"
            className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"
          >
            <CircleHelp className="h-5 w-5" />
          </a>

          <button
            type="button"
            aria-label="Toggle navigation"
            aria-expanded={mobileOpen}
            onClick={() =>
              setMobileOpen((current) => !current)
            }
            className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
          >
            {mobileOpen ? (
              <X className="h-5 w-5" />
            ) : (
              <Menu className="h-5 w-5" />
            )}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div className="max-h-[calc(100dvh-64px)] overflow-y-auto border-t border-slate-200 bg-white px-4 py-4 lg:hidden">
          <nav
            aria-label="Mobile navigation"
            className="space-y-5"
          >
            {navigation.map((section) => (
              <div key={section.label}>
                <p className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-widest text-slate-400">
                  {section.label}
                </p>

                <div className="space-y-1">
                  {section.items.map((item) => {
                    const Icon = item.icon;
                    const active = isItemActive(
                      pathname,
                      item.href
                    );

                    return (
                      <Link
                        key={item.href}
                        href={item.href}
                        aria-current={
                          active ? "page" : undefined
                        }
                        onClick={() => setMobileOpen(false)}
                        className={`flex items-center gap-3 rounded-lg px-3 py-2 text-[13px] font-medium ${
                          active
                            ? "bg-slate-900 text-white"
                            : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                        }`}
                      >
                        <Icon className="h-4 w-4 shrink-0" />
                        <span>{item.name}</span>
                      </Link>
                    );
                  })}
                </div>
              </div>
            ))}
          </nav>
        </div>
      )}
    </header>
  );
}