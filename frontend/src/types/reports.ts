export type ReportType =
  | "evaluation"
  | "comparison"
  | "readiness";

export type ExportFormat =
  | "pdf"
  | "csv"
  | "json";

export interface AssessmentReportSummary {
  id: number;
  project_id: number;
  report_type: ReportType;
  title: string;
  source_run_ids: number[];
  schema_version: string;
  payload_hash: string;
  created_at: string;
}

export interface AssessmentReportDetail
  extends AssessmentReportSummary {
  payload: Record<string, unknown>;
  integrity_verified: boolean;
}

export interface ReportIntegrity {
  report_id: number;
  payload_hash: string;
  integrity_verified: boolean;
}
