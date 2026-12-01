
import argparse
import csv
import hashlib
import json
import math
import os
import statistics
import sys

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parent
BACKEND_ROOT = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_ROOT))

from app.schemas.external_rag import ExternalRAGTrace

from app.services.external_evaluation_service import (
    evaluate_external_trace,
    summarize_external_results,
    summarize_faithfulness_reliability,
    METRIC_NAMES,
)

from app.services.vector_service import MODEL_NAME


DEFAULT_EXPERIMENT = (
    ROOT / "results"
    / "experiment_20261201_053504_457603.json"
)

OUTPUT_ROOT = ROOT / "analysis"

CONFIGURATIONS = (
    "baseline",
    "candidate",
)

EVALUATION_K = 3

ANALYSIS_VERSION = "1.0"


def sha256_file(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def write_json(path, data):

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary = path.with_suffix(
        path.suffix + ".tmp"
    )

    temporary.write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
            allow_nan=False
        ) + "\n",
        encoding="utf-8"
    )

    temporary.replace(path)


def is_valid_number(value):

    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def mean_or_none(values):

    valid = [
        value
        for value in values
        if is_valid_number(value)
    ]

    return (
        round(statistics.mean(valid), 6)
        if valid
        else None
    )


def load_experiment(path):

    experiment = json.loads(
        path.read_text(encoding="utf-8")
    )

    if experiment["status"] not in (
        "completed",
        "completed_with_failures"
    ):

        raise ValueError(
            "Experiment has not completed."
        )

    records = experiment["records"]

    if (
        experiment["question_count"] != 60
        or len(records) != 120
    ):

        raise ValueError(
            "Expected 60 questions and 120 executions."
        )

    pairs = {
        (
            record["benchmark_id"],
            record["configuration"]
        )
        for record in records
    }

    expected_pairs = {
        (f"Q{index:03d}", configuration)
        for index in range(1, 61)
        for configuration in CONFIGURATIONS
    }

    if pairs != expected_pairs:

        raise ValueError(
            "Invalid benchmark/configuration pairs."
        )

    if len({
        record["record_id"]
        for record in records
    }) != 120:

        raise ValueError(
            "Duplicate experiment record IDs."
        )

    if any(
        record["execution_status"]
        not in ("success", "failed")
        for record in records
    ):

        raise ValueError(
            "Unexpected execution status."
        )

    return experiment


def evaluator_fingerprint():

    digest = hashlib.sha256()

    files = sorted(
        (BACKEND_ROOT / "app" / "services")
        .glob("*.py")
    )

    files.append(
        BACKEND_ROOT
        / "app"
        / "schemas"
        / "external_rag.py"
    )

    for path in files:

        digest.update(
            str(
                path.relative_to(BACKEND_ROOT)
            ).encode("utf-8")
        )

        digest.update(path.read_bytes())

    return digest.hexdigest()


def build_trace(record):

    contexts = []

    for context in record["retrieved_contexts"]:

        contexts.append({
            "id": context["id"],
            "text": context["text"],
            "score": context.get("score"),
            "metadata": {
                "title": context.get("title"),
                "category": context.get("category"),
            },
        })

    validated = ExternalRAGTrace.model_validate({
        "question": record["question"],
        "generated_answer": record["generated_answer"],
        "reference_answer": record["reference_answer"],
        "retrieved_contexts": contexts,
        "citation_ids": record["citation_ids"],
        "relevant_context_ids": (
            record["relevant_context_ids"]
            if record["answerable"]
            else None
        ),
        "generation_time_seconds": (
            record["generation_time_seconds"]
        ),
        "metadata": {
            "record_id": record["record_id"],
            "configuration": record["configuration"],
            "split": record["split"],
        },
    })

    return SimpleNamespace(
        **validated.model_dump(mode="python")
    )


