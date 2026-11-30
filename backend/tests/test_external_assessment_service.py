
from types import SimpleNamespace

import pytest

from pydantic import ValidationError

from app.schemas.external_assessment import (
    ExternalAssessmentCreate,
    ExternalAssessmentOptions,
)

from app.services.external_assessment_service import (
    calculate_execution_coverage,
    is_complete_execution,
    collect_assessment_warnings,
)


@pytest.mark.parametrize(
    "total,successful,expected",
    [
        (10, 10, 1.0),
        (10, 5, 0.5),
        (10, 0, 0.0),
        (0, 0, 0.0),
        (4, 3, 0.75),
        (1, 1, 1.0),
    ],
)
def test_execution_coverage(
    total,
    successful,
    expected,
):

    assert calculate_execution_coverage(
        total,
        successful,
    ) == expected


def make_execution(**overrides):

    data = {
        "status": "completed",
        "total_count": 3,
        "completed_count": 3,
        "successful_count": 3,
        "failed_count": 0,
        "configuration_snapshot": {
            "benchmark_examples": [
                {
                    "relevant_context_ids": ["doc-1"]
                }
            ]
        },
    }

    data.update(overrides)

    return SimpleNamespace(**data)


def test_complete_execution():

    assert is_complete_execution(
        make_execution()
    ) is True


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": "pending"},
        {"status": "running"},
        {"status": "failed"},
        {"status": "partially_completed"},
        {"total_count": 0},
        {"completed_count": 2},
        {"successful_count": 2},
        {"failed_count": 1},
    ],
)
def test_incomplete_execution(overrides):

    assert is_complete_execution(
        make_execution(**overrides)
    ) is False


def test_default_evaluation_options():

    options = ExternalAssessmentOptions()

    assert options.k == 3

    assert options.include_semantic is False

    assert options.include_faithfulness is False

    assert options.include_diagnosis is True

    assert options.include_advice is True


@pytest.mark.parametrize(
    "k",
    [
        0,
        -1,
        101,
        1000,
    ],
)
def test_invalid_top_k(k):

    with pytest.raises(ValidationError):

        ExternalAssessmentOptions(k=k)


@pytest.mark.parametrize(
    "field",
    [
        "include_semantic",
        "include_faithfulness",
        "include_diagnosis",
        "include_advice",
    ],
)
def test_invalid_boolean(field):

    with pytest.raises(ValidationError):

        ExternalAssessmentOptions(
            **{field: "invalid"}
        )


def test_unknown_evaluation_option():

    with pytest.raises(ValidationError):

        ExternalAssessmentOptions(
            unknown_option=True
        )


def test_assessment_request_defaults():

    request = ExternalAssessmentCreate(
        connection_id=1,
        dataset_id=1,
        source_name="Assessment",
    )

    assert request.max_questions == 10

    assert request.evaluation.k == 3


def test_assessment_source_name_normalization():

    request = ExternalAssessmentCreate(
        connection_id=1,
        dataset_id=1,
        source_name="  Assessment  ",
    )

    assert request.source_name == "Assessment"


def test_assessment_blank_source_name():

    with pytest.raises(ValidationError):

        ExternalAssessmentCreate(
            connection_id=1,
            dataset_id=1,
            source_name=" ",
        )


def test_no_relevance_warning():

    execution = make_execution()

    assert collect_assessment_warnings(
        execution
    ) == []


def test_empty_relevance_warning():

    execution = make_execution(
        configuration_snapshot={
            "benchmark_examples": [
                {"relevant_context_ids": []}
            ]
        }
    )

    warnings = collect_assessment_warnings(
        execution
    )

    assert len(warnings) == 1

    assert "1 benchmark example" in warnings[0]


def test_missing_relevance_warning():

    execution = make_execution(
        configuration_snapshot={
            "benchmark_examples": [
                {},
                {"relevant_context_ids": None},
                {"relevant_context_ids": ["doc-1"]},
            ]
        }
    )

    warnings = collect_assessment_warnings(
        execution
    )

    assert len(warnings) == 1

    assert "2 benchmark example" in warnings[0]
