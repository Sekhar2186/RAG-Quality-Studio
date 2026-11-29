
import json
import re
import sys
import time
import argparse

from pathlib import Path
from collections import Counter

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent

sys.path.insert(0, str(BACKEND_DIR))

from app.services.faithfulness_service import evaluate_faithfulness

DEFAULT_DATASET_PATH = (
    PROJECT_DIR
    / "datasets"
    / "evaluations"
    / "faithfulness_benchmark.json"
)

LABELS = [
    "supported",
    "contradicted",
    "not_enough_information",
]


def normalize_claim(claim):
    return re.sub(r"\W+", " ", claim.lower()).strip()


def count_matches(expected_claims, actual_claims):
    expected = Counter(
        normalize_claim(item["claim"])
        for item in expected_claims
    )

    actual = Counter(
        normalize_claim(item["claim"])
        for item in actual_claims
    )

    return sum((expected & actual).values())


def calculate_extraction_metrics(matched, expected, extracted):
    precision = matched / extracted if extracted else None
    recall = matched / expected if expected else None

    denominator = expected + extracted

    f1 = (
        2 * matched / denominator
        if denominator
        else None
    )

    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def select_expected_claims(case, actual_claims):
    candidates = [case["expected_claims"]]

    candidates.extend(
        case.get("alternative_expected_claims", [])
    )

    best_index = 0
    best_rank = (-1, -1)

    for index, candidate in enumerate(candidates):
        matched = count_matches(candidate, actual_claims)

        denominator = len(candidate) + len(actual_claims)

        f1 = (
            2 * matched / denominator
            if denominator
            else 1.0
        )

        rank = (f1, matched)

        if rank > best_rank:
            best_rank = rank
            best_index = index

    return candidates[best_index], best_index


def percentage(value):
    if value is None:
        return "Not evaluated"

    return f"{value * 100:.2f}%"


