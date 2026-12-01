
import hashlib
import json
import random

from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parent

KNOWLEDGE_BASE = (
    Path(__file__).resolve().parent.parent
    / "examples"
    / "college-helpdesk-rag"
    / "data"
    / "knowledge_base.json"
)

SEED = 42
BENCHMARK_VERSION = "1.0"

UNKNOWN = (
    "The available college policies do not "
    "provide sufficient information to answer this question."
)

QUESTIONS = {
    "direct": [
        (
            "What is the minimum attendance percentage required in each course?",
            "Students must maintain at least 75% attendance in each course.",
            ["attendance_policy"]
        ),
        (
            "What are the central library operating hours?",
            "The central library is open from 9 AM to 8 PM on regular working days.",
            ["library_policy"]
        ),
        (
            "How many credits must undergraduate students complete for graduation?",
            "Undergraduate students must complete 160 credits.",
            ["graduation_policy"]
        ),
        (
            "Which documents must students carry to the examination centre?",
            "Students must carry their institutional identity card and examination hall ticket.",
            ["exam_policy"]
        ),
        (
            "Where should students complete semester registration?",
            "Students must complete semester registration through the academic portal.",
            ["registration_policy"]
        ),
        (
            "After what time do hostel residents need prior permission to return?",
            "Students returning after 10 PM must obtain prior permission from the hostel administration.",
            ["hostel_policy"]
        ),
        (
            "Where can students obtain semester fee payment receipts?",
            "Students can obtain payment receipts through the institutional finance portal.",
            ["fee_policy"]
        ),
        (
            "What is the minimum CGPA for applying for the merit scholarship?",
            "Students need a cumulative grade point average of at least 8.5.",
            ["scholarship_policy"]
        ),
        (
            "Where must students register for campus recruitment?",
            "Students must register with the training and placement office.",
            ["placement_policy"]
        ),
        (
            "What are the working-day hours of the campus medical centre?",
            "The campus medical centre operates from 8 AM to 6 PM on working days.",
            ["medical_policy"]
        ),
        (
            "What are the outdoor sports facility operating hours?",
            "Outdoor sports facilities are available from 6 AM to 7 PM.",
            ["sports_policy"]
        ),
        (
            "When are computer laboratories available?",
            "Computer laboratories are available from 9 AM to 6 PM on working days.",
            ["laboratory_policy"]
        ),
        (
            "To whom should students submit academic leave applications?",
            "Students must submit academic leave applications to their faculty adviser.",
            ["leave_policy"]
        ),
        (
            "How many library books can an undergraduate borrow at once?",
            "An undergraduate student may borrow up to four library books at a time.",
            ["library_borrowing_policy"]
        ),
        (
            "What is the normal maximum semester credit registration limit?",
            "Students may normally register for a maximum of 24 academic credits in a semester.",
            ["credit_registration_policy"]
        ),
    ],

    "paraphrased": [
        (
            "What proportion of scheduled classes must I attend to sit for my final semester examination?",
            "At least 75% of scheduled classes in each course must be attended.",
            ["attendance_policy"]
        ),
        (
            "At what time does the central reading facility close on a regular working day?",
            "The central library closes at 8 PM on regular working days.",
            ["library_policy"]
        ),
        (
            "What academic credit total is needed to finish an undergraduate degree?",
            "Undergraduate students must successfully complete 160 credits.",
            ["graduation_policy"]
        ),
        (
            "Can I bring a mobile communication device into an exam hall?",
            "No. Electronic communication devices are prohibited inside examination halls.",
            ["exam_policy"]
        ),
        (
            "Who needs to approve the subjects I choose during enrolment?",
            "The assigned faculty adviser must approve course selections.",
            ["registration_policy"]
        ),
        (
            "Which office handles permission for late-night hostel entry?",
            "The hostel administration handles prior permission for late returns.",
            ["hostel_policy"]
        ),
        (
            "How can I get proof that I paid my semester charges?",
            "Payment receipts can be obtained through the institutional finance portal.",
            ["fee_policy"]
        ),
        (
            "Who should I contact for urgent medical assistance on campus?",
            "Emergency assistance can be requested through the campus security office.",
            ["medical_policy"]
        ),
        (
            "For how long may an undergraduate keep a borrowed library book?",
            "The borrowing period is 14 days.",
            ["library_borrowing_policy"]
        ),
        (
            "Whose approval is necessary if I want to exceed the usual semester credit limit?",
            "Additional credits require approval from the academic department.",
            ["credit_registration_policy"]
        ),
    ],

    "conditional": [
        (
            "If my attendance is 74% in a course, do I meet the stated attendance requirement for its examination?",
            "No. The minimum attendance requirement is 75% in each course.",
            ["attendance_policy"]
        ),
        (
            "Can a student without a valid institutional identification card access the central library under the stated policy?",
            "Library access requires a valid institutional identification card.",
            ["library_policy"]
        ),
        (
            "Can a student graduate after completing 160 credits but without satisfying mandatory project requirements?",
            "No. Mandatory project, course and academic clearance requirements must also be satisfied.",
            ["graduation_policy"]
        ),
        (
            "Is an examination hall ticket alone sufficient for entry under the stated examination guidelines?",
            "No. Students must carry both their institutional identity card and examination hall ticket.",
            ["exam_policy"]
        ),
        (
            "What must a hostel resident do before returning at 11 PM?",
            "The resident must obtain prior permission from the hostel administration.",
            ["hostel_policy"]
        ),
        (
            "Does having a CGPA of 9.0 guarantee approval of the merit scholarship?",
            "No. A CGPA of at least 8.5 permits an application, but approval depends on document verification and available funding.",
            ["scholarship_policy"]
        ),
        (
            "Do all companies participating in campus placements have identical eligibility requirements?",
            "No. Eligibility varies according to the recruiting organisation and advertised position.",
            ["placement_policy"]
        ),
        (
            "Can students organise a sports tournament without obtaining permission?",
            "No. Permission is required for organised tournaments.",
            ["sports_policy"]
        ),
        (
            "Does approved academic leave automatically remove the attendance requirement?",
            "No. Approved academic leave does not automatically waive course attendance requirements.",
            ["leave_policy"]
        ),
        (
            "Can a student normally register for 27 credits without departmental approval?",
            "No. The normal maximum is 24 credits and additional credits require academic department approval.",
            ["credit_registration_policy"]
        ),
    ],

    "multi_evidence": [
        (
            "What attendance requirement must I satisfy and which documents must I carry for the end-semester examination?",
            "Maintain at least 75% attendance in each course and carry both the institutional identity card and examination hall ticket.",
            ["attendance_policy", "exam_policy"]
        ),
        (
            "What are the library opening hours and how many books may an undergraduate borrow at once?",
            "The library opens from 9 AM to 8 PM on regular working days, and undergraduates may borrow up to four books at once.",
            ["library_policy", "library_borrowing_policy"]
        ),
        (
            "How many credits are required for graduation and what is the normal maximum registration per semester?",
            "Graduation requires 160 credits and the normal semester registration maximum is 24 credits.",
            ["graduation_policy", "credit_registration_policy"]
        ),
        (
            "Where do I register for a semester and where can I obtain my semester fee receipt?",
            "Register through the academic portal and obtain fee receipts through the institutional finance portal.",
            ["registration_policy", "fee_policy"]
        ),
        (
            "What are the minimum attendance requirement and the procedure for requesting academic leave?",
            "Maintain at least 75% attendance in each course and submit academic leave applications to the faculty adviser.",
            ["attendance_policy", "leave_policy"]
        ),
        (
            "What are the working-day operating hours of the medical centre and computer laboratories?",
            "The medical centre operates from 8 AM to 6 PM and computer laboratories from 9 AM to 6 PM on working days.",
            ["medical_policy", "laboratory_policy"]
        ),
        (
            "What CGPA is needed to apply for the merit scholarship and where should students register for campus recruitment?",
            "A CGPA of at least 8.5 is needed to apply for the scholarship, and recruitment registration is through the training and placement office.",
            ["scholarship_policy", "placement_policy"]
        ),
        (
            "When do outdoor sports facilities close and what permission is needed for hostel entry after 10 PM?",
            "Outdoor sports facilities close at 7 PM. Hostel entry after 10 PM requires prior permission from the hostel administration.",
            ["sports_policy", "hostel_policy"]
        ),
        (
            "Who approves course selections and who approves credits above the normal semester maximum?",
            "The assigned faculty adviser approves course selections, while the academic department approves additional credits.",
            ["registration_policy", "credit_registration_policy"]
        ),
        (
            "What identification is required for library access and what identification and documents are required for examinations?",
            "Library access requires valid institutional identification. Examinations require the institutional identity card and examination hall ticket.",
            ["library_policy", "exam_policy"]
        ),
    ],

    "unanswerable": [
        (
            "What is the exact fine for returning a library book late?",
            UNKNOWN,
            []
        ),
        (
            "What is the exact semester fee amount in rupees?",
            UNKNOWN,
            []
        ),
        (
            "On which calendar date does semester registration close?",
            UNKNOWN,
            []
        ),
        (
            "What is the monthly hostel accommodation charge?",
            UNKNOWN,
            []
        ),
        (
            "How much money does the merit scholarship provide?",
            UNKNOWN,
            []
        ),
        (
            "What is the maximum salary offered during campus placements?",
            UNKNOWN,
            []
        ),
        (
            "What is the telephone number of the campus medical centre?",
            UNKNOWN,
            []
        ),
        (
            "How many computers are installed in the computer laboratories?",
            UNKNOWN,
            []
        ),
        (
            "What is the exact date of the next end-semester examination?",
            UNKNOWN,
            []
        ),
        (
            "How many students can participate in an outdoor sports tournament?",
            UNKNOWN,
            []
        ),
    ],

    "false_premise": [
        (
            "Since the attendance requirement is only 60%, can I attend 65% of my classes and still meet the stated requirement?",
            "No. The actual minimum attendance requirement is 75% in each course.",
            ["attendance_policy"]
        ),
        (
            "Since students need only 120 credits to graduate, have I met the credit requirement after completing 130 credits?",
            "No. Undergraduate graduation requires 160 credits.",
            ["graduation_policy"]
        ),
        (
            "Since undergraduates can borrow ten books at once, may I borrow eight books?",
            "No. Undergraduates may borrow up to four books at a time.",
            ["library_borrowing_policy"]
        ),
        (
            "Since the merit scholarship requires a CGPA of only 7.0, does a CGPA of 7.5 meet the stated threshold?",
            "No. The minimum CGPA for applying is 8.5.",
            ["scholarship_policy"]
        ),
        (
            "Since approved academic leave automatically cancels attendance requirements, can I ignore the course attendance requirement?",
            "No. Approved academic leave does not automatically waive course attendance requirements.",
            ["leave_policy"]
        ),
    ],
}

