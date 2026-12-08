
import json
import os
from urllib import error, request

from app.services.claim_identity_service import (
    claims_have_same_identity,
)

from app.services.ai_claim_extraction_service import (
    extract_atomic_claims,
)

from app.services.claim_verification_service import (
    verify_single_claim,
)

from app.services.ollama_judge_service import (
    FaithfulnessError,
)

from app.services.extraction_safeguard_service import (
    assess_empty_extraction,
)

from app.services.numerical_audit_service import (
    audit_numerical_consistency,
)


OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://127.0.0.1:11434",
).rstrip("/")

JUDGE_MODEL = os.getenv(
    "OLLAMA_JUDGE_MODEL",
    "qwen2.5:1.5b",
)

VALID_VERDICTS = {
    "supported",
    "contradicted",
    "not_enough_information",
}


def build_faithfulness_prompt(
    answer: str,
    retrieved_contexts: list[dict],
) -> str:
    passages = []

    for index, context in enumerate(
        retrieved_contexts,
        start=1,
    ):
        source_id = context.get(
            "vector_id",
            context.get("id", f"source_{index}"),
        )

        passages.append(
            f"[{source_id}]\n{context['text']}"
        )

    evidence = "\n\n".join(passages)

    return f"""You are an evidence verification assistant.

Your task is to evaluate whether an AI-generated
answer is supported by the retrieved evidence.

Instructions:
1. Split the generated answer into ATOMIC factual claims.
2. Each claim must contain only ONE independently
   verifiable factual assertion.
3. If a sentence contains multiple assertions joined
   by "and", "but", commas, or other conjunctions,
   separate them into individual claims.
4. Do not combine a supported assertion with an
   unsupported assertion.
5. Ignore citation markers such as [chunk_1].
6. Evaluate each atomic claim using ONLY the
   retrieved evidence. Do not use outside knowledge.
7. A claim is "supported" ONLY when the evidence
   explicitly states or logically entails the
   entire claim.
8. A claim is "contradicted" when the evidence
   explicitly conflicts with it.
9. A claim is "not_enough_information" when the
   evidence does not establish whether it is true.
10. Missing evidence is NOT a contradiction.
11. Do not invent facts or evidence.
12. Evaluate at most 10 factual claims.
13. If there are no factual claims, return an empty list.
14. Return ONLY valid JSON without markdown fences.

Important example:
Evidence: "Students must maintain 75% attendance."
Answer: "Students need 75% attendance and must
pay a 5000 rupee penalty."

Correct claims:
- "Students need 75% attendance" -> supported
- "Students must pay a 5000 rupee penalty"
  -> not_enough_information

The attendance requirement does NOT establish
that any penalty exists.

Required JSON structure:
{{
  "claims": [
    {{
      "claim": "The factual statement",
      "verdict": "supported",
      "reason": "Brief evidence-based explanation"
    }}
  ]
}}

RETRIEVED EVIDENCE:
{evidence}

GENERATED ANSWER:
{answer}

JSON RESPONSE:"""


def call_faithfulness_judge(
    prompt: str,
) -> dict:
    payload = {
        "model": JUDGE_MODEL,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0,
            "num_predict": 700,
            "num_ctx": 3072,
        },
    }

    body = json.dumps(payload).encode("utf-8")

    http_request = request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=body,
        headers={
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with request.urlopen(
            http_request,
            timeout=180,
        ) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )

    except error.HTTPError as exc:
        raise FaithfulnessError(
            f"Ollama judge returned HTTP {exc.code}."
        ) from exc

    except (error.URLError, TimeoutError) as exc:
        raise FaithfulnessError(
            "Cannot connect to the local Ollama judge."
        ) from exc

    except (ValueError, UnicodeDecodeError) as exc:
        raise FaithfulnessError(
            "Ollama returned invalid response JSON."
        ) from exc

    raw_response = result.get("response", "")

    try:
        parsed = json.loads(raw_response)

    except (TypeError, ValueError) as exc:
        raise FaithfulnessError(
            "Judge output is not valid JSON."
        ) from exc

    if not isinstance(parsed, dict):
        raise FaithfulnessError(
            "Judge output must be a JSON object."
        )

    return parsed


def validate_claims(
    judge_result: dict,
) -> list[dict]:
    claims = judge_result.get("claims")

    if not isinstance(claims, list):
        raise FaithfulnessError(
            "Judge response must contain a claims list."
        )

    if len(claims) > 10:
        raise FaithfulnessError(
            "Judge returned more than 10 claims."
        )

    validated = []

    for item in claims:
        if not isinstance(item, dict):
            raise FaithfulnessError(
                "Each claim must be an object."
            )

        claim = item.get("claim")
        verdict = item.get("verdict")
        reason = item.get("reason")

        if not isinstance(claim, str) or not claim.strip():
            raise FaithfulnessError(
                "Each claim needs nonempty text."
            )

        if verdict not in VALID_VERDICTS:
            raise FaithfulnessError(
                f"Invalid claim verdict: {verdict}"
            )

        if not isinstance(reason, str) or not reason.strip():
            raise FaithfulnessError(
                "Each claim needs an explanation."
            )

        validated.append(
            {
                "claim": claim.strip(),
                "verdict": verdict,
                "reason": reason.strip(),
            }
        )

    return validated


