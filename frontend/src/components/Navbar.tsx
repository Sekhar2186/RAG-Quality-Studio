"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";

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

export default function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [openMenu, setOpenMenu] = useState<string | null>(null);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [status, setStatus] =
    useState<ConnectionStatus>("checking");
  const navRef = useRef<HTMLDivElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);

  const allItems = useMemo(
    () =>
      navigation.flatMap((section) =>
        section.items.map((item) => ({
          ...item,
          section: section.label,
        }))
      ),
    []
  );

  const activeItem = useMemo(
    () =>
      allItems.find((item) =>
        isItemActive(pathname, item.href)
      ),
    [allItems, pathname]
  );

  const filteredItems = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return allItems;
    return allItems.filter(
      (item) =>
        item.name.toLowerCase().includes(q) ||
        item.section.toLowerCase().includes(q)
    );
  }, [allItems, query]);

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

    function handleKeyDown(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpenMenu(null);
        setMobileOpen(false);
        setQuery("");
        setSelectedIndex(0);
        setPaletteOpen((current) => !current);
        return;
      }

      if (event.key === "Escape") {
        setOpenMenu(null);
        setMobileOpen(false);
        setPaletteOpen(false);
      }
    }

    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);

    return () => {
      document.removeEventListener(
        "mousedown",
        handleClickOutside
      );
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, []);

  useEffect(() => {
    if (paletteOpen) {
      searchInputRef.current?.focus();
    }
  }, [paletteOpen]);

  function openPalette() {
    setOpenMenu(null);
    setMobileOpen(false);
    setQuery("");
    setSelectedIndex(0);
    setPaletteOpen(true);
  }

  function navigateTo(href: string) {
    setPaletteOpen(false);
    setOpenMenu(null);
    setMobileOpen(false);
    router.push(href);
  }

  return (
    <>
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-[1800px] items-center justify-between gap-4 px-4 md:px-6 lg:grid lg:grid-cols-[1fr_auto_1fr] xl:px-8">
        <div className="flex shrink-0 items-center gap-2.5 lg:justify-self-start">
          <Link
            href="/"
            onClick={() => {
              setOpenMenu(null);
              setMobileOpen(false);
            }}
            className="flex items-center gap-2.5"
          >
            <div className="rounded-lg bg-slate-900 p-2 text-white">
              <BrainCircuit className="h-5 w-5" />
            </div>

            <span className="text-sm font-semibold text-slate-900">
              RAG Quality Studio
            </span>
          </Link>

          {activeItem && (
            <div className="hidden items-center gap-2 xl:flex">
              <span className="text-slate-300">/</span>
              <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                {activeItem.name}
              </span>
            </div>
          )}
        </div>

        <nav
          ref={navRef}
          aria-label="Main navigation"
          className="hidden items-center gap-1 lg:flex lg:justify-self-center"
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

        <div className="flex items-center gap-2 lg:justify-self-end">
          <button
            type="button"
            onClick={openPalette}
            title="Quick jump (⌘K)"
            aria-label="Quick jump to page"
            className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:border-slate-300 hover:bg-slate-100 hover:text-slate-900"
          >
            <Search className="h-3.5 w-3.5" />
            <span className="hidden md:inline">Jump</span>
            <kbd className="hidden rounded border border-slate-200 bg-white px-1.5 py-0.5 text-[10px] font-semibold text-slate-500 sm:inline">
              ⌘K
            </kbd>
          </button>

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

      {paletteOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Quick jump navigation"
          className="fixed inset-0 z-50 flex items-start justify-center bg-slate-950/35 px-4 pt-24 backdrop-blur-[2px]"
          onClick={() => setPaletteOpen(false)}
        >
          <div
            className="w-full max-w-lg overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="flex items-center gap-3 border-b border-slate-200 px-4 py-3.5">
              <Search className="h-4 w-4 shrink-0 text-slate-400" />
              <input
                ref={searchInputRef}
                type="text"
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value);
                  setSelectedIndex(0);
                }}
                onKeyDown={(event) => {
                  if (event.key === "ArrowDown") {
                    event.preventDefault();
                    setSelectedIndex((current) =>
                      filteredItems.length === 0
                        ? 0
                        : (current + 1) % filteredItems.length
                    );
                  } else if (event.key === "ArrowUp") {
                    event.preventDefault();
                    setSelectedIndex((current) =>
                      filteredItems.length === 0
                        ? 0
                        : (current - 1 + filteredItems.length) %
                          filteredItems.length
                    );
                  } else if (
                    event.key === "Enter" &&
                    filteredItems[selectedIndex]
                  ) {
                    event.preventDefault();
                    navigateTo(filteredItems[selectedIndex].href);
                  }
                }}
                placeholder="Jump to page or section..."
                className="w-full bg-transparent text-sm text-slate-900 placeholder:text-slate-400 outline-none focus:outline-none focus-visible:outline-none"
              />
              {query && (
                <button
                  type="button"
                  aria-label="Clear search"
                  onClick={() => {
                    setQuery("");
                    setSelectedIndex(0);
                    searchInputRef.current?.focus();
                  }}
                  className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
              <button
                type="button"
                onClick={() => setPaletteOpen(false)}
                className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-500 hover:bg-slate-100"
              >
                Esc
              </button>
            </div>

            <div className="max-h-80 overflow-y-auto p-2">
              {filteredItems.length === 0 ? (
                <p className="px-3 py-8 text-center text-sm text-slate-500">
                  No matching pages found.
                </p>
              ) : (
                filteredItems.map((item, index) => {
                  const Icon = item.icon;
                  const active = isItemActive(pathname, item.href);
                  const highlighted = index === selectedIndex;

                  return (
                    <button
                      key={item.href}
                      type="button"
                      onMouseEnter={() => setSelectedIndex(index)}
                      onClick={() => navigateTo(item.href)}
                      className={`flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-left text-sm transition-colors ${
                        highlighted
                          ? "bg-slate-900 text-white"
                          : "text-slate-700 hover:bg-slate-100"
                      }`}
                    >
                      <span className="flex items-center gap-3 font-medium">
                        <Icon className="h-4 w-4 shrink-0" />
                        <span>{item.name}</span>
                      </span>

                      <span
                        className={`text-xs ${
                          highlighted
                            ? "text-slate-300"
                            : "text-slate-400"
                        }`}
                      >
                        {active ? "Current · " : ""}
                        {item.section}
                      </span>
                    </button>
                  );
                })
              )}
            </div>

            <div className="flex items-center justify-between border-t border-slate-100 bg-slate-50 px-4 py-2 text-[11px] text-slate-500">
              <span>↑↓ Navigate</span>
              <span>↵ Open</span>
            </div>
          </div>
        </div>
      )}
    </>
  );
}