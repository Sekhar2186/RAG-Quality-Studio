
import argparse
import hashlib
import json
import math
import random
import statistics
import sys

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter


ROOT = Path(__file__).resolve().parent

DEMO_ROOT = (
    Path(__file__).resolve().parent.parent
    / "examples"
    / "college-helpdesk-rag"
)

sys.path.insert(0, str(DEMO_ROOT))

from retrieval import TfidfRetriever
from generation import (
    OllamaGenerator,
    GenerationError,
    GENERATION_VERSION,
)


KNOWLEDGE_BASE = (
    DEMO_ROOT / "data" / "knowledge_base.json"
)

BENCHMARK_PATH = ROOT / "benchmark.json"

RESULTS_DIR = ROOT / "results"

MODEL = "qwen2.5:1.5b"

EVALUATION_K = 3

SEED = 42

CONFIGURATIONS = {
    "baseline": 3,
    "candidate": 1,
}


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


def normalize(text):

    return " ".join(
        text.casefold().strip().split()
    )


def calculate_metrics(example, contexts, generation):

    retrieved_ids = [
        context.id
        for context in contexts
    ]

    relevant_ids = set(
        example["relevant_context_ids"]
    )

    evaluated_ids = retrieved_ids[:EVALUATION_K]

    relevant_retrieved = [
        context_id
        for context_id in evaluated_ids
        if context_id in relevant_ids
    ]

    hits = len(set(relevant_retrieved))

    precision = None
    recall = None
    reciprocal_rank = None
    full_evidence_coverage = None

    if example["answerable"]:

        precision = hits / EVALUATION_K

        recall = hits / len(relevant_ids)

        reciprocal_rank = next(
            (
                1 / rank
                for rank, context_id in enumerate(
                    evaluated_ids,
                    start=1
                )
                if context_id in relevant_ids
            ),
            0.0
        )

        full_evidence_coverage = (
            recall == 1.0
        )

    citations = list(
        generation.citation_ids
    )

    citation_validity = (
        sum(
            citation in retrieved_ids
            for citation in citations
        ) / len(citations)
        if citations
        else None
    )

    abstained = (
        generation.status == "abstained"
    )

    return {
        "precision_at_k": precision,
        "recall_at_k": recall,
        "reciprocal_rank": reciprocal_rank,
        "full_evidence_coverage": (
            full_evidence_coverage
        ),
        "exact_match": int(
            normalize(generation.answer)
            == normalize(
                example["reference_answer"]
            )
        ),
        "citation_validity": citation_validity,
        "retrieved_count": len(contexts),
        "relevant_retrieved_count": hits,
        "retrieved_relevance_fraction": (
            hits / len(contexts)
            if contexts and example["answerable"]
            else None
        ),
        "abstained": abstained,
        "expected_abstention": (
            not example["answerable"]
        ),
        "abstention_status_match": (
            abstained
            == (not example["answerable"])
        ),
    }


def execute_example(
    retriever,
    generator,
    example,
    configuration,
    top_k,
):

    started = perf_counter()

    retrieval_started = perf_counter()

    contexts = retriever.retrieve(
        example["question"],
        top_k=top_k
    )

    retrieval_seconds = (
        perf_counter() - retrieval_started
    )

    base_record = {
        "record_id": (
            f"{example['benchmark_id']}"
            f"_{configuration}"
        ),
        "benchmark_id": example["benchmark_id"],
        "category": example["category"],
        "split": example["split"],
        "answerable": example["answerable"],
        "question": example["question"],
        "reference_answer": (
            example["reference_answer"]
        ),
        "relevant_context_ids": (
            example["relevant_context_ids"]
        ),
        "configuration": configuration,
        "retrieval_top_k": top_k,
        "evaluation_k": EVALUATION_K,
        "retrieved_contexts": [
            context.to_dict()
            for context in contexts
        ],
        "retrieval_time_seconds": (
            retrieval_seconds
        ),
    }

    try:

        generation = generator.generate(
            example["question"],
            contexts
        )

    except GenerationError as error:

        return {
            **base_record,
            "execution_status": "failed",
            "error_code": error.code,
            "error_message": str(error),
            "total_time_seconds": (
                perf_counter() - started
            ),
        }

    metrics = calculate_metrics(
        example,
        contexts,
        generation
    )

    return {
        **base_record,
        "execution_status": "success",
        "generated_answer": generation.answer,
        "citation_ids": list(
            generation.citation_ids
        ),
        "generation_status": generation.status,
        "model": generation.model,
        "model_invoked": generation.model_invoked,
        "generation_time_seconds": (
            generation.generation_time_seconds
        ),
        "total_time_seconds": (
            perf_counter() - started
        ),
        "metrics": metrics,
    }


