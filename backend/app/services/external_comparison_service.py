from copy import deepcopy
from time import perf_counter
from uuid import uuid4

from app.services.trace_matching_service import (
    match_external_traces,
)

from app.services.comparison_eligibility_service import (
    assess_pair_eligibility,
    summarize_comparison_eligibility,
)

from app.services.external_evaluation_service import (
    METRIC_NAMES,
    evaluate_external_trace,
    summarize_external_results,
    summarize_faithfulness_reliability,
)

from app.services.external_diagnosis_service import (
    diagnose_external_trace,
    summarize_external_diagnoses,
)

from app.services.unified_advisor_service import (
    generate_unified_improvement_plan,
)

from app.services.run_advisor_service import (
    generate_run_improvement_plan,
)

from app.services.metric_comparison_service import (
    assess_configuration_compatibility,
    compare_evaluated_pair,
    summarize_metric_comparisons,
)

from app.services.failure_resolution_service import (
    compare_failure_resolution,
    summarize_failure_resolution,
)

from app.services.recommendation_validation_service import (
    validate_run_recommendations,
    extract_contradicted_claim_count,
)

from app.services.optimization_verdict_service import (
    generate_optimization_verdict,
)


def build_evaluation_configuration(
    k,
    include_semantic,
    include_faithfulness,
):

    session_id = str(uuid4())

    return {
        "evaluation_session_id": session_id,

        "k": k,

        "evaluator_version": "phase18_v1",

        "include_semantic": include_semantic,

        "include_faithfulness": include_faithfulness,

        "metric_implementation_id": (
            f"local-metrics:{session_id}"
        ),

        "semantic_evaluator_id": (
            f"local-semantic:{session_id}"
            if include_semantic
            else None
        ),

        "faithfulness_evaluator_id": (
            f"local-faithfulness:{session_id}"
            if include_faithfulness
            else None
        ),

        "configuration_scope": (
            "same_comparison_execution"
        ),

        "model_artifact_identity_verified": False,

        "latency_conditions_verified": False,
    }


def evaluate_comparison_trace(
    trace,
    k,
    include_semantic,
    include_faithfulness,
):

    evaluated = evaluate_external_trace(
        trace,
        k=k,
        include_semantic=include_semantic,
        include_faithfulness=include_faithfulness,
    )

    diagnosis = diagnose_external_trace(
        trace,
        evaluated,
    )

    result = {
        "trace_id": trace.id,

        "question": trace.question,

        "metrics": {
            metric: evaluated.get(metric)
            for metric in METRIC_NAMES
        },

        "faithfulness_details": evaluated.get(
            "faithfulness_details"
        ),

        "faithfulness_reliability": evaluated.get(
            "faithfulness_reliability"
        ),

        "evaluation_errors": evaluated.get(
            "evaluation_errors",
            [],
        ),

        "diagnosis": diagnosis,
    }

    reliability = result[
        "faithfulness_reliability"
    ]

    if (
        isinstance(reliability, dict)
        and reliability.get("status") == "provisional"
    ):

        score = result["metrics"][
            "faithfulness_score"
        ]

        claim_count = (
            extract_contradicted_claim_count(
                result,
                score,
            )
        )

        if claim_count is None:

            reliability = {
                **reliability,

                "status": "requires_review",

                "reason": (
                    "Claim evidence failed comparison "
                    "integrity validation"
                ),

                "usable_for_diagnosis": False,

                "diagnostic_score": None,

                "requires_review": True,
            }

            evaluated[
                "faithfulness_reliability"
            ] = reliability

            result[
                "faithfulness_reliability"
            ] = reliability

            diagnosis = diagnose_external_trace(
                trace,
                evaluated,
            )

            result["diagnosis"] = diagnosis

    result["improvement_plan"] = (
        generate_unified_improvement_plan(
            diagnosis=diagnosis,
            metrics=evaluated,
        )
    )

    return result


def evaluate_run_traces(
    traces,
    k,
    include_semantic,
    include_faithfulness,
):

    return [
        evaluate_comparison_trace(
            trace,
            k=k,
            include_semantic=include_semantic,
            include_faithfulness=include_faithfulness,
        )
        for trace in traces
    ]


def summarize_run_evaluation(
    run,
    results,
):

    return {
        "run_id": run.id,

        "project_id": run.project_id,

        "source_name": run.source_name,

        "trace_count": len(results),

        "summary": summarize_external_results(
            [
                result["metrics"]
                for result in results
            ]
        ),

        "faithfulness_summary": (
            summarize_faithfulness_reliability(
                results
            )
        ),

        "diagnosis_summary": (
            summarize_external_diagnoses(
                [
                    result["diagnosis"]
                    for result in results
                ]
            )
        ),

        "run_improvement_plan": (
            generate_run_improvement_plan(
                results
            )
        ),

        "results": results,
    }


