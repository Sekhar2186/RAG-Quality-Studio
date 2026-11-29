from copy import deepcopy

import pytest

from app.services.faithfulness_reliability_service import (
    assess_faithfulness_reliability,
)


def evaluated_score(score=0.8):
    return {
        "faithfulness_score": score,
        "faithfulness_details": {
            "total_claims": 5,
            "numerical_audit": {
                "status": "no_discrepancy_detected",
                "requires_review": False,
            },
        },
        "evaluation_errors": [],
    }


def test_not_requested():
    result = assess_faithfulness_reliability({}, False)

    assert result["status"] == "not_evaluated"
    assert result["diagnostic_score"] is None
    assert result["usable_for_diagnosis"] is False


@pytest.mark.parametrize(
    "reason",
    [
        "Generated answer is empty",
        "Retrieved evidence is unavailable",
    ],
)
def test_missing_evidence(reason):
    result = assess_faithfulness_reliability(
        {
            "evaluation_errors": [
                {
                    "metric": "faithfulness_score",
                    "reason": reason,
                }
            ]
        },
        True,
    )

    assert result["status"] == "insufficient_evidence"
    assert result["diagnostic_score"] is None


def test_evaluator_failure():
    result = assess_faithfulness_reliability(
        {
            "evaluation_errors": [
                {
                    "metric": "faithfulness_score",
                    "reason": "Ollama unavailable",
                }
            ]
        },
        True,
    )

    assert result["status"] == "evaluation_failed"
    assert result["requires_review"] is True
    assert result["diagnostic_score"] is None


@pytest.mark.parametrize("score", [0.0, 0.5, 1.0])
def test_numerical_warning_blocks_score(score):
    evaluated = evaluated_score(score)

    evaluated["faithfulness_details"]["numerical_audit"] = {
        "status": "numerical_discrepancy",
        "requires_review": True,
    }

    result = assess_faithfulness_reliability(
        evaluated,
        True,
    )

    assert result["status"] == "requires_review"
    assert result["raw_score"] == score
    assert result["diagnostic_score"] is None
    assert result["usable_for_diagnosis"] is False


def test_no_factual_claims():
    result = assess_faithfulness_reliability(
        {
            "faithfulness_score": None,
            "faithfulness_details": {
                "total_claims": 0,
            },
        },
        True,
    )

    assert result["status"] == "not_applicable"
    assert result["diagnostic_score"] is None


def test_missing_score():
    result = assess_faithfulness_reliability({}, True)

    assert result["status"] == "insufficient_evidence"


@pytest.mark.parametrize("score", [0.0, 0.5, 1.0])
def test_provisional_scores(score):
    result = assess_faithfulness_reliability(
        evaluated_score(score),
        True,
    )

    assert result["status"] == "provisional"
    assert result["raw_score"] == score
    assert result["diagnostic_score"] == score
    assert result["usable_for_diagnosis"] is True


@pytest.mark.parametrize(
    "score",
    [-0.1, 1.1, True, "0.8", float("nan"), float("inf")],
)
def test_invalid_scores(score):
    result = assess_faithfulness_reliability(
        evaluated_score(score),
        True,
    )

    assert result["status"] == "requires_review"
    assert result["diagnostic_score"] is None


def test_missing_claim_details():
    result = assess_faithfulness_reliability(
        {"faithfulness_score": 1.0},
        True,
    )

    assert result["status"] == "requires_review"


def test_missing_numerical_audit():
    evaluated = evaluated_score()

    del evaluated["faithfulness_details"]["numerical_audit"]

    result = assess_faithfulness_reliability(
        evaluated,
        True,
    )

    assert result["status"] == "requires_review"
    assert result["diagnostic_score"] is None


def test_no_numbers_detected():
    evaluated = evaluated_score()

    evaluated["faithfulness_details"]["numerical_audit"] = {
        "status": "not_applicable",
        "requires_review": False,
    }

    result = assess_faithfulness_reliability(
        evaluated,
        True,
    )

    assert result["status"] == "provisional"


def test_unrelated_evaluation_error():
    evaluated = evaluated_score()

    evaluated["evaluation_errors"] = [
        {
            "metric": "semantic_similarity",
            "reason": "Embedding evaluation failed",
        }
    ]

    result = assess_faithfulness_reliability(
        evaluated,
        True,
    )

    assert result["status"] == "provisional"


def test_inconsistent_claim_count():
    evaluated = evaluated_score()

    evaluated["faithfulness_details"]["total_claims"] = 0

    result = assess_faithfulness_reliability(
        evaluated,
        True,
    )

    assert result["status"] == "requires_review"


def test_input_not_modified():
    evaluated = evaluated_score()

    original = deepcopy(evaluated)

    assess_faithfulness_reliability(evaluated, True)

    assert evaluated == original
