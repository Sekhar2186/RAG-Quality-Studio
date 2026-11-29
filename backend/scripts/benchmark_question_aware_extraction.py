import sys
import time
import json

from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(BACKEND_DIR))

from app.services.ai_claim_extraction_service import (
    extract_atomic_claims,
)

from app.services.question_aware_extraction_service import (
    extract_question_aware_claims,
)

from app.services.question_aware_safeguard_service import (
    assess_question_aware_extraction,
)


CASES = [
    {
        "id": "QA01",
        "category": "short_time",
        "question": "When does the library close?",
        "answer": "8 PM",
        "expected": [
            "The library closes at 8 PM."
        ],
    },
    {
        "id": "QA02",
        "category": "short_date",
        "question": "What is the examination registration deadline?",
        "answer": "December 10",
        "expected": [
            "The examination registration deadline is December 10."
        ],
    },
    {
        "id": "QA03",
        "category": "short_percentage",
        "question": "What is the minimum attendance requirement?",
        "answer": "75 percent",
        "expected": [
            "The minimum attendance requirement is 75 percent."
        ],
    },
    {
        "id": "QA04",
        "category": "short_currency",
        "question": "What is the monthly hostel fee?",
        "answer": "5000 rupees",
        "expected": [
            "The monthly hostel fee is 5000 rupees."
        ],
    },
    {
        "id": "QA05",
        "category": "short_quantity",
        "question": "How many books can a student borrow?",
        "answer": "3 books",
        "expected": [
            "A student can borrow 3 books."
        ],
    },
    {
        "id": "QA06",
        "category": "short_time",
        "question": "When does the administrative office open?",
        "answer": "9 AM",
        "expected": [
            "The administrative office opens at 9 AM."
        ],
    },
    {
        "id": "QA07",
        "category": "short_negation",
        "question": "Is parking free?",
        "answer": "No",
        "expected": [
            "Parking is not free."
        ],
    },
    {
        "id": "QA08",
        "category": "short_affirmation",
        "question": "Does the clinic provide vaccinations?",
        "answer": "Yes",
        "expected": [
            "The clinic provides vaccinations."
        ],
    },
    {
        "id": "QA09",
        "category": "short_entity",
        "question": "What is the capital of Japan?",
        "answer": "Tokyo",
        "expected": [
            "The capital of Japan is Tokyo."
        ],
    },
    {
        "id": "QA10",
        "category": "abstention",
        "question": "What is the application deadline?",
        "answer": "I don't know.",
        "expected": [],
    },
    {
        "id": "QA11",
        "category": "abstention",
        "question": "What is the scholarship amount?",
        "answer": "Insufficient information.",
        "expected": [],
    },
    {
        "id": "QA12",
        "category": "misleading_question",
        "question": "Why did the library close permanently?",
        "answer": "The library has not closed permanently.",
        "expected": [
            "The library has not closed permanently."
        ],
    },
    {
        "id": "QA13",
        "category": "multiple_claims",
        "question": "What are the clinic hours?",
        "answer": "The clinic opens at 9 AM and closes at 5 PM.",
        "expected": [
            "The clinic opens at 9 AM.",
            "The clinic closes at 5 PM.",
        ],
    },
    {
        "id": "QA14",
        "category": "multiple_claims",
        "question": "What are the attendance rules?",
        "answer": "Students need 75 percent attendance and must pay a 5000 rupee penalty.",
        "expected": [
            "Students need 75 percent attendance.",
            "Students must pay a 5000 rupee penalty.",
        ],
    },
    {
        "id": "QA15",
        "category": "negation",
        "question": "Does the clinic offer free transport?",
        "answer": "The clinic does not offer free transport.",
        "expected": [
            "The clinic does not offer free transport."
        ],
    },
    {
        "id": "QA16",
        "category": "relationship",
        "question": "How are Alice and Bob related?",
        "answer": "Alice and Bob are siblings.",
        "expected": [
            "Alice and Bob are siblings."
        ],
    },
    {
        "id": "QA17",
        "category": "uncertainty",
        "question": "Will the office open tomorrow?",
        "answer": "The office may open tomorrow.",
        "expected": [
            "The office may open tomorrow."
        ],
    },
    {
        "id": "QA18",
        "category": "condition",
        "question": "When can students enter the laboratory?",
        "answer": "Students can enter the laboratory only if a supervisor is present.",
        "expected": [
            "Students can enter the laboratory only if a supervisor is present."
        ],
    },
    {
        "id": "QA19",
        "category": "short_multiple_values",
        "question": "Which days is the library closed?",
        "answer": "Saturday and Sunday.",
        "expected": [
            "The library is closed on Saturday.",
            "The library is closed on Sunday.",
        ],
    },
    {
        "id": "QA20",
        "category": "question_number",
        "question": "Is the minimum age 18 years?",
        "answer": "Yes",
        "expected": [
            "The minimum age is 18 years."
        ],
    },
]


