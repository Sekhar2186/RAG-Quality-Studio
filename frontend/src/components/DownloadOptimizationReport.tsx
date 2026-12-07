
"use client";

import { useState } from "react";
import {
  Download,
  FileText,
  Loader2,
} from "lucide-react";

interface DownloadOptimizationReportProps {
  datasetId: number | null;
  runIds: number[];
  disabled?: boolean;
}

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ??
  "http://127.0.0.1:8000";

export default function DownloadOptimizationReport({
  datasetId,
  runIds,
  disabled = false,
}: DownloadOptimizationReportProps) {
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState("");

  async function downloadReport() {
    if (datasetId === null || runIds.length === 0) {
      setError("Select at least one evaluation run.");
      return;
    }

    setDownloading(true);
    setError("");

    try {
      const params = new URLSearchParams({
        dataset_id: String(datasetId),
      });

      runIds.forEach((runId) => {
        params.append("run_ids", String(runId));
      });

      const response = await fetch(
        `${API_BASE_URL}/api/optimization/report?${params.toString()}`
      );

      if (!response.ok) {
        let message = "Failed to generate the PDF report.";

        try {
          const data = await response.json();

          if (typeof data.detail === "string") {
            message = data.detail;
          }
        } catch {
          message = `Report request failed: ${response.status}`;
        }

        throw new Error(message);
      }

      const blob = await response.blob();

      if (blob.type !== "application/pdf") {
        throw new Error(
          "The server did not return a PDF file."
        );
      }

      const url = URL.createObjectURL(blob);

      const link = document.createElement("a");
      link.href = url;
      link.download =
        `RAG_Optimization_Report_Dataset_${datasetId}.pdf`;

      document.body.appendChild(link);
      link.click();
      link.remove();

      window.setTimeout(() => {
        URL.revokeObjectURL(url);
      }, 1000);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to download report."
      );
    } finally {
      setDownloading(false);
    }
  }

  return (
    <div className="space-y-2">
      <button
        type="button"
        onClick={() => void downloadReport()}
        disabled={
          disabled ||
          downloading ||
          datasetId === null ||
          runIds.length === 0
        }
        className="flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-5 py-3 font-semibold text-slate-800 transition-colors hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {downloading ? (
          <Loader2 className="h-5 w-5 animate-spin" />
        ) : (
          <Download className="h-5 w-5" />
        )}

        {downloading
          ? "Generating PDF..."
          : "Download Optimization Report"}
      </button>

      <div className="flex items-center gap-2 text-sm text-gray-500">
        <FileText className="h-4 w-4" />
        <span>
          {runIds.length} selected evaluation{" "}
          {runIds.length === 1 ? "run" : "runs"}
        </span>
      </div>

      {error && (
        <p role="alert" className="text-sm text-red-600">
          {error}
        </p>
      )}
    </div>
  );
}
