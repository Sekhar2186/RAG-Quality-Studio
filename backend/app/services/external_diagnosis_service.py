
from collections import Counter

from app.services.diagnosis_service import (
    diagnose_rag_failure,
)

from app.services.abstention_service import (
    assess_abstention,
)


def classify_external_failures(
    base: dict,
    findings: list[dict],
    metrics: dict,
) -> dict:

    detected = []

    finding_codes = {
        finding["code"]
        for finding in findings
    }

    retrieval_problem = (
        base["retrieval_status"] == "poor"
        or "missing_relevant_contexts" in finding_codes
    )

    answer_problem = (
        base["answer_status"] == "poor"
        or "contradicted_claim" in finding_codes
        or "unsupported_claim" in finding_codes
        or "inappropriate_abstention" in finding_codes
    )

    citation_validity = metrics.get(
        "citation_validity"
    )

    citation_problem = (
        "invalid_citations" in finding_codes
        or (
            citation_validity is not None
            and citation_validity < 1.0
        )
    )

    if retrieval_problem:

        detected.append("retrieval_failure")

    if answer_problem:

        if (
            base["retrieval_status"] == "adequate"
            and not retrieval_problem
        ):

            detected.append("generation_failure")

        else:

            detected.append("answer_quality_issue")

    if citation_problem:

        detected.append("citation_failure")

    result = {
        **base,
        "signals": list(base["signals"]),
        "recommendations": list(
            base["recommendations"]
        ),
        "detected_failure_types": detected,
        "detected_failure_count": len(detected),
        "citation_status": (
            "poor"
            if citation_problem
            else (
                "adequate"
                if citation_validity == 1.0
                else "unknown"
            )
        ),
    }

    if detected:

        result["failure_type"] = detected[0]

    explanations = {
        "retrieval_failure": (
            "Retrieval checks identified missing "
            "or insufficient labeled relevant evidence."
        ),
        "generation_failure": (
            "Relevant evidence was retrieved, but "
            "answer-quality checks identified a "
            "possible generation problem."
        ),
        "answer_quality_issue": (
            "Answer-quality checks identified a "
            "possible problem. Its underlying cause "
            "requires further investigation."
        ),
        "citation_failure": (
            "Citation checks identified references "
            "that are not present in the retrieved evidence."
        ),
    }

    if detected:

        result["explanation"] = explanations[
            detected[0]
        ]

        if len(detected) > 1:

            result["explanation"] += (
                " Additional failure categories "
                "were also detected."
            )

    if citation_problem:

        result["signals"].append(
            "One or more citation IDs are invalid."
        )

        result["recommendations"].append(
            "Validate citation IDs against retrieved "
            "context IDs before returning answers."
        )

    if (
        "missing_relevant_contexts" in finding_codes
        and base["retrieval_status"] != "poor"
    ):

        result["signals"].append(
            "Some labeled relevant contexts are missing "
            "despite recall meeting the configured threshold."
        )

        result["recommendations"].append(
            "Investigate missing relevant documents "
            "and improve retrieval coverage."
        )

    result["signals"] = list(dict.fromkeys(
        result["signals"]
    ))

    result["recommendations"] = list(dict.fromkeys(
        result["recommendations"]
    ))

    return result