def evaluate_faithfulness(
    generated_answer: str,
    retrieved_contexts: list[dict],
) -> dict:
    answer = generated_answer.strip()

    if not answer:
        return {
            "faithfulness_score": None,
            "supported_claims": 0,
            "contradicted_claims": 0,
            "unverifiable_claims": 0,
            "total_claims": 0,
            "claims": [],
            "numerical_audit": audit_numerical_consistency(
                answer,
                [],
            ),
        }

    if not retrieved_contexts:
        raise FaithfulnessError(
            "Retrieved evidence is required."
        )

    atomic_claims = extract_atomic_claims(answer)

    extraction_assessment = assess_empty_extraction(
        answer,
        atomic_claims,
    )

    if extraction_assessment["requires_review"]:
        raise FaithfulnessError(
            extraction_assessment["reason"]
        )

    numerical_audit = audit_numerical_consistency(
        answer,
        atomic_claims,
    )

    claims = []

    for claim in atomic_claims:
        verified = verify_single_claim(
            claim,
            retrieved_contexts,
        )

        if not claims_have_same_identity(
            claim,
            verified["claim"],
        ):
            raise FaithfulnessError(
                "Judge modified the original claim."
            )

        verified["claim"] = claim

        claims.append(verified)

    total = len(claims)

    supported = sum(
        item["verdict"] == "supported"
        for item in claims
    )

    contradicted = sum(
        item["verdict"] == "contradicted"
        for item in claims
    )

    unverifiable = sum(
        item["verdict"] == "not_enough_information"
        for item in claims
    )

    score = (
        round(supported / total, 4)
        if total > 0
        else None
    )

    return {
        "faithfulness_score": score,
        "supported_claims": supported,
        "contradicted_claims": contradicted,
        "unverifiable_claims": unverifiable,
        "total_claims": total,
        "claims": claims,
        "numerical_audit": numerical_audit,
    }

from app.services.question_aware_extraction_service import (
    extract_question_aware_claims,
)

from app.services.extraction_integrity_service import (
    assess_extraction_integrity,
    normalize_text,
)

from app.services.extraction_safeguard_service import (
    KNOWN_CONVERSATIONAL_RESPONSES,
)

from app.services.question_aware_safeguard_service import (
    ABSTENTION_RESPONSES,
)

from app.services.abstention_service import (
    assess_abstention,
)


def evaluate_contextual_faithfulness(
    question: str,
    generated_answer: str,
    retrieved_contexts: list[dict],
) -> dict:

    if not isinstance(question, str) or not question.strip():
        raise FaithfulnessError(
            "A nonempty question is required."
        )

    if not isinstance(generated_answer, str):
        raise FaithfulnessError(
            "Generated answer must be a string."
        )

    question = question.strip()
    answer = generated_answer.strip()

    recognized_responses = (
        KNOWN_CONVERSATIONAL_RESPONSES
        | ABSTENTION_RESPONSES
    )

    recognized_nonfactual = (
        normalize_text(answer)
        in recognized_responses
    )

    abstention_analysis = assess_abstention(
        question=question,
        answer=answer,
        retrieved_contexts=retrieved_contexts,
    )

    if (
        not answer
        or recognized_nonfactual
        or abstention_analysis["is_full_abstention"]
    ):

        atomic_claims = []

        extraction_method = (
            "deterministic_abstention_detection"
            if abstention_analysis["is_full_abstention"]
            and not recognized_nonfactual
            and bool(answer)
            else "deterministic_nonfactual_detection"
        )

    else:

        if not retrieved_contexts:
            raise FaithfulnessError(
                "Retrieved evidence is required."
            )

        extraction_target = (
            abstention_analysis["substantive_text"]
            if abstention_analysis["is_partial_abstention"]
            else answer
        )

        atomic_claims = extract_question_aware_claims(
            question,
            extraction_target,
        )

        extraction_method = (
            "question_aware_atomic_claim_extraction"
        )

    integrity = assess_extraction_integrity(
        question,
        answer,
        atomic_claims,
    )

    claims = []

    for claim in atomic_claims:

        verified = verify_single_claim(
            claim,
            retrieved_contexts,
        )

        if not claims_have_same_identity(
            claim,
            verified["claim"],
        ):
            raise FaithfulnessError(
                "Judge modified the original claim."
            )

        validated = validate_claims(
            {"claims": [verified]}
        )[0]

        validated["claim"] = claim

        claims.append(validated)

    total = len(claims)

    supported = sum(
        item["verdict"] == "supported"
        for item in claims
    )

    contradicted = sum(
        item["verdict"] == "contradicted"
        for item in claims
    )

    unverifiable = sum(
        item["verdict"] == "not_enough_information"
        for item in claims
    )

    score = (
        round(supported / total, 4)
        if total
        else None
    )

    return {
        "method": "contextual_faithfulness_v2",
        "extraction_method": extraction_method,
        "question_aware": True,
        "question_used_as_evidence": False,
        "faithfulness_score": score,
        "supported_claims": supported,
        "contradicted_claims": contradicted,
        "unverifiable_claims": unverifiable,
        "total_claims": total,
        "claims": claims,
        "numerical_audit": integrity["numerical_audit"],
        "extraction_integrity": integrity,
        "abstention_analysis": abstention_analysis,
        "requires_review": integrity["requires_review"],
        "limitations": [
            "Claim extraction is not guaranteed to be complete.",
            "Evidence verification uses a local language model.",
            "Passing integrity checks does not establish factual equivalence.",
            "Faithfulness does not establish overall answer correctness.",
            "Calculated scores remain provisional.",
        ],
    }