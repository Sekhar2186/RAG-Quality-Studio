
"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
  useRef,
  useCallback,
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

const STORAGE_KEY =
  "rag-quality-studio.assessments.v1";

const STORAGE_VERSION = 1;

interface AssessmentState {
  evaluation: ExternalEvaluationResponse | null;
  comparison: ExternalComparisonResponse | null;
  readiness: ReadinessResponse | null;
}

interface StoredAssessments extends AssessmentState {
  version: number;
}

interface AssessmentContextValue {
  evaluation: ExternalEvaluationResponse | null;

  setEvaluation: Dispatch<
    SetStateAction<ExternalEvaluationResponse | null>
  >;

  comparison: ExternalComparisonResponse | null;

  setComparison: Dispatch<
    SetStateAction<ExternalComparisonResponse | null>
  >;

  readiness: ReadinessResponse | null;

  setReadiness: Dispatch<
    SetStateAction<ReadinessResponse | null>
  >;

  clearAssessments: () => void;
}

const EMPTY_STATE: AssessmentState = {
  evaluation: null,
  comparison: null,
  readiness: null,
};

const AssessmentContext =
  createContext<AssessmentContextValue | null>(null);

function isObject(
  value: unknown,
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function restoreAssessments(): AssessmentState {
  try {
    const raw = window.localStorage.getItem(
      STORAGE_KEY,
    );

    if (!raw) {
      return { ...EMPTY_STATE };
    }

    const parsed: unknown = JSON.parse(raw);

    if (
      !isObject(parsed) ||
      parsed.version !== STORAGE_VERSION
    ) {
      return { ...EMPTY_STATE };
    }

    const evaluation = isObject(parsed.evaluation)
      ? (
          parsed.evaluation as unknown as
            ExternalEvaluationResponse
        )
      : null;

    const comparison = isObject(parsed.comparison)
      ? (
          parsed.comparison as unknown as
            ExternalComparisonResponse
        )
      : null;

    const readiness = isObject(parsed.readiness)
      ? (
          parsed.readiness as unknown as
            ReadinessResponse
        )
      : null;

    return {
      evaluation,
      comparison,
      readiness,
    };
  } catch {
    return { ...EMPTY_STATE };
  }
}

function persistAssessments(
  state: AssessmentState,
): void {
  try {
    if (
      state.evaluation === null &&
      state.comparison === null &&
      state.readiness === null
    ) {
      window.localStorage.removeItem(STORAGE_KEY);
      return;
    }

    const payload: StoredAssessments = {
      version: STORAGE_VERSION,
      ...state,
    };

    window.localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify(payload),
    );
  } catch (error) {
    console.warn(
      "Assessment workspace could not be persisted.",
      error,
    );
  }
}

export function AssessmentProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [state, setState] =
    useState<AssessmentState>(EMPTY_STATE);

  const stateRef = useRef<AssessmentState>(
    EMPTY_STATE,
  );

  const initializedRef = useRef(false);

  const initialize = useCallback(() => {
    if (!initializedRef.current) {
      stateRef.current = restoreAssessments();
      initializedRef.current = true;
    }

    return stateRef.current;
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setState(initialize());
    }, 0);

    return () => window.clearTimeout(timer);
  }, [initialize]);

  const updateState = useCallback(
    (
      updater: (
        previous: AssessmentState,
      ) => AssessmentState,
    ) => {
      const previous = initialize();
      const next = updater(previous);

      stateRef.current = next;

      setState(next);

      persistAssessments(next);
    },
    [initialize],
  );

  const setEvaluation: Dispatch<
    SetStateAction<ExternalEvaluationResponse | null>
  > = useCallback(
    (action) => {
      updateState((previous) => ({
        ...previous,
        evaluation:
          typeof action === "function"
            ? action(previous.evaluation)
            : action,
      }));
    },
    [updateState],
  );

  const setComparison: Dispatch<
    SetStateAction<ExternalComparisonResponse | null>
  > = useCallback(
    (action) => {
      updateState((previous) => ({
        ...previous,
        comparison:
          typeof action === "function"
            ? action(previous.comparison)
            : action,
      }));
    },
    [updateState],
  );

  const setReadiness: Dispatch<
    SetStateAction<ReadinessResponse | null>
  > = useCallback(
    (action) => {
      updateState((previous) => ({
        ...previous,
        readiness:
          typeof action === "function"
            ? action(previous.readiness)
            : action,
      }));
    },
    [updateState],
  );

  const clearAssessments = useCallback(() => {
    updateState(() => ({ ...EMPTY_STATE }));
  }, [updateState]);

  return (
    <AssessmentContext.Provider
      value={{
        evaluation: state.evaluation,
        setEvaluation,
        comparison: state.comparison,
        setComparison,
        readiness: state.readiness,
        setReadiness,
        clearAssessments,
      }}
    >
      {children}
    </AssessmentContext.Provider>
  );
}

export function useAssessments() {
  const context = useContext(AssessmentContext);

  if (!context) {
    throw new Error(
      "useAssessments must be used inside AssessmentProvider",
    );
  }

  return context;
}
