from app.services.ollama_judge_service import (
    call_faithfulness_judge,
    FaithfulnessError,
)

from app.services.claim_validation_service import (
    validate_claims,
)


def verify_single_claim(
    claim: str,
    retrieved_contexts: list[dict],
) -> dict:
    """
    Verify one atomic claim against retrieved evidence.

    The AI judge's verdict is an estimate, not proof.
    """
    if not claim.strip():
        raise FaithfulnessError("Claim cannot be empty.")

    if not retrieved_contexts:
        raise FaithfulnessError(
            "Retrieved evidence is required."
        )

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

    prompt = f"""You are a strict evidence verification assistant.

Evaluate exactly ONE factual claim using ONLY the
retrieved evidence.

Rules:
1. Do not use outside knowledge.
2. A claim is supported ONLY when the evidence
   explicitly states or logically entails it.
3. If the evidence does not mention or establish
   the claim, use "not_enough_information".
4. If the evidence directly conflicts with the
   claim, use "contradicted".
5. Missing evidence is NOT contradiction.
6. Never invent evidence or quote text that is
   absent from the retrieved passages.
7. Return exactly ONE claim.
8. Return ONLY valid JSON.

Required JSON:
{{
  "claims": [
    {{
      "claim": "The original claim",
      "verdict": "supported",
      "reason": "Brief evidence-based explanation"
    }}
  ]
}}

RETRIEVED EVIDENCE:
{evidence}

CLAIM TO VERIFY:
{claim}

JSON RESPONSE:"""

    result = call_faithfulness_judge(prompt)
    verified = validate_claims(result)

    if len(verified) != 1:
        raise FaithfulnessError(
            "Judge must return exactly one claim."
        )

    return verified[0]