def mean_or_none(values):

    values = [
        float(value)
        for value in values
        if value is not None
        and math.isfinite(float(value))
    ]

    if not values:
        return None

    return round(
        statistics.mean(values),
        6
    )


def summarize_group(records):

    successful = [
        record
        for record in records
        if record["execution_status"] == "success"
    ]

    answerable = [
        record
        for record in successful
        if record["answerable"]
    ]

    unanswerable = [
        record
        for record in successful
        if not record["answerable"]
    ]

    summary = {
        "attempted": len(records),
        "successful": len(successful),
        "failed": len(records) - len(successful),
        "answerable_successful": len(answerable),
        "unanswerable_successful": len(unanswerable),
    }

    for metric in [
        "precision_at_k",
        "recall_at_k",
        "reciprocal_rank",
        "full_evidence_coverage",
        "retrieved_relevance_fraction",
    ]:

        summary[metric] = mean_or_none([
            record["metrics"].get(metric)
            for record in answerable
        ])

    for metric in [
        "exact_match",
        "citation_validity",
        "retrieved_count",
        "abstention_status_match",
    ]:

        summary[metric] = mean_or_none([
            record["metrics"].get(metric)
            for record in successful
        ])

    summary["unanswerable_abstention_rate"] = (
        mean_or_none([
            record["metrics"]["abstained"]
            for record in unanswerable
        ])
    )

    summary["answerable_abstention_rate"] = (
        mean_or_none([
            record["metrics"]["abstained"]
            for record in answerable
        ])
    )

    summary["mean_generation_seconds"] = (
        mean_or_none([
            record["generation_time_seconds"]
            for record in successful
            if record["model_invoked"]
        ])
    )

    summary["mean_total_seconds"] = (
        mean_or_none([
            record["total_time_seconds"]
            for record in successful
        ])
    )

    summary["total_retrieved_contexts"] = sum(
        record["metrics"]["retrieved_count"]
        for record in successful
    )

    return summary


def build_summary(records):

    summary = {}

    for configuration in CONFIGURATIONS:

        group = [
            record
            for record in records
            if record["configuration"]
            == configuration
        ]

        summary[configuration] = {
            "overall": summarize_group(group),
            "by_category": {},
            "by_split": {},
        }

        for category in sorted({
            record["category"]
            for record in group
        }):

            summary[configuration][
                "by_category"
            ][category] = summarize_group([
                record
                for record in group
                if record["category"] == category
            ])

        for split in [
            "calibration",
            "heldout"
        ]:

            summary[configuration][
                "by_split"
            ][split] = summarize_group([
                record
                for record in group
                if record["split"] == split
            ])

    return summary


