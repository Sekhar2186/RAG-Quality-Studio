
import re


def split_atomic_claims(answer: str) -> list[str]:
    """
    Extract simple claims from sentences containing
    a shared subject and two verb phrases.

    This is a limited rule-based prototype.
    """
    answer = answer.strip()

    if not answer:
        return []

    sentences = re.split(r"(?<=[.!?])\s+", answer)
    claims = []

    for sentence in sentences:
        sentence = sentence.strip().rstrip(".!?")

        if not sentence:
            continue

        parts = re.split(
            r"\s+and\s+",
            sentence,
            flags=re.IGNORECASE,
        )

        if len(parts) == 1:
            claims.append(sentence)
            continue

        first_part = parts[0].strip()
        claims.append(first_part)

        subject_match = re.match(
            r"^((?:The|A|An)\s+\w+)\s+",
            first_part,
            flags=re.IGNORECASE,
        )

        subject = (
            subject_match.group(1)
            if subject_match
            else None
        )

        for part in parts[1:]:
            part = part.strip()

            if not part:
                continue

            if subject:
                claims.append(f"{subject} {part}")
            else:
                claims.append(part)

    return claims