def diagnose_external_trace(trace, metrics: dict) -> dict:

    reliability = metrics.get(
        "faithfulness_reliability"
    )

    details = metrics.get(
        "faithfulness_details"
    ) or {}

    faithfulness_score = metrics.get(
        "faithfulness_score"
    )

    if reliability is not None:

        usable = (
            reliability.get(
                "usable_for_diagnosis"
            ) is True
            and reliability.get(
                "requires_review"
            ) is not True
        )

        if usable:

            faithfulness_score = reliability.get(
                "diagnostic_score"
            )

        else:

            faithfulness_score = None
            details = {}

    contexts = trace.retrieved_contexts
    relevant_ids = trace.relevant_context_ids
    citation_ids = trace.citation_ids

    retrieved_ids = (
        [context["id"] for context in contexts]
        if contexts is not None
        else None
    )

    missing_ids = (
        sorted(set(relevant_ids) - set(retrieved_ids))
        if retrieved_ids is not None and relevant_ids
        else []
    )
    required_count = (
        len(set(relevant_ids))
        if relevant_ids is not None
        else None
    )
    retrieved_relevant_count = (
        len(set(relevant_ids) & set(retrieved_ids))
        if retrieved_ids is not None and relevant_ids is not None
        else None
    )
    unanswerable = bool(
        relevant_ids is not None and len(relevant_ids) == 0
    )

    abstention_info = (
        details.get("abstention_analysis")
        or assess_abstention(
            question=getattr(trace, "question", "") or "",
            answer=getattr(trace, "generated_answer", "") or "",
            retrieved_contexts=contexts,
            relevant_context_ids=relevant_ids,
        )
    )

    base = diagnose_rag_failure(
        recall_at_k=metrics.get("recall_at_k"),
        reciprocal_rank=metrics.get("reciprocal_rank"),
        semantic_similarity=metrics.get(
            "semantic_similarity"
        ),
        faithfulness_score=faithfulness_score,
        contradicted_claims=details.get(
            "contradicted_claims", 0
        ),
        unverifiable_claims=details.get(
            "unverifiable_claims", 0
        ),
        required_relevant_count=required_count,
        retrieved_relevant_count=retrieved_relevant_count,
        missing_relevant_ids=missing_ids,
        unanswerable=unanswerable,
        citation_validity=metrics.get("citation_validity"),
        abstention_status=abstention_info.get("classification"),
    )

    findings = []

    if retrieved_ids is not None and relevant_ids:

        if missing_ids:

            findings.append({
                "category": "retrieval",
                "code": "missing_relevant_contexts",
                "severity": "high",
                "evidence": {
                    "missing_context_ids": missing_ids,
                },
                "explanation": (
                    "Some labeled relevant contexts were "
                    "not included in the retrieved results."
                ),
                "recommendation": (
                    "Investigate retrieval coverage, "
                    "chunking, indexing, and query formulation."
                ),
            })

    if retrieved_ids is not None and citation_ids:

        invalid_ids = [
            citation_id
            for citation_id in citation_ids
            if citation_id not in set(retrieved_ids)
        ]

        if invalid_ids:

            findings.append({
                "category": "citation",
                "code": "invalid_citations",
                "severity": "high",
                "evidence": {
                    "invalid_citation_ids": invalid_ids,
                },
                "explanation": (
                    "The generated answer cites contexts "
                    "that are absent from its retrieved evidence."
                ),
                "recommendation": (
                    "Check citation generation and ensure "
                    "citations reference retrieved context IDs."
                ),
            })

    if (
        metrics.get("exact_match") == 0.0
        and trace.reference_answer is not None
    ):

        findings.append({
            "category": "answer",
            "code": "reference_answer_mismatch",
            "severity": "info",
            "evidence": {
                "generated_answer": trace.generated_answer,
                "reference_answer": trace.reference_answer,
            },
            "explanation": (
                "The generated answer does not exactly "
                "match the normalized reference answer. "
                "This alone does not establish incorrectness."
            ),
            "recommendation": (
                "Review semantic similarity and compare "
                "the answer against the reference."
            ),
        })

    if base.get("answer_status") == "review_recommended":

        findings.append({
            "category": "answer",
            "code": "semantic_similarity_warning",
            "severity": "info",
            "evidence": {
                "semantic_similarity": metrics.get(
                    "semantic_similarity"
                ),
                "threshold": base["thresholds"][
                    "semantic_similarity"
                ],
                "faithfulness_score": faithfulness_score,
            },
            "explanation": (
                "Semantic similarity is below the configured "
                "threshold, but grounding checks did not fail. "
                "This may reflect a valid concise or paraphrased answer."
            ),
            "recommendation": (
                "Review the generated answer against the "
                "reference answer rather than treating low "
                "similarity alone as a generation failure."
            ),
        })

    if abstention_info.get("classification") == "inappropriate_full_abstention":
        findings.append({
            "category": "answer",
            "code": "inappropriate_abstention",
            "severity": "high",
            "evidence": {
                "generated_answer": getattr(trace, "generated_answer", ""),
                "abstention_sentences": abstention_info.get(
                    "abstention_sentences", []
                ),
            },
            "explanation": (
                "The generated answer abstained even though "
                "relevant evidence appears to be present in the "
                "retrieved contexts."
            ),
            "recommendation": (
                "Review answer generation prompts so available "
                "retrieved evidence is not ignored."
            ),
        })
    elif (
        abstention_info.get("is_full_abstention")
        and retrieved_relevant_count
        and retrieved_relevant_count > 0
        and missing_ids
    ):
        findings.append({
            "category": "answer",
            "code": "incomplete_partial_response",
            "severity": "medium",
            "evidence": {
                "retrieved_relevant_count": retrieved_relevant_count,
                "missing_context_ids": missing_ids,
                "abstention_sentences": abstention_info.get(
                    "abstention_sentences", []
                ),
            },
            "explanation": (
                "The answer appropriately acknowledged missing "
                "evidence, but omitted information available in "
                "other retrieved relevant contexts."
            ),
            "recommendation": (
                "Ensure the generator answers the supported part "
                "of multi-part questions while abstaining only on "
                "the missing part."
            ),
        })

    for claim in details.get("claims", []):

        verdict = claim.get("verdict")

        if verdict not in (
            "contradicted",
            "not_enough_information",
        ):

            continue

        findings.append({
            "category": "grounding",
            "code": (
                "contradicted_claim"
                if verdict == "contradicted"
                else "unsupported_claim"
            ),
            "severity": (
                "high"
                if verdict == "contradicted"
                else "medium"
            ),
            "evidence": {
                "claim": claim.get("claim"),
                "judge_verdict": verdict,
                "judge_reason": claim.get("reason"),
            },
            "explanation": (
                "The AI judge classified this claim "
                "against the supplied retrieved evidence."
            ),
            "recommendation": (
                "Inspect the claim and its source passages. "
                "Review grounding instructions and retrieval "
                "coverage before changing the RAG pipeline."
            ),
        })

    counts = Counter(
        finding["category"] for finding in findings
    )

    classification = classify_external_failures(
        base=base,
        findings=findings,
        metrics=metrics,
    )

    diagnosis = {
        **classification,
        "findings": findings,
        "finding_count": len(findings),
        "finding_counts_by_category": dict(counts),
        "diagnosis_method": (
            "rule_based_with_optional_ai_judge_evidence"
        ),
    }

    if reliability is not None:

        diagnosis["faithfulness_reliability_status"] = (
            reliability.get("status")
        )

        diagnosis["faithfulness_used_for_diagnosis"] = (
            usable
        )

        diagnosis["requires_evaluator_review"] = (
            reliability.get("requires_review") is True
        )

        if diagnosis["requires_evaluator_review"]:

            diagnosis["signals"] = [
                signal
                for signal in diagnosis["signals"]
                if signal != "Faithfulness was not evaluated."
            ]

            diagnosis["signals"].append(
                "Faithfulness evidence requires evaluator "
                "review and was excluded from automated "
                "failure conclusions."
            )

            diagnosis["recommendations"].append(
                "Investigate evaluator integrity before "
                "relying on faithfulness scores or "
                "claim-level findings."
            )

    return diagnosis


def summarize_external_diagnoses(
    diagnoses: list[dict],
) -> dict:

    category_counts = Counter()
    severity_counts = Counter()
    failure_types = Counter()
    detected_failure_types = Counter()

    multi_failure_trace_count = 0

    for diagnosis in diagnoses:

        failure_types[
            diagnosis["failure_type"]
        ] += 1

        detected = set(
            diagnosis.get(
                "detected_failure_types", []
            )
        )

        detected_failure_types.update(
            detected
        )

        if len(detected) > 1:

            multi_failure_trace_count += 1

        for finding in diagnosis["findings"]:

            category_counts[
                finding["category"]
            ] += 1

            severity_counts[
                finding["severity"]
            ] += 1

    return {
        "trace_count": len(diagnoses),
        "total_findings": sum(
            category_counts.values()
        ),
        "findings_by_category": dict(
            category_counts
        ),
        "findings_by_severity": dict(
            severity_counts
        ),
        "failure_types": dict(
            failure_types
        ),
        "detected_failure_types": dict(
            detected_failure_types
        ),
        "multi_failure_trace_count": (
            multi_failure_trace_count
        ),
    }
