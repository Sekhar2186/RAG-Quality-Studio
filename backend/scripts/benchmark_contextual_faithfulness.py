import json
import sys
import time

from pathlib import Path
from collections import Counter

BACKEND_DIR = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(BACKEND_DIR))

from app.services.ai_claim_extraction_service import (
    extract_atomic_claims,
)

from app.services.question_aware_extraction_service import (
    extract_question_aware_claims,
)

from app.services.extraction_integrity_service import (
    assess_extraction_integrity,
)

from app.services.claim_verification_service import (
    verify_single_claim,
)

from app.services.claim_identity_service import (
    claims_have_same_identity,
)


S = "supported"
C = "contradicted"
N = "not_enough_information"


def case(question, answer, evidence, expected):
    return {
        "question": question,
        "answer": answer,
        "evidence": evidence,
        "expected": [
            {"claim": claim, "verdict": verdict}
            for claim, verdict in expected
        ],
    }


CASES = [

    case(
        "When does the pharmacy open?",
        "7 AM",
        "The pharmacy opens at 7 AM.",
        [("The pharmacy opens at 7 AM.", S)],
    ),

    case(
        "When does the museum close?",
        "9 PM",
        "The museum closes at 6 PM.",
        [("The museum closes at 9 PM.", C)],
    ),

    case(
        "What is the delivery date?",
        "March 15",
        "Orders are delivered on March 15.",
        [("The delivery date is March 15.", S)],
    ),

    case(
        "What is the warranty period?",
        "24 months",
        "The product warranty lasts 12 months.",
        [("The warranty period is 24 months.", C)],
    ),

    case(
        "What is the membership fee?",
        "800 rupees",
        "Members must pay 800 rupees.",
        [("The membership fee is 800 rupees.", S)],
    ),

    case(
        "What is the maximum occupancy?",
        "120 people",
        "The building has two entrances.",
        [("The maximum occupancy is 120 people.", N)],
    ),

    case(
        "What is the discount percentage?",
        "15 percent",
        "Customers receive a 15 percent discount.",
        [("The discount percentage is 15 percent.", S)],
    ),

    case(
        "How much storage does the device have?",
        "256 GB",
        "The device has 128 GB of storage.",
        [("The device has 256 GB of storage.", C)],
    ),

    case(
        "Is parking available?",
        "Yes",
        "Visitors can use the parking facility.",
        [("Parking is available.", S)],
    ),

    case(
        "Is breakfast included?",
        "No",
        "Breakfast is included in every booking.",
        [("Breakfast is not included.", C)],
    ),

    case(
        "Is the registration fee 250 rupees?",
        "Yes",
        "Registration costs 250 rupees.",
        [("The registration fee is 250 rupees.", S)],
    ),

    case(
        "Is the maximum capacity 40 people?",
        "Yes",
        "The maximum capacity is 30 people.",
        [("The maximum capacity is 40 people.", C)],
    ),

    case(
        "Who manages the warehouse?",
        "Priya",
        "Priya manages the warehouse.",
        [("Priya manages the warehouse.", S)],
    ),

    case(
        "Where is the conference held?",
        "Chennai",
        "The conference is held in Bengaluru.",
        [("The conference is held in Chennai.", C)],
    ),

    case(
        "What is the support phone number?",
        "I don't know.",
        "Support is available by email.",
        [],
    ),

    case(
        "What is the refund amount?",
        "Insufficient information.",
        "Refund requests are reviewed individually.",
        [],
    ),

    case(
        "Can you explain the policy?",
        "Thank you.",
        "The policy was revised recently.",
        [],
    ),

    case(
        "Why was the factory permanently closed?",
        "The factory was not permanently closed.",
        "The factory remains operational.",
        [("The factory was not permanently closed.", S)],
    ),

    case(
        "Why did the company cancel all refunds?",
        "The company did not cancel all refunds.",
        "Refund requests are still accepted.",
        [("The company did not cancel all refunds.", S)],
    ),

    case(
        "What facilities are available?",
        "The hotel has a pool and a gym.",
        "The hotel has a pool.",
        [
            ("The hotel has a pool.", S),
            ("The hotel has a gym.", N),
        ],
    ),

    case(
        "What are the store hours?",
        "The store opens at 10 AM and closes at 8 PM.",
        "The store opens at 10 AM and closes at 7 PM.",
        [
            ("The store opens at 10 AM.", S),
            ("The store closes at 8 PM.", C),
        ],
    ),

    case(
        "What does the subscription include?",
        "The subscription includes email support and free installation.",
        "Email support is included. Installation costs extra.",
        [
            ("The subscription includes email support.", S),
            ("The subscription includes free installation.", C),
        ],
    ),

    case(
        "What are the shipping charges?",
        "Local shipping costs 50 rupees and international shipping costs 500 rupees.",
        "Local shipping costs 50 rupees.",
        [
            ("Local shipping costs 50 rupees.", S),
            ("International shipping costs 500 rupees.", N),
        ],
    ),

    case(
        "Which days is the bank closed?",
        "Monday and Tuesday",
        "The bank is closed on Monday and Tuesday.",
        [
            ("The bank is closed on Monday.", S),
            ("The bank is closed on Tuesday.", S),
        ],
    ),

    case(
        "Which languages are supported?",
        "English and French",
        "The software supports English.",
        [
            ("English is supported.", S),
            ("French is supported.", N),
        ],
    ),

    case(
        "Are pets allowed?",
        "Pets are not allowed.",
        "Pets are prohibited inside the building.",
        [("Pets are not allowed.", S)],
    ),

    case(
        "Does the plan include insurance?",
        "The plan does not include insurance.",
        "Insurance is included in the plan.",
        [("The plan does not include insurance.", C)],
    ),

    case(
        "When can visitors enter?",
        "Visitors can enter only if they have an appointment.",
        "An appointment is mandatory for entry.",
        [
            (
                "Visitors can enter only if they have an appointment.",
                S,
            )
        ],
    ),

    case(
        "When are refunds available?",
        "Refunds are available only for unused products.",
        "Refunds are available only for unused products.",
        [
            (
                "Refunds are available only for unused products.",
                S,
            )
        ],
    ),

    case(
        "Will the service resume tomorrow?",
        "The service may resume tomorrow.",
        "The service may resume tomorrow.",
        [("The service may resume tomorrow.", S)],
    ),

    case(
        "How are the two companies related?",
        "Company A and Company B are partners.",
        "Company A and Company B are partners.",
        [("Company A and Company B are partners.", S)],
    ),

    case(
        "What is the relationship between the rooms?",
        "Room A is larger than Room B.",
        "Room B is larger than Room A.",
        [("Room A is larger than Room B.", C)],
    ),

    case(
        "What is the total shipment weight?",
        "The two packages weigh 20 kg in total.",
        "The combined weight of both packages is 20 kg.",
        [("The two packages weigh 20 kg in total.", S)],
    ),

    case(
        "What is the interest rate?",
        "4.5 percent",
        "The annual interest rate is 4.5 percent.",
        [("The interest rate is 4.5 percent.", S)],
    ),

    case(
        "What was the temperature?",
        "-5 degrees Celsius",
        "The recorded temperature was -5 degrees Celsius.",
        [("The temperature was -5 degrees Celsius.", S)],
    ),

    case(
        "What is the account balance?",
        "10000 rupees",
        "The account was created last year.",
        [("The account balance is 10000 rupees.", N)],
    ),

    case(
        "What services are offered?",
        "The center offers training and free accommodation.",
        "The center offers training.",
        [
            ("The center offers training.", S),
            ("The center offers free accommodation.", N),
        ],
    ),

    case(
        "Is the restaurant open on Sundays?",
        "No",
        "The restaurant is closed every Sunday.",
        [("The restaurant is not open on Sundays.", S)],
    ),

    case(
        "What is the cancellation deadline?",
        "48 hours before departure",
        "Cancellation is permitted until 24 hours before departure.",
        [
            (
                "The cancellation deadline is 48 hours before departure.",
                C,
            )
        ],
    ),

    case(
        "What is the return policy?",
        "Returns are accepted within 30 days, but damaged products are excluded.",
        "Returns are accepted within 30 days. Damaged products cannot be returned.",
        [
            ("Returns are accepted within 30 days.", S),
            ("Damaged products are excluded from returns.", S),
        ],
    ),
]


