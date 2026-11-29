
import csv
import io
import json

from pydantic import ValidationError

from app.schemas.external_rag import (
    ExternalRAGTraceImport,
)

MAX_EXTERNAL_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_EXTERNAL_TRACES = 1000

JSON_CSV_FIELDS = (
    "retrieved_contexts",
    "citation_ids",
    "relevant_context_ids",
    "metadata",
)


def parse_external_rag_file(
    filename: str,
    content: bytes,
) -> ExternalRAGTraceImport:
    if len(content) > MAX_EXTERNAL_UPLOAD_BYTES:
        raise ValueError("File exceeds the 5 MB limit")

    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(
            "File must use UTF-8 encoding"
        ) from error

    extension = filename.lower().rsplit(".", 1)[-1]

    if extension == "json":
        try:
            payload = json.loads(decoded)
        except json.JSONDecodeError as error:
            raise ValueError(
                "Invalid JSON file"
            ) from error

        if not isinstance(payload, dict):
            raise ValueError(
                "External JSON must contain an object "
                "with source_name and traces"
            )

    elif extension == "csv":
        try:
            reader = csv.DictReader(
                io.StringIO(decoded),
                strict=True,
            )

            if not reader.fieldnames:
                raise ValueError(
                    "CSV must contain a header row"
                )

            if len(reader.fieldnames) != len(
                set(reader.fieldnames)
            ):
                raise ValueError(
                    "CSV contains duplicate column names"
                )

            records = []

            for row_number, record in enumerate(
                reader,
                start=2,
            ):
                if len(records) >= MAX_EXTERNAL_TRACES:
                    raise ValueError(
                        f"File cannot exceed "
                        f"{MAX_EXTERNAL_TRACES} traces"
                    )

                if None in record:
                    raise ValueError(
                        f"Invalid CSV row {row_number}"
                    )

                parsed = {}

                for key, value in record.items():
                    if value is None:
                        continue

                    if key in JSON_CSV_FIELDS:
                        if value.strip() == "":
                            parsed[key] = None
                        else:
                            try:
                                parsed[key] = json.loads(value)
                            except json.JSONDecodeError as error:
                                raise ValueError(
                                    f"Invalid JSON in CSV field "
                                    f"{key} at row {row_number}"
                                ) from error

                    elif key == "generation_time_seconds":
                        if value.strip():
                            parsed[key] = value

                    elif key == "reference_answer":
                        if value != "":
                            parsed[key] = value

                    elif key in ("question", "generated_answer"):
                        parsed[key] = value

                    elif value.strip():
                        parsed[key] = value

                records.append(parsed)

        except csv.Error as error:
            raise ValueError(
                "Invalid CSV file"
            ) from error

        payload = {
            "source_name": filename.rsplit(".", 1)[0],
            "traces": records,
        }

    else:
        raise ValueError(
            "Only CSV and JSON files are supported"
        )

    traces = payload.get("traces")

    if not isinstance(traces, list):
        raise ValueError(
            "External RAG data must contain a traces list"
        )

    if not traces:
        raise ValueError(
            "External RAG traces cannot be empty"
        )

    if len(traces) > MAX_EXTERNAL_TRACES:
        raise ValueError(
            f"File cannot exceed {MAX_EXTERNAL_TRACES} traces"
        )

    try:
        return ExternalRAGTraceImport.model_validate(
            payload
        )
    except ValidationError as error:
        raise ValueError(
            f"Invalid external RAG data: {error}"
        ) from error
