"use client";

import {
  createContext,
  useContext,
  useState,
} from "react";

import type {
  ReactNode,
  Dispatch,
  SetStateAction,
} from "react";

import type {
  ExternalEvaluationResponse,
  ExternalComparisonResponse,
} from "@/types/external-rag";

import type {
  ReadinessResponse,
} from "@/types/readiness";

interface AssessmentContextValue {
  evaluation: ExternalEvaluationResponse | null;

  setEvaluation: Dispatch<
    SetStateAction<
      ExternalEvaluationResponse | null
    >
  >;

  comparison: ExternalComparisonResponse | null;

  setComparison: Dispatch<
    SetStateAction<
      ExternalComparisonResponse | null
    >
  >;

  readiness: ReadinessResponse | null;

  setReadiness: Dispatch<
    SetStateAction<
      ReadinessResponse | null
    >
  >;

  clearAssessments: () => void;
}

const AssessmentContext =
  createContext<AssessmentContextValue | null>(
    null
  );

export function AssessmentProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [evaluation, setEvaluation] =
    useState<ExternalEvaluationResponse | null>(
      null
    );

  const [comparison, setComparison] =
    useState<ExternalComparisonResponse | null>(
      null
    );

  const [readiness, setReadiness] =
    useState<ReadinessResponse | null>(
      null
    );

  function clearAssessments() {
    setEvaluation(null);
    setComparison(null);
    setReadiness(null);
  }

  return (
    <AssessmentContext.Provider
      value={{
        evaluation,
        setEvaluation,
        comparison,
        setComparison,
        readiness,
        setReadiness,
        clearAssessments,
      }}
    >
      {children}
    </AssessmentContext.Provider>
  );
}

export function useAssessments() {
  const context = useContext(
    AssessmentContext
  );

  if (!context) {
    throw new Error(
      "useAssessments must be used inside AssessmentProvider"
    );
  }

  return context;
}