def normalize(text):
    return " ".join(
        text.casefold().split()
    ).rstrip(".!?").strip()


def evaluate(item, method):

    started = time.perf_counter()

    result = {
        "claims": [],
        "verified_claims": [],
        "audit": None,
        "strict_extraction_match": False,
        "strict_end_to_end_match": False,
        "matched_claim_count": 0,
        "correct_verdict_count": 0,
        "raw_score": None,
        "diagnostic_score": None,
        "error": None,
    }

    try:

        if method == "original":
            claims = extract_atomic_claims(
                item["answer"]
            )

        else:
            claims = extract_question_aware_claims(
                item["question"],
                item["answer"],
            )

        result["claims"] = claims

        expected_claims = Counter(
            normalize(entry["claim"])
            for entry in item["expected"]
        )

        actual_claims = Counter(
            normalize(claim)
            for claim in claims
        )

        result["strict_extraction_match"] = (
            expected_claims == actual_claims
        )

        result["matched_claim_count"] = sum(
            (expected_claims & actual_claims).values()
        )

        audit = assess_extraction_integrity(
            item["question"],
            item["answer"],
            claims,
        )

        result["audit"] = audit

        contexts = [
            {
                "id": "benchmark-evidence",
                "text": item["evidence"],
            }
        ]

        verified = []

        for claim in claims:

            verification = verify_single_claim(
                claim,
                contexts,
            )

            if not claims_have_same_identity(
                claim,
                verification["claim"],
            ):
                raise ValueError(
                    "Verifier modified the claim."
                )

            verification["claim"] = claim
            verified.append(verification)

            result["verified_claims"] = verified

        expected_pairs = Counter(
            (
                normalize(entry["claim"]),
                entry["verdict"],
            )
            for entry in item["expected"]
        )

        actual_pairs = Counter(
            (
                normalize(entry["claim"]),
                entry["verdict"],
            )
            for entry in verified
        )

        result["correct_verdict_count"] = sum(
            (expected_pairs & actual_pairs).values()
        )

        result["strict_end_to_end_match"] = (
            expected_pairs == actual_pairs
        )

        if verified:

            score = round(
                sum(
                    entry["verdict"] == S
                    for entry in verified
                ) / len(verified),
                4,
            )

            result["raw_score"] = score

            if not audit["requires_review"]:
                result["diagnostic_score"] = score

    except Exception as error:
        result["error"] = str(error)

    result["execution_seconds"] = round(
        time.perf_counter() - started,
        4,
    )

    return result