def evaluate_record(record):

    started = perf_counter()

    base = {
        "record_id": record["record_id"],
        "benchmark_id": record["benchmark_id"],
        "configuration": record["configuration"],
        "category": record["category"],
        "split": record["split"],
        "answerable": record["answerable"],
        "execution_status": record["execution_status"],
        "question": record["question"],
        "reference_answer": record["reference_answer"],
    }

    if record["execution_status"] == "failed":

        return {
            **base,
            "evaluation_status": "skipped_execution_failure",
            "error_code": record.get("error_code"),
            "error_message": record.get("error_message"),
            "metrics": None,
            "evaluation_time_seconds": 0.0,
        }

    base.update({
        "generated_answer": record["generated_answer"],
        "generation_status": record["generation_status"],
        "retrieved_contexts": record["retrieved_contexts"],
        "citation_ids": record["citation_ids"],
        "experiment_metrics": record["metrics"],
        "generation_time_seconds": (
            record["generation_time_seconds"]
        ),
        "total_time_seconds": record["total_time_seconds"],
    })

    try:

        trace = build_trace(record)

        evaluated = evaluate_external_trace(
            trace,
            k=EVALUATION_K,
            include_semantic=True,
            include_faithfulness=True,
        )

        metrics = {
            name: evaluated.get(name)
            for name in METRIC_NAMES
        }

        errors = evaluated.get(
            "evaluation_errors",
            []
        )

        reliability = evaluated.get(
            "faithfulness_reliability"
        )

        return {
            **base,
            "evaluation_status": (
                "completed_with_metric_errors"
                if errors
                else "completed"
            ),
            "metrics": metrics,
            "faithfulness_details": evaluated.get(
                "faithfulness_details"
            ),
            "faithfulness_reliability": reliability,
            "evaluation_errors": errors,
            "evaluation_time_seconds": round(
                perf_counter() - started,
                6
            ),
        }

    except Exception as error:

        return {
            **base,
            "evaluation_status": "evaluation_failed",
            "metrics": None,
            "error_type": type(error).__name__,
            "error_message": str(error),
            "evaluation_time_seconds": round(
                perf_counter() - started,
                6
            ),
        }


def summarize_group(records):

    accepted = [
        record
        for record in records
        if record["execution_status"] == "success"
    ]

    evaluated = [
        record
        for record in accepted
        if isinstance(record.get("metrics"), dict)
    ]

    metrics = summarize_external_results([
        record["metrics"]
        for record in evaluated
    ])

    for metric in metrics.values():

        count = metric["evaluated_count"]

        metric["accepted_response_coverage"] = (
            round(count / len(accepted), 4)
            if accepted
            else None
        )

        metric["attempted_execution_coverage"] = (
            round(count / len(records), 4)
            if records
            else None
        )

    reliability = (
        summarize_faithfulness_reliability(evaluated)
    )

    return {
        "attempted": len(records),
        "accepted_responses": len(accepted),
        "rejected_responses": (
            len(records) - len(accepted)
        ),
        "evaluated_responses": len(evaluated),
        "execution_success_rate": (
            round(len(accepted) / len(records), 4)
            if records
            else None
        ),
        "evaluation_status_counts": dict(
            Counter(
                record["evaluation_status"]
                for record in records
            )
        ),
        "metrics": metrics,
        "faithfulness_reliability": reliability,
        "diagnostic_faithfulness_attempted_coverage": (
            round(
                reliability["diagnostic_evaluated_count"]
                / len(records),
                4
            )
            if records
            else None
        ),
        "mean_evaluation_seconds": mean_or_none([
            record["evaluation_time_seconds"]
            for record in accepted
        ]),
    }


def metric_value(record, metric):

    if metric == "diagnostic_faithfulness":

        reliability = (
            record.get("faithfulness_reliability")
            or {}
        )

        if (
            reliability.get("status") == "provisional"
            and reliability.get(
                "usable_for_diagnosis"
            ) is True
            and reliability.get(
                "requires_review"
            ) is False
        ):

            return reliability.get("diagnostic_score")

        return None

    if metric == "total_time_seconds":

        return record.get(metric)

    return (record.get("metrics") or {}).get(metric)


def paired_comparison(records):

    pairs = {}

    for record in records:

        pairs.setdefault(
            record["benchmark_id"],
            {}
        )[record["configuration"]] = record

    output = {}

    metrics = (
        "precision_at_k",
        "recall_at_k",
        "reciprocal_rank",
        "exact_match",
        "semantic_similarity",
        "faithfulness_score",
        "diagnostic_faithfulness",
        "citation_validity",
        "generation_time_seconds",
        "total_time_seconds",
    )

    for metric in metrics:

        baseline_values = []
        candidate_values = []
        differences = []
        matched_ids = []

        for benchmark_id, pair in sorted(pairs.items()):

            baseline = pair.get("baseline")
            candidate = pair.get("candidate")

            if baseline is None or candidate is None:

                continue

            if (
                baseline["execution_status"] != "success"
                or candidate["execution_status"] != "success"
            ):

                continue

            first = metric_value(
                baseline,
                metric
            )

            second = metric_value(
                candidate,
                metric
            )

            if not (
                is_valid_number(first)
                and is_valid_number(second)
            ):

                continue

            baseline_values.append(first)
            candidate_values.append(second)

            differences.append(second - first)

            matched_ids.append(benchmark_id)

        lower_is_better = metric.endswith(
            "_seconds"
        )

        improved = sum(
            difference < -1e-9
            if lower_is_better
            else difference > 1e-9
            for difference in differences
        )

        unchanged = sum(
            abs(difference) <= 1e-9
            for difference in differences
        )

        output[metric] = {
            "matched_question_count": len(differences),
            "total_question_count": len(pairs),
            "baseline_mean": mean_or_none(
                baseline_values
            ),
            "candidate_mean": mean_or_none(
                candidate_values
            ),
            "mean_delta_candidate_minus_baseline": (
                mean_or_none(differences)
            ),
            "improved_questions": improved,
            "unchanged_questions": unchanged,
            "degraded_questions": (
                len(differences)
                - improved
                - unchanged
            ),
            "lower_is_better": lower_is_better,
            "matched_benchmark_ids": matched_ids,
        }

    return output


