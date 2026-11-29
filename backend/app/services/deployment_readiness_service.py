from time import perf_counter

from app.schemas.readiness import (
    ReadinessRequest,
)

from app.services.external_comparison_service import (
    evaluate_run_traces,
    summarize_run_evaluation,
)

from app.services.quality_gate_service import (
    evaluate_quality_gates,
)

from app.services.evidence_sufficiency_service import (
    assess_evidence_sufficiency,
)

from app.services.readiness_risk_service import (
    assess_readiness_risks,
)

from app.services.readiness_verdict_service import (
    generate_readiness_verdict,
)


def assess_evaluated_results(
    results: list[dict],
    policy,
):

    seen_ids = set()

    for result in results:

        trace_id = result.get("trace_id")

        if (
            not isinstance(trace_id, int)
            or isinstance(trace_id, bool)
            or trace_id <= 0
        ):

            raise ValueError(
                "Invalid evaluated trace ID."
            )

        if trace_id in seen_ids:

            raise ValueError(
                "Duplicate evaluated trace ID."
            )

        seen_ids.add(trace_id)

    quality_gates = evaluate_quality_gates(
        results,
        policy,
    )

    evidence = assess_evidence_sufficiency(
        results,
        quality_gates,
        policy,
    )

    risks = assess_readiness_risks(
        results,
        policy,
    )

    verdict = generate_readiness_verdict(
        quality_gates,
        evidence,
        risks,
        policy,
    )

    return {
        "method": "independent_deployment_readiness",
        "policy": policy.model_dump(),
        "quality_gates": quality_gates,
        "evidence_sufficiency": evidence,
        "risk_assessment": risks,
        "verdict": verdict,
    }


def assess_external_run_readiness(
    run,
    request: ReadinessRequest,
):

    started = perf_counter()

    if not run.traces:

        raise ValueError(
            "Cannot assess an empty external RAG run."
        )

    results = evaluate_run_traces(
    sorted(
        run.traces,
        key=lambda trace: trace.id,
    ),
    request.k,
    request.include_semantic,
    request.include_faithfulness,
)

    assessment = assess_evaluated_results(
        results,
        request.policy,
    )

    evaluation = summarize_run_evaluation(
        run,
        results,
    )

    return {
        "run_id": run.id,
        "project_id": run.project_id,
        "source_name": run.source_name,
        "trace_count": len(results),
        "configuration": {
            "k": request.k,
            "include_semantic": (
                request.include_semantic
            ),
            "include_faithfulness": (
                request.include_faithfulness
            ),
        },
        **assessment,
        "evaluation": evaluation,
        "assessment_execution_seconds": round(
            perf_counter() - started,
            4,
        ),
    }