def compare_external_runs(
    baseline_run,
    optimized_run,
    k=3,
    include_semantic=True,
    include_faithfulness=True,
):

    started_at = perf_counter()

    if baseline_run.id == optimized_run.id:

        raise ValueError(
            "Baseline and optimized runs must be different"
        )

    if (
        baseline_run.project_id
        != optimized_run.project_id
    ):

        raise ValueError(
            "Both runs must belong to the same project"
        )

    if (
        isinstance(k, bool)
        or not isinstance(k, int)
        or not 1 <= k <= 100
    ):

        raise ValueError(
            "k must be an integer between 1 and 100"
        )

    baseline_traces = sorted(
        baseline_run.traces,
        key=lambda trace: trace.id,
    )

    optimized_traces = sorted(
        optimized_run.traces,
        key=lambda trace: trace.id,
    )

    if not baseline_traces or not optimized_traces:

        raise ValueError(
            "Both runs must contain at least one trace"
        )

    matching = match_external_traces(
        baseline_traces,
        optimized_traces,
    )

    configuration = (
        build_evaluation_configuration(
            k=k,
            include_semantic=include_semantic,
            include_faithfulness=include_faithfulness,
        )
    )

    compatibility = (
        assess_configuration_compatibility(
            configuration,
            deepcopy(configuration),
            latency_conditions_verified=False,
        )
    )

    baseline_results = evaluate_run_traces(
        baseline_traces,
        k=k,
        include_semantic=include_semantic,
        include_faithfulness=include_faithfulness,
    )

    optimized_results = evaluate_run_traces(
        optimized_traces,
        k=k,
        include_semantic=include_semantic,
        include_faithfulness=include_faithfulness,
    )

    baseline_trace_index = {
        trace.id: trace
        for trace in baseline_traces
    }

    optimized_trace_index = {
        trace.id: trace
        for trace in optimized_traces
    }

    baseline_result_index = {
        result["trace_id"]: result
        for result in baseline_results
    }

    optimized_result_index = {
        result["trace_id"]: result
        for result in optimized_results
    }

    eligibility_assessments = []

    pair_comparisons = []

    failure_resolutions = []

    for pair in matching["matched_pairs"]:

        baseline_id = pair["baseline_trace_id"]

        optimized_id = pair["optimized_trace_id"]

        baseline_trace = baseline_trace_index[
            baseline_id
        ]

        optimized_trace = optimized_trace_index[
            optimized_id
        ]

        baseline_result = baseline_result_index[
            baseline_id
        ]

        optimized_result = optimized_result_index[
            optimized_id
        ]

        eligibility = assess_pair_eligibility(
            baseline_trace,
            optimized_trace,
        )

        comparison = compare_evaluated_pair(
            baseline_result,
            optimized_result,
            eligibility,
            compatibility,
        )

        resolution = compare_failure_resolution(
            baseline_result,
            optimized_result,
            comparison,
        )

        eligibility_assessments.append(
            eligibility
        )

        pair_comparisons.append(
            comparison
        )

        failure_resolutions.append(
            resolution
        )

    baseline_evaluation = (
        summarize_run_evaluation(
            baseline_run,
            baseline_results,
        )
    )

    optimized_evaluation = (
        summarize_run_evaluation(
            optimized_run,
            optimized_results,
        )
    )

    recommendation_validation = (
        validate_run_recommendations(
            baseline_plan=baseline_evaluation[
                "run_improvement_plan"
            ],

            pair_comparisons=pair_comparisons,

            failure_resolutions=failure_resolutions,

            baseline_results=baseline_results,

            optimized_results=optimized_results,
        )
    )

    verdict = generate_optimization_verdict(
        matching=matching,

        eligibility_assessments=(
            eligibility_assessments
        ),

        pair_comparisons=pair_comparisons,

        failure_resolutions=failure_resolutions,

        recommendation_validation=(
            recommendation_validation
        ),
    )

    return {
        "evaluator_version": "phase18_v1",
        "method": (
            "independent_external_rag_comparison"
        ),

        "project_id": baseline_run.project_id,

        "baseline_run_id": baseline_run.id,

        "optimized_run_id": optimized_run.id,

        "configuration": configuration,

        "configuration_compatibility": (
            compatibility
        ),

        "matching": matching,

        "eligibility": {
            "summary": (
                summarize_comparison_eligibility(
                    eligibility_assessments
                )
            ),

            "assessments": (
                eligibility_assessments
            ),
        },

        "baseline_evaluation": (
            baseline_evaluation
        ),

        "optimized_evaluation": (
            optimized_evaluation
        ),

        "metric_comparison": {
            "summary": (
                summarize_metric_comparisons(
                    pair_comparisons
                )
            ),

            "pairs": pair_comparisons,
        },

        "failure_resolution": {
            "summary": (
                summarize_failure_resolution(
                    failure_resolutions
                )
            ),

            "pairs": failure_resolutions,
        },

        "recommendation_validation": (
            recommendation_validation
        ),

        "optimization_verdict": verdict,

        "comparison_execution_seconds": round(
            perf_counter() - started_at,
            4,
        ),

        "deployment_readiness_assessed": False,

        "limitations": [
            (
                "Both runs are independently evaluated "
                "during the same comparison execution."
            ),
            (
                "Evaluator configuration identifiers describe "
                "the current execution, not verified model "
                "artifact hashes."
            ),
            (
                "AI-based faithfulness evaluations remain "
                "provisional."
            ),
            (
                "Latency is excluded from comparative "
                "decisions because measurement conditions "
                "have not been verified."
            ),
            (
                "Unmatched questions are excluded from "
                "paired metric comparisons."
            ),
            (
                "Recommendation achievement does not prove "
                "that recommended actions were implemented."
            ),
            (
                "Observed improvements do not establish "
                "statistical significance or causation."
            ),
            (
                "Optimization comparison does not establish "
                "deployment readiness."
            ),
        ],
    }