def build_summary(records, experiment):

    result = {
        "total_executions": len(records),
        "execution_status_counts": dict(
            Counter(
                record["execution_status"]
                for record in records
            )
        ),
        "evaluation_status_counts": dict(
            Counter(
                record["evaluation_status"]
                for record in records
            )
        ),
        "configurations": {},
        "paired_comparison": {
            "overall": paired_comparison(records),
            "by_split": {},
            "by_category": {},
        },
        "original_experiment_summary": (
            experiment["summary"]
        ),
        "human_validation": {
            "status": "pending",
            "human_labels_used": 0,
            "evaluator_agreement": None,
            "threshold_calibration": None,
        },
        "limitations": [
            "Automated scores are not human ground truth.",
            "The benchmark reference review remains pending.",
            "Semantic similarity does not establish correctness.",
            "Faithfulness scores are provisional.",
            "Generator and default judge use the same model family.",
            "Rejected executions are retained separately.",
            "Metric-specific coverage must accompany averages.",
            "The experiment uses one synthetic knowledge base.",
            "Latency measurements are single observations per configuration.",
            "No statistical significance or production readiness is established.",
        ],
    }

    categories = sorted({
        record["category"]
        for record in records
    })

    for configuration in CONFIGURATIONS:

        group = [
            record
            for record in records
            if record["configuration"] == configuration
        ]

        result["configurations"][configuration] = {
            "overall": summarize_group(group),
            "by_category": {},
            "by_split": {},
        }

        for category in categories:

            result["configurations"][configuration][
                "by_category"
            ][category] = summarize_group([
                record
                for record in group
                if record["category"] == category
            ])

        for split in ("calibration", "heldout"):

            result["configurations"][configuration][
                "by_split"
            ][split] = summarize_group([
                record
                for record in group
                if record["split"] == split
            ])

    for split in ("calibration", "heldout"):

        result["paired_comparison"][
            "by_split"
        ][split] = paired_comparison([
            record
            for record in records
            if record["split"] == split
        ])

    for category in categories:

        result["paired_comparison"][
            "by_category"
        ][category] = paired_comparison([
            record
            for record in records
            if record["category"] == category
        ])

    return result


def export_csv(path, records):

    fields = [
        "record_id",
        "benchmark_id",
        "configuration",
        "category",
        "split",
        "answerable",
        "execution_status",
        "evaluation_status",
        "question",
        "reference_answer",
        "generated_answer",
        *METRIC_NAMES,
        "diagnostic_faithfulness",
        "faithfulness_status",
        "requires_review",
        "evaluation_time_seconds",
        "error_code",
        "error_message",
        "evaluation_errors",
    ]

    with path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields,
            extrasaction="ignore"
        )

        writer.writeheader()

        for record in records:

            reliability = (
                record.get("faithfulness_reliability")
                or {}
            )

            row = {
                **record,
                **(record.get("metrics") or {}),
                "diagnostic_faithfulness": metric_value(
                    record,
                    "diagnostic_faithfulness"
                ),
                "faithfulness_status": reliability.get(
                    "status"
                ),
                "requires_review": reliability.get(
                    "requires_review"
                ),
                "evaluation_errors": json.dumps(
                    record.get("evaluation_errors", [])
                ),
            }

            writer.writerow(row)


def display_value(value):

    if value is None:

        return "N/A"

    return f"{value:.4f}"


