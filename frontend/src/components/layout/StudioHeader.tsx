"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";

import {
  RefreshCw,
  CircleHelp,
} from "lucide-react";

import { externalApi } from "@/lib/api";
import { formatLabel } from "@/lib/formatters";

type ConnectionStatus =
  | "checking"
  | "connected"
  | "disconnected";

export default function StudioHeader() {
  const pathname = usePathname();

  const [status, setStatus] =
    useState<ConnectionStatus>("checking");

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

  const currentPage =
    pathname === "/"
      ? "Overview"
      : formatLabel(
          pathname
            .split("/")
            .filter(Boolean)
            .join(" / ")
            .replace(/-/g, "_")
        );

  return (
    <header className="sticky top-0 z-20 flex min-h-16 flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white/95 px-4 py-3 backdrop-blur md:px-8">
      <div className="flex items-center gap-2 text-sm">
        <span className="text-slate-400">
          Workspace
        </span>

        <span className="text-slate-300">/</span>

        <span className="font-medium text-slate-800">
          {currentPage}
        </span>
      </div>

      <div className="flex items-center gap-3">
        <div
          role="status"
          className="flex items-center gap-2 rounded-full border border-slate-200 px-3 py-1.5"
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
              status === "checking"
                ? "animate-spin"
                : ""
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
      </div>
    </header>
  );
}