def run_experiment(limit=None):

    benchmark = json.loads(
        BENCHMARK_PATH.read_text(
            encoding="utf-8"
        )
    )

    actual_hash = sha256_file(
        KNOWLEDGE_BASE
    )

    if actual_hash != benchmark[
        "knowledge_base_sha256"
    ]:

        raise RuntimeError(
            "Knowledge base hash mismatch. "
            "The benchmark and knowledge base "
            "are not compatible."
        )

    examples = benchmark["examples"]

    if limit is not None:

        if not 1 <= limit <= len(examples):

            raise ValueError(
                "Invalid question limit."
            )

        examples = examples[:limit]

    retriever = TfidfRetriever(
        KNOWLEDGE_BASE
    )

    generator = OllamaGenerator(
        model=MODEL,
        timeout_seconds=90
    )

    print("=" * 65)
    print("SCIENTIFIC RAG EXPERIMENT")
    print("=" * 65)

    print("Questions:", len(examples))
    print("Configurations:", CONFIGURATIONS)
    print("Model:", MODEL)
    print("Generation version:", GENERATION_VERSION)
    print("Knowledge base hash:", actual_hash)

    print("\nWarming up local model...")

    warmup_contexts = retriever.retrieve(
        examples[0]["question"],
        top_k=3
    )

    try:

        generator.generate(
            examples[0]["question"],
            warmup_contexts
        )

    except GenerationError as error:

        raise RuntimeError(
            f"Model warm-up failed: {error}"
        ) from error

    print("Warm-up completed.\n")

    rng = random.Random(SEED)

    ordered_examples = list(examples)

    rng.shuffle(ordered_examples)

    jobs = []

    for example in ordered_examples:

        configurations = list(
            CONFIGURATIONS.items()
        )

        rng.shuffle(configurations)

        for configuration, top_k in configurations:

            jobs.append((
                example,
                configuration,
                top_k
            ))

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    output_path = (
        RESULTS_DIR
        / f"experiment_{timestamp}.json"
    )

    experiment = {
        "experiment_id": timestamp,
        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": "running",
        "benchmark_version": benchmark["version"],
        "benchmark_sha256": sha256_file(
            BENCHMARK_PATH
        ),
        "knowledge_base_sha256": actual_hash,
        "question_count": len(examples),
        "planned_execution_count": len(jobs),
        "model": MODEL,
        "generation_version": GENERATION_VERSION,
        "configurations": CONFIGURATIONS,
        "evaluation_k": EVALUATION_K,
        "random_seed": SEED,
        "execution_strategy": (
            "Seeded randomized question order "
            "and paired configuration order; "
            "sequential execution after warm-up."
        ),
        "records": [],
    }

    started = perf_counter()

    write_json(output_path, experiment)

    for index, job in enumerate(
        jobs,
        start=1
    ):

        example, configuration, top_k = job

        record = execute_example(
            retriever,
            generator,
            example,
            configuration,
            top_k
        )

        experiment["records"].append(
            record
        )

        write_json(
            output_path,
            experiment
        )

        status = record["execution_status"]

        elapsed = record["total_time_seconds"]

        print(
            f"[{index:03d}/{len(jobs):03d}] "
            f"{example['benchmark_id']} "
            f"{configuration:<10} "
            f"Top-K={top_k} "
            f"{status:<8} "
            f"{elapsed:.3f}s",
            flush=True
        )

        if status == "failed":

            print(
                "  Error:",
                record["error_code"],
                record["error_message"],
                flush=True
            )

    records = experiment["records"]

    counts = Counter(
        record["execution_status"]
        for record in records
    )

    experiment["status"] = (
        "completed"
        if counts["failed"] == 0
        else "completed_with_failures"
    )

    experiment["duration_seconds"] = round(
        perf_counter() - started,
        3
    )

    experiment["execution_counts"] = dict(
        counts
    )

    experiment["summary"] = build_summary(
        records
    )

    write_json(
        output_path,
        experiment
    )

    print("\n" + "=" * 65)
    print("FINAL EXPERIMENT SUMMARY")
    print("=" * 65)

    print(
        json.dumps(
            experiment["summary"],
            indent=2
        )
    )

    print("\nSuccessful:", counts["success"])
    print("Failed:", counts["failed"])
    print("Duration:", experiment["duration_seconds"])
    print("Results:", output_path)


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limit",
        type=int,
        default=None
    )

    arguments = parser.parse_args()

    run_experiment(
        limit=arguments.limit
    )