def safe_divide(a, b):
    return round(a / b, 4) if b else None


def summarize(results, method):

    records = [
        item[method]
        for item in results
    ]

    expected_count = sum(
        len(item["expected"])
        for item in results
    )

    extracted_count = sum(
        len(record["claims"])
        for record in records
    )

    matched_count = sum(
        record["matched_claim_count"]
        for record in records
    )

    correct_verdicts = sum(
        record["correct_verdict_count"]
        for record in records
        if record["error"] is None
    )

    strict_extraction = sum(
        record["strict_extraction_match"]
        for record in records
    )

    strict_end_to_end = sum(
        record["strict_end_to_end_match"]
        and record["error"] is None
        for record in records
    )

    errors = sum(
        record["error"] is not None
        for record in records
    )

    review_count = sum(
        record["audit"] is not None
        and record["audit"]["requires_review"]
        for record in records
    )

    return {
        "total_cases": len(records),
        "completed_cases": len(records) - errors,
        "errors": errors,
        "strict_extraction_matches": strict_extraction,
        "strict_extraction_rate": safe_divide(
            strict_extraction,
            len(records),
        ),
        "strict_end_to_end_matches": strict_end_to_end,
        "strict_end_to_end_rate": safe_divide(
            strict_end_to_end,
            len(records),
        ),
        "expected_claims": expected_count,
        "extracted_claims": extracted_count,
        "matched_claims": matched_count,
        "extraction_precision": safe_divide(
            matched_count,
            extracted_count,
        ),
        "extraction_recall": safe_divide(
            matched_count,
            expected_count,
        ),
        "extraction_f1": safe_divide(
            2 * matched_count,
            expected_count + extracted_count,
        ),
        "correct_claim_and_verdict_count": (
            correct_verdicts
        ),
        "end_to_end_claim_verdict_rate": safe_divide(
            correct_verdicts,
            expected_count,
        ),
        "safeguard_review_count": review_count,
        "usable_numeric_score_count": sum(
            record["diagnostic_score"] is not None
            for record in records
        ),
        "total_execution_seconds": round(
            sum(
                record["execution_seconds"]
                for record in records
            ),
            4,
        ),
    }


def main():

    results = []

    output_path = (
        BACKEND_DIR
        / "contextual_faithfulness_benchmark_results.json"
    )

    for index, item in enumerate(CASES, start=1):

        print("\n" + "=" * 60)
        print(f"CASE {index}/{len(CASES)}")
        print("QUESTION:", item["question"])
        print("ANSWER:", item["answer"])

        original = evaluate(item, "original")

        proposed = evaluate(
            item,
            "question_aware",
        )

        record = {
            "id": f"CF{index:02d}",
            **item,
            "original": original,
            "question_aware": proposed,
        }

        results.append(record)

        print(
            json.dumps(
                record,
                indent=2,
                ensure_ascii=False,
            ),
            flush=True,
        )

        with output_path.open(
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                {
                    "complete": len(results) == len(CASES),
                    "completed_case_count": len(results),
                    "results": results,
                },
                file,
                indent=2,
                ensure_ascii=False,
            )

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

    with output_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            {
                "complete": True,
                "summary": summary,
                "results": results,
            },
            file,
            indent=2,
            ensure_ascii=False,
        )

    print("\n" + "=" * 60)
    print("FINAL BENCHMARK SUMMARY")
    print("=" * 60)

    print(
        json.dumps(summary, indent=2)
    )

    print("\nResults saved to:", output_path)


if __name__ == "__main__":
    main()