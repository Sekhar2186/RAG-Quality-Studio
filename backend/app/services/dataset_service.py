
import csv
import io
import json

from pydantic import ValidationError

from app.schemas.dataset import EvaluationExampleCreate


MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_EXAMPLES = 1000


def parse_dataset_file(
    filename: str,
    content: bytes,
) -> list[EvaluationExampleCreate]:

    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("File exceeds the 5 MB limit")

    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("File must use UTF-8 encoding")

    extension = filename.lower().rsplit(".", 1)[-1]

    if extension == "json":
        try:
            records = json.loads(decoded)
        except json.JSONDecodeError:
            raise ValueError("Invalid JSON file")

    elif extension == "csv":
        try:
            records = list(
                csv.DictReader(io.StringIO(decoded))
            )
        except csv.Error:
            raise ValueError("Invalid CSV file")

        for record in records:
            for field in (
                "retrieved_contexts",
                "relevant_context_ids",
                "citation_ids",
            ):
                if field in record:
                    try:
                        record[field] = json.loads(record[field])
                    except (json.JSONDecodeError, TypeError):
                        raise ValueError(
                            f"Invalid JSON value in CSV field: {field}"
                        )

    else:
        raise ValueError(
            "Only CSV and JSON files are supported"
        )

    if not isinstance(records, list):
        raise ValueError(
            "Dataset must contain a list of examples"
        )

    if not records:
        raise ValueError("Dataset cannot be empty")

    if len(records) > MAX_EXAMPLES:
        raise ValueError(
            f"Dataset cannot exceed {MAX_EXAMPLES} examples"
        )

    examples = []

    for index, record in enumerate(records, start=1):
        try:
            example = EvaluationExampleCreate.model_validate(
                record
            )
        except ValidationError as error:
            raise ValueError(
                f"Invalid example at row {index}: {error}"
            )

        context_ids = [
            context.id
            for context in example.retrieved_contexts
        ]

        if len(context_ids) != len(set(context_ids)):
            raise ValueError(
                f"Duplicate retrieved context IDs at row {index}"
            )

        if len(example.citation_ids) != len(
            set(example.citation_ids)
        ):
            raise ValueError(
                f"Duplicate citation IDs at row {index}"
            )

        examples.append(example)

    return examples
