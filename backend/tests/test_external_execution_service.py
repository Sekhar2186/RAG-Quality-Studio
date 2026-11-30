
import pytest

from app.services.external_execution_service import (
    determine_execution_status,
    ExecutionValidationError,
)

from app.schemas.external_execution import (
    ExternalExecutionCreate,
)

from pydantic import ValidationError


@pytest.mark.parametrize(
    "total,successful,failed,expected",
    [
        (1, 1, 0, "completed"),
        (10, 10, 0, "completed"),
        (100, 100, 0, "completed"),
        (10, 8, 2, "partially_completed"),
        (10, 1, 9, "partially_completed"),
        (10, 9, 1, "partially_completed"),
        (1, 0, 1, "failed"),
        (10, 0, 10, "failed"),
        (100, 0, 100, "failed"),
        (0, 0, 0, "failed"),
    ],
)
def test_execution_status(
    total,
    successful,
    failed,
    expected,
):

    assert determine_execution_status(
        total,
        successful,
        failed,
    ) == expected


@pytest.mark.parametrize(
    "total,successful,failed",
    [
        (10, 5, 4),
        (10, 6, 5),
        (-1, 0, 0),
        (10, -1, 11),
        (10, 11, -1),
    ],
)
def test_invalid_execution_counts(
    total,
    successful,
    failed,
):

    with pytest.raises(ValueError):

        determine_execution_status(
            total,
            successful,
            failed,
        )


@pytest.mark.parametrize(
    "source_name",
    ["", " ", "\n", "\t", "a" * 151],
)
def test_invalid_source_name(source_name):

    with pytest.raises(ValidationError):

        ExternalExecutionCreate(
            connection_id=1,
            dataset_id=1,
            source_name=source_name,
        )


@pytest.mark.parametrize(
    "max_questions",
    [0, -1, 101, 1000],
)
def test_invalid_max_questions(max_questions):

    with pytest.raises(ValidationError):

        ExternalExecutionCreate(
            connection_id=1,
            dataset_id=1,
            source_name="Benchmark",
            max_questions=max_questions,
        )


def test_source_name_normalization():

    request = ExternalExecutionCreate(
        connection_id=1,
        dataset_id=1,
        source_name="  Benchmark  ",
    )

    assert request.source_name == "Benchmark"


def test_execution_default_limit():

    request = ExternalExecutionCreate(
        connection_id=1,
        dataset_id=1,
        source_name="Benchmark",
    )

    assert request.max_questions == 10


def test_execution_validation_error():

    error = ExecutionValidationError(
        "Dataset not found",
        status_code=404,
    )

    assert str(error) == "Dataset not found"
    assert error.status_code == 404
