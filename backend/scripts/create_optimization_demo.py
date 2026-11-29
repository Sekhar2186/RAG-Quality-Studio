import json

from pathlib import Path


CASES = [
    {
        "id": "attendance",

        "question": (
            "What is the minimum attendance requirement?"
        ),

        "reference": "75 percent",

        "evidence": (
            "Students must maintain a minimum "
            "attendance of 75 percent."
        ),

        "bad_answer": "60 percent",

        "failure": "retrieval",
    },
    {
        "id": "library",

        "question": (
            "When does the library close?"
        ),

        "reference": "8 PM",

        "evidence": (
            "The college library closes at 8 PM."
        ),

        "bad_answer": "10 PM",

        "failure": "generation",
    },
    {
        "id": "exam",

        "question": (
            "What is the examination registration deadline?"
        ),

        "reference": "December 10",

        "evidence": (
            "The examination registration deadline "
            "is December 10."
        ),

        "bad_answer": "December 20",

        "failure": "retrieval",
    },
    {
        "id": "hostel",

        "question": (
            "What is the monthly hostel fee?"
        ),

        "reference": "5000 rupees",

        "evidence": (
            "The monthly hostel fee is 5000 rupees."
        ),

        "bad_answer": "5000 rupees",

        "failure": "citation",
    },
    {
        "id": "office",

        "question": (
            "When does the administrative office open?"
        ),

        "reference": "9 AM",

        "evidence": (
            "The administrative office opens at 9 AM."
        ),

        "bad_answer": "9 AM",

        "failure": "none",
    },
    {
        "id": "books",

        "question": (
            "How many books can a student borrow?"
        ),

        "reference": "3 books",

        "evidence": (
            "A student may borrow up to 3 books."
        ),

        "bad_answer": "5 books",

        "failure": "generation",
    },
]


def build_trace(
    case,
    optimized,
):

    context_id = (
        f"policy-{case['id']}"
    )

    contexts = [
        {
            "id": context_id,
            "text": case["evidence"],
        }
    ]

    answer = case["reference"]

    citations = [context_id]

    if not optimized:

        answer = case["bad_answer"]

        if case["failure"] == "retrieval":

            contexts = [
                {
                    "id": (
                        f"irrelevant-{case['id']}"
                    ),

                    "text": (
                        "The college sports ground "
                        "is available for practice."
                    ),
                }
            ]

        elif case["failure"] == "citation":

            citations = [
                "nonexistent-policy"
            ]

    return {
        "question": case["question"],

        "generated_answer": answer,

        "reference_answer": (
            case["reference"]
        ),

        "retrieved_contexts": contexts,

        "citation_ids": citations,

        "relevant_context_ids": [
            context_id
        ],

        "generation_time_seconds": None,

        "metadata": {
            "benchmark_id": case["id"],

            "synthetic_demo": True,
        },
    }


def build_dataset(optimized):

    return {
        "source_name": (
            "College RAG - Optimized"
            if optimized
            else "College RAG - Baseline"
        ),

        "metadata": {
            "dataset_type": (
                "synthetic_controlled_demo"
            ),

            "benchmark_version": "1.0",
        },

        "traces": [
            build_trace(
                case,
                optimized,
            )
            for case in CASES
        ],
    }


def main():

    project_root = (
        Path(__file__)
        .resolve()
        .parents[2]
    )

    samples = project_root / "samples"

    samples.mkdir(
        parents=True,
        exist_ok=True,
    )

    datasets = [
        (
            "optimization_baseline.json",
            False,
        ),
        (
            "optimization_improved.json",
            True,
        ),
    ]

    for filename, optimized in datasets:

        path = samples / filename

        payload = build_dataset(
            optimized
        )

        path.write_text(
            json.dumps(
                payload,
                indent=2,
            ),
            encoding="utf-8",
        )

        print(
            f"Created: {path}"
        )

        print(
            f"Traces: {len(payload['traces'])}"
        )


if __name__ == "__main__":

    main()