def run_benchmark(dataset_path: Path):
    print("=" * 60)
    print("DATASET:", dataset_path.name)
    print("DATASET PATH:", dataset_path)
    print("=" * 60)

    with open(dataset_path, encoding="utf-8") as file:
        cases = json.load(file)

    passed = 0
    failed = 0
    errors = 0

    expected_total = 0
    extracted_total = 0
    matched_total = 0
    correct_verdicts = 0
    error_expected_total = 0
    alternatives_used = 0

    score_errors = []
    score_applicability_errors = 0
    confusion = Counter()

    start_time = time.perf_counter()

    for case in cases:
        print("\n" + "=" * 60)
        print("CASE:", case["id"])
        print("CATEGORY:", case["category"])
        print("EVIDENCE:", case["evidence"])
        print("ANSWER:", case["answer"])

        contexts = [
            {
                "id": case["id"],
                "text": case["evidence"],
            }
        ]

        case_start = time.perf_counter()

        try:
            result = evaluate_faithfulness(
                generated_answer=case["answer"],
                retrieved_contexts=contexts,
            )

        except Exception as error:
            errors += 1
            error_expected_total += len(case["expected_claims"])

            print("STATUS: ERROR")
            print("ERROR:", str(error))
            continue

        actual_claims = result["claims"]

        expected_claims, annotation_index = (
            select_expected_claims(case, actual_claims)
        )

        if annotation_index == 0:
            print("ANNOTATION: Primary")
        else:
            alternatives_used += 1
            print("ANNOTATION: Alternative", annotation_index)

        expected_total += len(expected_claims)
        extracted_total += len(actual_claims)

        expected_score = case["expected_score"]
        actual_score = result["faithfulness_score"]

        remaining = actual_claims.copy()
        case_correct = True

        for expected in expected_claims:
            match_index = next(
                (
                    index
                    for index, actual in enumerate(remaining)
                    if normalize_claim(actual["claim"])
                    == normalize_claim(expected["claim"])
                ),
                None,
            )

            print("\nEXPECTED CLAIM:", expected["claim"])
            print("EXPECTED VERDICT:", expected["verdict"])

            if match_index is None:
                print("ACTUAL: No normalized claim match")
                case_correct = False
                continue

            actual = remaining.pop(match_index)
            matched_total += 1

            print("ACTUAL CLAIM:", actual["claim"])
            print("ACTUAL VERDICT:", actual["verdict"])
            print("REASON:", actual["reason"])

            confusion[
                (expected["verdict"], actual["verdict"])
            ] += 1

            if actual["verdict"] == expected["verdict"]:
                correct_verdicts += 1
            else:
                case_correct = False

        if remaining:
            case_correct = False

            for extra in remaining:
                print("\nUNMATCHED CLAIM:", extra["claim"])
                print("VERDICT:", extra["verdict"])

        print("\nEXPECTED SCORE:", expected_score)
        print("ACTUAL SCORE:", actual_score)

        if expected_score is None or actual_score is None:
            score_correct = expected_score == actual_score

            if not score_correct:
                score_applicability_errors += 1

        else:
            difference = abs(expected_score - actual_score)
            score_errors.append(difference)
            score_correct = difference <= 0.0001

        if case_correct and score_correct:
            passed += 1
            print("STATUS: PASS")
        else:
            failed += 1
            print("STATUS: FAIL / REVIEW REQUIRED")

        print(
            "EVALUATION TIME:",
            round(time.perf_counter() - case_start, 2),
            "seconds",
        )

    total = len(cases)

    extraction = calculate_extraction_metrics(
        matched_total,
        expected_total,
        extracted_total,
    )

    print("\n" + "=" * 60)
    print("FAITHFULNESS BENCHMARK SUMMARY")
    print("=" * 60)

    print("Total cases:", total)
    print("Passed cases:", passed)
    print("Failed cases:", failed)
    print("Evaluation errors:", errors)
    print("Alternative annotations used:", alternatives_used)

    print("\nCLAIM EXTRACTION METRICS")

    print("Selected expected claims:", expected_total)
    print("Extracted claims:", extracted_total)
    print("Matched claims:", matched_total)

    print(
        "Unmatched expected claims:",
        expected_total - matched_total,
    )

    print(
        "Unmatched extracted claims:",
        extracted_total - matched_total,
    )

    print(
        "Extraction precision:",
        percentage(extraction["precision"]),
    )

    print(
        "Extraction recall:",
        percentage(extraction["recall"]),
    )

    print(
        "Extraction F1-score:",
        percentage(extraction["f1"]),
    )

    print("\nVERDICT AND SCORE METRICS")

    print("Correct matched verdicts:", correct_verdicts)

    print(
        "Matched verdict accuracy:",
        percentage(
            correct_verdicts / matched_total
            if matched_total else None
        ),
    )

    print(
        "End-to-end exact claim and verdict rate:",
        percentage(
            correct_verdicts / expected_total
            if expected_total else None
        ),
    )

    print(
        "Strict case pass rate:",
        percentage(passed / total if total else None),
    )

    print(
        "Evaluation completion rate:",
        percentage(
            (total - errors) / total if total else None
        ),
    )

    print(
        "Primary expected claims in errored cases:",
        error_expected_total,
    )

    print(
        "Mean absolute faithfulness score error:",
        round(sum(score_errors) / len(score_errors), 4)
        if score_errors else None,
    )

    print("Comparable numeric scores:", len(score_errors))

    print(
        "Score applicability errors:",
        score_applicability_errors,
    )

    print("\nMATCHED CLAIM CONFUSION MATRIX")

    for expected in LABELS:
        print("\nExpected:", expected)

        for actual in LABELS:
            print(
                "  Predicted:",
                actual,
                "=",
                confusion[(expected, actual)],
            )

    print(
        "\nTotal execution time:",
        round(time.perf_counter() - start_time, 2),
        "seconds",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Evaluate RAG faithfulness benchmarks."
    )

    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET_PATH,
        help="Path to the benchmark JSON dataset.",
    )

    args = parser.parse_args()

    dataset_path = args.dataset.expanduser().resolve()

    if not dataset_path.is_file():
        parser.error(
            f"Dataset file not found: {dataset_path}"
        )

    run_benchmark(dataset_path)