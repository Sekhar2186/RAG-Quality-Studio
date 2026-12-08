from types import SimpleNamespace

from app.services.abstention_service import (
    assess_abstention,
    is_abstention_sentence,
    is_full_abstention_answer,
)
from app.services.diagnosis_service import diagnose_rag_failure
from app.services.external_diagnosis_service import diagnose_external_trace
from app.services.extraction_integrity_service import assess_extraction_integrity
from app.services.faithfulness_service import evaluate_contextual_faithfulness
from app.services.metric_comparison_service import (
    assess_configuration_compatibility,
)


def make_trace(**overrides):
    data = {
        "question": "What is the minimum attendance requirement?",
        "generated_answer": "Minimum attendance is 75%.",
        "reference_answer": "Students must maintain at least 75% attendance.",
        "retrieved_contexts": [
            {
                "id": "attendance_policy",
                "text": "Students must maintain a minimum attendance of 75%.",
            }
        ],
        "relevant_context_ids": ["attendance_policy"],
        "citation_ids": ["attendance_policy"],
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def make_metrics(**overrides):
    data = {
        "recall_at_k": 1.0,
        "reciprocal_rank": 1.0,
        "semantic_similarity": 0.9,
        "faithfulness_score": 1.0,
        "exact_match": 0.0,
        "citation_validity": 1.0,
        "faithfulness_details": None,
    }
    data.update(overrides)
    return data


# ------------------------------------------------------------------
# Phase 18.2: Retrieval diagnosis consistency
# ------------------------------------------------------------------


def test_full_relevant_context_coverage():
    result = diagnose_external_trace(make_trace(), make_metrics())
    assert result["retrieval_status"] == "adequate"
    assert result["retrieval_coverage_status"] == "complete_retrieval"
    assert result["retrieval_assessment"]["threshold_passed"] is True
    assert result["retrieval_assessment"]["missing_relevant_ids"] == []
    assert result["failure_type"] == "no_detected_failure"


def test_partial_relevant_context_coverage_trace43_pattern():
    trace = make_trace(
        question=(
            "What is the minimum attendance requirement and what documents "
            "must students carry to the examination centre?"
        ),
        generated_answer=(
            "The minimum attendance requirement is not specified in the evidence provided."
        ),
        retrieved_contexts=[
            {
                "id": "exam_policy",
                "text": "Students must carry their college ID card and hall ticket.",
            }
        ],
        relevant_context_ids=["attendance_policy", "exam_policy"],
        citation_ids=["exam_policy"],
    )
    metrics = make_metrics(
        recall_at_k=0.5,
        faithfulness_score=None,
        semantic_similarity=0.45,
    )
    result = diagnose_external_trace(trace, metrics)

    assert result["retrieval_status"] == "partial"
    assert result["retrieval_coverage_status"] == "partial_retrieval"
    assert result["retrieval_assessment"]["required_relevant_count"] == 2
    assert result["retrieval_assessment"]["retrieved_relevant_count"] == 1
    assert result["retrieval_assessment"]["missing_relevant_ids"] == ["attendance_policy"]
    assert result["retrieval_assessment"]["threshold_passed"] is True
    assert result["failure_type"] == "retrieval_failure"


def test_zero_relevant_context_coverage():
    trace = make_trace(
        retrieved_contexts=[{"id": "other_doc", "text": "Unrelated text."}],
        relevant_context_ids=["attendance_policy"],
        citation_ids=["other_doc"],
    )
    result = diagnose_external_trace(trace, make_metrics(recall_at_k=0.0))
    assert result["retrieval_status"] == "poor"
    assert result["retrieval_coverage_status"] == "retrieval_failure"
    assert result["failure_type"] == "retrieval_failure"


def test_missing_relevance_labels_vs_intentionally_empty():
    missing_labels = diagnose_external_trace(
        make_trace(relevant_context_ids=None),
        make_metrics(recall_at_k=None, reciprocal_rank=None),
    )
    assert missing_labels["retrieval_status"] == "unknown"
    assert missing_labels["retrieval_coverage_status"] == "unknown"

    empty_labels = diagnose_external_trace(
        make_trace(relevant_context_ids=[]),
        make_metrics(recall_at_k=None, reciprocal_rank=None),
    )
    assert empty_labels["retrieval_status"] == "not_applicable"
    assert empty_labels["retrieval_coverage_status"] == "not_applicable"


def test_duplicate_retrieved_context_ids_handled_cleanly():
    trace = make_trace(
        retrieved_contexts=[
            {"id": "attendance_policy", "text": "75% attendance."},
            {"id": "attendance_policy", "text": "75% attendance."},
        ],
        relevant_context_ids=["attendance_policy", "exam_policy"],
    )
    result = diagnose_external_trace(trace, make_metrics(recall_at_k=0.5))
    assert result["retrieval_assessment"]["retrieved_relevant_count"] == 1
    assert result["retrieval_assessment"]["missing_relevant_ids"] == ["exam_policy"]


# ------------------------------------------------------------------
# Phase 18.3: Reduce false-positive generation failure diagnoses
# ------------------------------------------------------------------


def test_trace39_correct_short_numerical_answer_not_generation_failure():
    trace = make_trace(
        question="How many credits are required for undergraduate graduation?",
        generated_answer="The number of credits required is 160.",
        reference_answer=(
            "Undergraduate students must successfully complete 160 credits "
            "to qualify for graduation."
        ),
        retrieved_contexts=[
            {
                "id": "graduation_policy",
                "text": "Undergraduate students must complete 160 credits.",
            }
        ],
        relevant_context_ids=["graduation_policy"],
        citation_ids=["graduation_policy"],
    )
    metrics = make_metrics(
        recall_at_k=1.0,
        citation_validity=1.0,
        faithfulness_score=1.0,
        semantic_similarity=0.7352,
        exact_match=0.0,
        faithfulness_details={
            "supported_claims": 1,
            "contradicted_claims": 0,
            "unverifiable_claims": 0,
            "total_claims": 1,
            "claims": [
                {
                    "claim": "160 credits are required for undergraduate graduation.",
                    "verdict": "supported",
                    "reason": "Supported by graduation_policy.",
                }
            ],
        },
    )
    result = diagnose_external_trace(trace, metrics)
    assert result["failure_type"] == "no_detected_failure"
    assert result["answer_status"] == "review_recommended"
    assert any(
        f["code"] == "semantic_similarity_warning" for f in result["findings"]
    )


def test_contradicted_or_unsupported_claim_still_fails_generation():
    result = diagnose_rag_failure(
        recall_at_k=1.0,
        reciprocal_rank=1.0,
        semantic_similarity=0.88,
        faithfulness_score=0.0,
        contradicted_claims=1,
    )
    assert result["failure_type"] == "generation_failure"
    assert result["answer_status"] == "poor"


# ------------------------------------------------------------------
# Phase 18.4: Abstention, scope preservation, and partial answers
# ------------------------------------------------------------------


def test_abstention_detection_and_scope_preservation():
    answer = "The minimum attendance requirement is not specified in the evidence provided."
    assert is_abstention_sentence(answer) is True
    assert is_full_abstention_answer(answer) is True

    integrity = assess_extraction_integrity(
        "What is the minimum attendance requirement?",
        answer,
        [],
    )
    assert integrity["requires_review"] is False


def test_appropriate_full_abstention_marks_faithfulness_not_applicable():
    result = evaluate_contextual_faithfulness(
        question="What is the fine for returning a library book late?",
        generated_answer="The available policy does not specify a late-return fine.",
        retrieved_contexts=[
            {
                "id": "library_policy",
                "text": "Students may borrow up to 4 books for 14 days.",
            }
        ],
    )
    assert result["total_claims"] == 0
    assert result["faithfulness_score"] is None
    assert result["extraction_method"] == "deterministic_abstention_detection"
    assert result["abstention_analysis"]["classification"] == "appropriate_full_abstention"
    assert result["requires_review"] is False


def test_false_abstention_detected_when_evidence_available():
    trace = make_trace(
        question="What is the minimum attendance requirement?",
        generated_answer="The evidence does not specify the attendance requirement.",
        retrieved_contexts=[
            {
                "id": "attendance_policy",
                "text": "Students must maintain a minimum attendance requirement of 75%.",
            }
        ],
        relevant_context_ids=["attendance_policy"],
        citation_ids=["attendance_policy"],
    )
    result = diagnose_external_trace(
        trace,
        make_metrics(faithfulness_score=None, semantic_similarity=0.3),
    )
    assert any(
        f["code"] == "inappropriate_abstention" for f in result["findings"]
    )
    assert result["failure_type"] == "generation_failure"


def test_partial_abstention_splits_substantive_text():
    analysis = assess_abstention(
        question="What is the attendance requirement and exam ID rule?",
        answer=(
            "Students must carry their ID card. "
            "The minimum attendance requirement is not specified in the evidence provided."
        ),
        retrieved_contexts=[
            {"id": "exam_policy", "text": "Students must carry their ID card."}
        ],
        relevant_context_ids=["attendance_policy", "exam_policy"],
    )
    assert analysis["is_partial_abstention"] is True
    assert analysis["substantive_text"] == "Students must carry their ID card."
    assert len(analysis["abstention_sentences"]) == 1


def test_incompatible_evaluator_versions_blocked_in_comparison():
    base_cfg = {
        "k": 3,
        "include_semantic": True,
        "include_faithfulness": True,
        "metric_implementation_id": "local-metrics:1",
        "semantic_evaluator_id": "local-semantic:1",
        "faithfulness_evaluator_id": "local-faithfulness:1",
        "evaluator_version": "legacy_v1",
    }
    opt_cfg = {
        **base_cfg,
        "evaluator_version": "phase18_v1",
    }
    compat = assess_configuration_compatibility(base_cfg, opt_cfg)
    assert compat["same_evaluator_version"] is False
    assert compat["metric_compatibility"]["faithfulness_score"]["compatible"] is False
    assert (
        "incompatible_evaluator_version"
        in compat["metric_compatibility"]["faithfulness_score"]["reasons"]
    )