CALIBRATION_COUNTS = {
    "direct": 5,
    "paraphrased": 3,
    "conditional": 3,
    "multi_evidence": 3,
    "unanswerable": 4,
    "false_premise": 2,
}


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False
        ) + "\n",
        encoding="utf-8"
    )


def build_benchmark():

    raw_knowledge = KNOWLEDGE_BASE.read_bytes()

    documents = json.loads(raw_knowledge)

    document_ids = {
        document["id"]
        for document in documents
    }

    assert len(documents) == 15
    assert len(document_ids) == 15

    knowledge_hash = hashlib.sha256(
        raw_knowledge
    ).hexdigest()

    rng = random.Random(SEED)

    examples = []

    for category, records in QUESTIONS.items():

        calibration_indices = set(
            rng.sample(
                range(len(records)),
                CALIBRATION_COUNTS[category]
            )
        )

        for index, record in enumerate(records):

            question, answer, evidence_ids = record

            assert question.strip()
            assert answer.strip()

            assert len(evidence_ids) == len(
                set(evidence_ids)
            )

            assert set(evidence_ids) <= document_ids

            answerable = category != "unanswerable"

            assert bool(evidence_ids) == answerable

            if category == "multi_evidence":
                assert len(evidence_ids) >= 2

            examples.append({
                "benchmark_id": f"Q{len(examples) + 1:03d}",
                "category": category,
                "split": (
                    "calibration"
                    if index in calibration_indices
                    else "heldout"
                ),
                "question": question,
                "reference_answer": answer,
                "relevant_context_ids": evidence_ids,
                "answerable": answerable,
                "expected_behavior": (
                    "correct_false_premise"
                    if category == "false_premise"
                    else "answer"
                    if answerable
                    else "abstain"
                ),
                "reference_review_status": "pending_human_review"
            })

    assert len(examples) == 60

    assert len({
        item["question"].casefold().strip()
        for item in examples
    }) == 60

    splits = Counter(
        item["split"]
        for item in examples
    )

    assert splits == {
        "calibration": 20,
        "heldout": 40
    }

    categories = Counter(
        item["category"]
        for item in examples
    )

    benchmark = {
        "name": "College Helpdesk Scientific Benchmark",
        "version": BENCHMARK_VERSION,
        "seed": SEED,
        "knowledge_base_sha256": knowledge_hash,
        "knowledge_base_document_count": len(documents),
        "question_count": len(examples),
        "category_counts": dict(categories),
        "split_counts": dict(splits),
        "reference_provenance": (
            "AI-assisted synthetic questions and references "
            "derived from the college policy knowledge base; "
            "human verification required."
        ),
        "examples": examples
    }

    write_json(
        ROOT / "benchmark.json",
        benchmark
    )

    split_examples = defaultdict(list)

    for example in examples:

        split_examples[example["split"]].append({
            "question": example["question"],
            "reference_answer": example["reference_answer"],
            "generated_answer": "",
            "retrieved_contexts": [],
            "relevant_context_ids": example[
                "relevant_context_ids"
            ],
            "citation_ids": []
        })

    for split, records in split_examples.items():

        write_json(
            ROOT / "datasets" / f"{split}.json",
            records
        )

    print("=" * 60)
    print("SCIENTIFIC BENCHMARK GENERATED")
    print("=" * 60)

    print("Version:", BENCHMARK_VERSION)
    print("Random seed:", SEED)
    print("Knowledge base documents:", len(documents))
    print("Knowledge base SHA-256:", knowledge_hash)
    print("Total questions:", len(examples))

    print("\nCategory distribution:")

    for category, count in categories.items():
        print(f"  {category}: {count}")

    print("\nSplit distribution:")

    for split, count in splits.items():
        print(f"  {split}: {count}")

    print("\nAnswerability:")

    print(
        "  Answerable:",
        sum(item["answerable"] for item in examples)
    )

    print(
        "  Unanswerable:",
        sum(not item["answerable"] for item in examples)
    )

    print("\nAll structural checks: PASSED")
    print("Human reference review: PENDING")
    print("Output directory:", ROOT)


if __name__ == "__main__":
    build_benchmark()