def export_markdown(path, summary, metadata):

    lines = [
        "# RAG Quality Studio — Scientific Analysis",
        "",
        f"Experiment: {metadata['experiment_id']}",
        "",
        f"Embedding model: {metadata['embedding_model']}",
        "",
        f"Judge model: {metadata['judge_model']}",
        "",
        "## Experimental coverage",
        "",
        f"- Total executions: {summary['total_executions']}",
        "",
    ]

    for status, count in summary[
        "execution_status_counts"
    ].items():

        lines.append(f"- {status}: {count}")

    lines.extend([
        "",
        "## Overall paired comparison",
        "",
        "| Metric | Baseline | Candidate | Delta | Matched |",
        "|---|---:|---:|---:|---:|",
    ])

    for metric, values in summary[
        "paired_comparison"
    ]["overall"].items():

        lines.append(
            f"| {metric} "
            f"| {display_value(values['baseline_mean'])} "
            f"| {display_value(values['candidate_mean'])} "
            f"| {display_value(values['mean_delta_candidate_minus_baseline'])} "
            f"| {values['matched_question_count']} "
            f"/ {values['total_question_count']} |"
        )

    lines.extend([
        "",
        "Delta = candidate minus baseline.",
        "",
        "## Faithfulness reliability",
        "",
        "| Configuration | Raw mean | Diagnostic mean | Diagnostic coverage |",
        "|---|---:|---:|---:|",
    ])

    for configuration in CONFIGURATIONS:

        overall = summary[
            "configurations"
        ][configuration]["overall"]

        reliability = overall[
            "faithfulness_reliability"
        ]

        lines.append(
            f"| {configuration} "
            f"| {display_value(reliability['raw_mean'])} "
            f"| {display_value(reliability['diagnostic_mean'])} "
            f"| {display_value(overall['diagnostic_faithfulness_attempted_coverage'])} |"
        )

    lines.extend([
        "",
        "## Held-out paired comparison",
        "",
        "| Metric | Baseline | Candidate | Matched |",
        "|---|---:|---:|---:|",
    ])

    for metric, values in summary[
        "paired_comparison"
    ]["by_split"]["heldout"].items():

        lines.append(
            f"| {metric} "
            f"| {display_value(values['baseline_mean'])} "
            f"| {display_value(values['candidate_mean'])} "
            f"| {values['matched_question_count']} |"
        )

    lines.extend([
        "",
        "## Human validation",
        "",
        "Pending. No human labels have been used.",
        "",
        "Human-evaluator agreement and threshold calibration "
        "have not been established.",
        "",
        "## Limitations",
        "",
    ])

    lines.extend(
        f"- {limitation}"
        for limitation in summary["limitations"]
    )

    path.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8"
    )


