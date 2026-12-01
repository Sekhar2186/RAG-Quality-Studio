
import argparse
import csv
import hashlib
import json
import random

from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parent
RESULTS_DIR = ROOT / "results"
ANNOTATIONS_DIR = ROOT / "annotations"

SEED = 2026

VALID_STATUSES = {
    "completed",
    "completed_with_failures",
}


def find_experiment():

    for path in sorted(
        RESULTS_DIR.glob("experiment_*.json"),
        reverse=True
    ):

        data = json.loads(
            path.read_text(encoding="utf-8")
        )

        if (
            data.get("status") in VALID_STATUSES
            and data.get("question_count") == 60
            and len(data.get("records", [])) == 120
        ):

            return path

    raise RuntimeError(
        "No complete 120-execution experiment found."
    )


def write_json(path, data):

    path.write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
            allow_nan=False
        ) + "\n",
        encoding="utf-8"
    )


def prepare_annotations(experiment_path):

    raw = experiment_path.read_bytes()

    experiment = json.loads(raw)

    records = experiment["records"]

    if (
        experiment["status"] not in VALID_STATUSES
        or experiment["question_count"] != 60
        or len(records) != 120
    ):

        raise ValueError(
            "A complete 120-execution experiment "
            "is required."
        )

    expected_pairs = {
        (f"Q{index:03d}", configuration)
        for index in range(1, 61)
        for configuration in (
            "baseline",
            "candidate"
        )
    }

    actual_pairs = {
        (
            record["benchmark_id"],
            record["configuration"]
        )
        for record in records
    }

    if actual_pairs != expected_pairs:

        raise ValueError(
            "Missing or unexpected benchmark pairs."
        )

    record_ids = {
        record["record_id"]
        for record in records
    }

    if len(record_ids) != 120:

        raise ValueError(
            "Duplicate experiment record IDs."
        )

    successful = [
        record
        for record in records
        if record["execution_status"] == "success"
    ]

    failed = [
        record
        for record in records
        if record["execution_status"] == "failed"
    ]

    if len(successful) + len(failed) != 120:

        raise ValueError(
            "Unexpected execution status."
        )

    shuffled = list(successful)

    random.Random(SEED).shuffle(shuffled)

    output_dir = (
        ANNOTATIONS_DIR
        / experiment["experiment_id"]
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    annotation_path = (
        output_dir / "human_annotations.csv"
    )

    mapping_path = (
        output_dir / "annotation_mapping.json"
    )

    failure_path = (
        output_dir / "execution_failures.json"
    )

    summary_path = (
        output_dir / "annotation_summary.json"
    )

    for path in (
        annotation_path,
        mapping_path,
        failure_path,
        summary_path
    ):

        if path.exists():

            raise FileExistsError(
                f"Refusing to overwrite {path}"
            )

    fields = [
        "annotation_id",
        "question",
        "reference_answer",
        "retrieved_evidence",
        "generated_answer",
        "citation_ids",
        "reference_verified",
        "correctness",
        "completeness",
        "faithfulness",
        "abstention",
        "annotator_id",
        "notes",
    ]

    experiment_hash = hashlib.sha256(
        raw
    ).hexdigest()

    mapping = {
        "experiment_id": experiment["experiment_id"],
        "experiment_file": experiment_path.name,
        "experiment_sha256": experiment_hash,
        "random_seed": SEED,
        "annotations": {},
    }

    with annotation_path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields
        )

        writer.writeheader()

        for index, record in enumerate(
            shuffled,
            start=1
        ):

            annotation_id = f"A{index:03d}"

            evidence = "\n\n".join(
                f"[{context['id']}]\n"
                f"{context['text']}"
                for context in record[
                    "retrieved_contexts"
                ]
            )

            writer.writerow({
                "annotation_id": annotation_id,
                "question": record["question"],
                "reference_answer": (
                    record["reference_answer"]
                ),
                "retrieved_evidence": evidence,
                "generated_answer": (
                    record["generated_answer"]
                ),
                "citation_ids": ", ".join(
                    record["citation_ids"]
                ),
                "reference_verified": "",
                "correctness": "",
                "completeness": "",
                "faithfulness": "",
                "abstention": "",
                "annotator_id": "",
                "notes": "",
            })

            mapping["annotations"][
                annotation_id
            ] = {
                "record_id": record["record_id"],
                "benchmark_id": (
                    record["benchmark_id"]
                ),
                "configuration": (
                    record["configuration"]
                ),
                "split": record["split"],
                "category": record["category"],
                "answerable": record["answerable"],
            }

    write_json(
        mapping_path,
        mapping
    )

    write_json(
        failure_path,
        {
            "experiment_id": experiment[
                "experiment_id"
            ],
            "experiment_sha256": experiment_hash,
            "failure_count": len(failed),
            "error_distribution": dict(
                Counter(
                    record["error_code"]
                    for record in failed
                )
            ),
            "records": failed,
        }
    )

    summary = {
        "experiment_id": experiment[
            "experiment_id"
        ],
        "experiment_sha256": experiment_hash,
        "total_executions": len(records),
        "successful_executions": len(successful),
        "failed_executions": len(failed),
        "execution_success_rate": (
            len(successful) / len(records)
        ),
        "annotation_eligible": len(successful),
        "human_annotations_completed": 0,
        "human_annotation_status": "pending",
        "successful_by_configuration": dict(
            Counter(
                record["configuration"]
                for record in successful
            )
        ),
        "failed_by_configuration": dict(
            Counter(
                record["configuration"]
                for record in failed
            )
        ),
        "annotation_eligible_by_split": dict(
            Counter(
                record["split"]
                for record in successful
            )
        ),
        "limitations": [
            "Rejected responses are preserved "
            "as execution failures.",
            "Rejected responses are not assigned "
            "fabricated human answer labels.",
            "Human answer-quality metrics are "
            "conditional on successful execution.",
            "Configuration names are hidden, "
            "but context counts remain visible.",
        ],
    }

    write_json(
        summary_path,
        summary
    )

    print("=" * 65)
    print("HUMAN ANNOTATION PREPARATION")
    print("=" * 65)

    print(
        json.dumps(
            summary,
            indent=2
        )
    )

    print("\nWorksheet:", annotation_path)
    print("Private mapping:", mapping_path)
    print("Preserved failures:", failure_path)
    print("Summary:", summary_path)

    print("\nAnnotation preparation: PASSED")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--experiment",
        type=Path,
        default=None
    )

    arguments = parser.parse_args()

    experiment_path = (
        arguments.experiment
        if arguments.experiment
        else find_experiment()
    )

    prepare_annotations(experiment_path)