def normalize_claim(claim):

    return " ".join(
        claim.casefold().split()
    ).rstrip(".!?").strip()


def exact_claim_match(expected, actual):

    expected_normalized = sorted(
        normalize_claim(item)
        for item in expected
    )

    actual_normalized = sorted(
        normalize_claim(item)
        for item in actual
    )

    return expected_normalized == actual_normalized


def evaluate_extractor(case, method):

    start = time.perf_counter()

    try:

        if method == "original":

            claims = extract_atomic_claims(
                case["answer"]
            )

        else:

            claims = extract_question_aware_claims(
                case["question"],
                case["answer"],
            )

        audit = assess_question_aware_extraction(
            case["question"],
            case["answer"],
            claims,
        )

        return {
            "claims": claims,
            "strict_match": exact_claim_match(
                case["expected"],
                claims,
            ),
            "claim_count_match": (
                len(claims) == len(case["expected"])
            ),
            "audit": audit,
            "error": None,
            "execution_seconds": round(
                time.perf_counter() - start,
                4,
            ),
        }

    except Exception as error:

        return {
            "claims": None,
            "strict_match": False,
            "claim_count_match": False,
            "audit": None,
            "error": str(error),
            "execution_seconds": round(
                time.perf_counter() - start,
                4,
            ),
        }


def summarize(results, method):

    evaluated = [
        item[method]
        for item in results
    ]

    total = len(evaluated)

    completed = [
        item for item in evaluated
        if item["error"] is None
    ]

    return {
        "total_cases": total,
        "completed_cases": len(completed),
        "errors": total - len(completed),
        "strict_matches": sum(
            item["strict_match"]
            for item in evaluated
        ),
        "claim_count_matches": sum(
            item["claim_count_match"]
            for item in evaluated
        ),
        "safeguard_warnings": sum(
            item["audit"]["requires_review"]
            for item in completed
        ),
        "total_extracted_claims": sum(
            len(item["claims"])
            for item in completed
        ),
        "total_execution_seconds": round(
            sum(
                item["execution_seconds"]
                for item in evaluated
            ),
            4,
        ),
    }


def main():

    results = []

    for case in CASES:

        print("\n" + "=" * 70)
        print("CASE:", case["id"])
        print("CATEGORY:", case["category"])
        print("QUESTION:", case["question"])
        print("ANSWER:", case["answer"])
        print("EXPECTED:", case["expected"])

        original = evaluate_extractor(
            case,
            "original",
        )

        proposed = evaluate_extractor(
            case,
            "question_aware",
        )

        print("\nORIGINAL:")
        print(
            json.dumps(
                original,
                indent=2,
                ensure_ascii=False,
            )
        )

        print("\nQUESTION-AWARE:")
        print(
            json.dumps(
                proposed,
                indent=2,
                ensure_ascii=False,
            )
        )

        results.append({
            **case,
            "original": original,
            "question_aware": proposed,
        })

    summary = {
        "original": summarize(
            results,
            "original",
        ),
        "question_aware": summarize(
            results,
            "question_aware",
        ),
    }

    print("\n" + "=" * 70)
    print("BENCHMARK SUMMARY")
    print("=" * 70)

    print(
        json.dumps(
            summary,
            indent=2,
        )
    )

    output_path = (
        BACKEND_DIR
        / "question_aware_benchmark_results.json"
    )

    with open(
        output_path,
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            {
                "summary": summary,
                "results": results,
            },
            file,
            indent=2,
            ensure_ascii=False,
        )

    print("\nResults saved to:", output_path)


if __name__ == "__main__":
    main()