def run_analysis(experiment_path, limit=None):

    experiment = load_experiment(
        experiment_path
    )

    experiment_hash = sha256_file(
        experiment_path
    )

    records = experiment["records"]

    if limit is not None:

        if not 1 <= limit <= len(records):

            raise ValueError("Invalid analysis limit.")

        records = [
            record
            for record in records
            if record["execution_status"] == "success"
        ][:limit]

    suffix = (
        f"_smoke_{limit}"
        if limit is not None
        else ""
    )

    output_dir = (
        OUTPUT_ROOT
        / f"{experiment['experiment_id']}{suffix}"
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    checkpoint_path = (
        output_dir / "evaluated_records.json"
    )

    metadata = {
        "analysis_version": ANALYSIS_VERSION,
        "experiment_id": experiment["experiment_id"],
        "experiment_sha256": experiment_hash,
        "evaluator_sha256": evaluator_fingerprint(),
        "analysis_script_sha256": sha256_file(
            Path(__file__)
        ),
        "embedding_model": MODEL_NAME,
        "judge_model": os.getenv(
            "OLLAMA_JUDGE_MODEL",
            "qwen2.5:1.5b"
        ),
        "evaluation_k": EVALUATION_K,
        "include_semantic": True,
        "include_faithfulness": True,
        "planned_record_count": len(records),
        "smoke_test": limit is not None,
    }

    if checkpoint_path.exists():

        checkpoint = json.loads(
            checkpoint_path.read_text(
                encoding="utf-8"
            )
        )

        if checkpoint["metadata"] != metadata:

            raise RuntimeError(
                "Checkpoint configuration mismatch. "
                "Existing results will not be overwritten."
            )

    else:

        checkpoint = {
            "metadata": metadata,
            "created_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "status": "running",
            "records": [],
        }

    completed_ids = {
        record["record_id"]
        for record in checkpoint["records"]
    }

    expected_ids = {
        record["record_id"]
        for record in records
    }

    if (
        not completed_ids.issubset(expected_ids)
        or len(completed_ids)
        != len(checkpoint["records"])
    ):

        raise RuntimeError(
            "Invalid checkpoint record IDs."
        )

    print("=" * 65)
    print("RAG QUALITY STUDIO — SCIENTIFIC EVALUATION")
    print("=" * 65)

    print("Experiment:", experiment["experiment_id"])
    print("Planned records:", len(records))
    print("Previously processed:", len(completed_ids))
    print("Embedding model:", MODEL_NAME)
    print("Judge model:", metadata["judge_model"])
    print("Output:", output_dir)

    checkpoint["status"] = "running"

    write_json(
        checkpoint_path,
        checkpoint
    )

    for record in records:

        if record["record_id"] in completed_ids:

            continue

        evaluated = evaluate_record(record)

        checkpoint["records"].append(evaluated)

        completed_ids.add(
            record["record_id"]
        )

        write_json(
            checkpoint_path,
            checkpoint
        )

        metrics = evaluated.get("metrics") or {}

        reliability = (
            evaluated.get("faithfulness_reliability")
            or {}
        )

        print(
            f"[{len(completed_ids):03d}/{len(records):03d}] "
            f"{record['record_id']} "
            f"{evaluated['evaluation_status']} "
            f"semantic={metrics.get('semantic_similarity')} "
            f"faithfulness={metrics.get('faithfulness_score')} "
            f"reliability={reliability.get('status')} "
            f"time={evaluated['evaluation_time_seconds']:.2f}s",
            flush=True
        )

        for error in evaluated.get(
            "evaluation_errors",
            []
        ):

            print("  Metric error:", error)

        if evaluated.get("error_message"):

            print(
                "  Error:",
                evaluated["error_message"]
            )

    evaluated_records = checkpoint["records"]

    if limit is not None:

        checkpoint["status"] = "smoke_completed"

        write_json(
            checkpoint_path,
            checkpoint
        )

        print("\nSMOKE TEST SUMMARY")

        for record in evaluated_records:

            print(
                json.dumps({
                    "record_id": record["record_id"],
                    "evaluation_status": (
                        record["evaluation_status"]
                    ),
                    "metrics": record.get("metrics"),
                    "reliability": record.get(
                        "faithfulness_reliability"
                    ),
                    "errors": record.get(
                        "evaluation_errors",
                        []
                    ),
                }, indent=2)
            )

        smoke_passed = all(
            isinstance(record.get("metrics"), dict)
            and is_valid_number(
                record["metrics"].get(
                    "semantic_similarity"
                )
            )
            and not record.get("evaluation_errors")
            for record in evaluated_records
        )

        print(
            "\nSMOKE TEST:",
            "PASSED" if smoke_passed else "REVIEW REQUIRED"
        )

        if not smoke_passed:

            raise SystemExit(1)

        return

    summary = build_summary(
        evaluated_records,
        experiment
    )

    write_json(
        output_dir / "scientific_summary.json",
        summary
    )

    export_csv(
        output_dir / "scientific_metrics.csv",
        evaluated_records
    )

    export_markdown(
        output_dir / "scientific_report.md",
        summary,
        metadata
    )

    checkpoint["status"] = (
        "completed_with_evaluation_errors"
        if any(
            record["evaluation_status"] in (
                "evaluation_failed",
                "completed_with_metric_errors"
            )
            for record in evaluated_records
        )
        else "completed"
    )

    checkpoint["completed_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    write_json(
        checkpoint_path,
        checkpoint
    )

    print("\n" + "=" * 65)
    print("FINAL SCIENTIFIC EVALUATION SUMMARY")
    print("=" * 65)

    print(
        json.dumps(
            summary["evaluation_status_counts"],
            indent=2
        )
    )

    for configuration in CONFIGURATIONS:

        print("\nConfiguration:", configuration)

        print(
            json.dumps(
                summary["configurations"][
                    configuration
                ]["overall"],
                indent=2
            )
        )

    print("\nPAIRED COMPARISON")

    for metric, values in summary[
        "paired_comparison"
    ]["overall"].items():

        print(
            f"{metric}: "
            f"baseline={values['baseline_mean']} "
            f"candidate={values['candidate_mean']} "
            f"delta={values['mean_delta_candidate_minus_baseline']} "
            f"matched={values['matched_question_count']}"
        )

    print("\nAnalysis status:", checkpoint["status"])
    print("Output directory:", output_dir)
    print("Human validation: PENDING")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--experiment",
        type=Path,
        default=DEFAULT_EXPERIMENT
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None
    )

    arguments = parser.parse_args()

    run_analysis(
        arguments.experiment,
        limit=arguments.limit
    )
