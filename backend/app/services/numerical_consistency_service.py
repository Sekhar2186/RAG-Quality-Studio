import re
from decimal import Decimal


SUPPORTED_UNITS = (
    r"kg|mg|g|km|cm|mm|m|ml|l|"
    r"gb|mb|tb|kb|hz|khz|mhz|ghz|"
    r"ms|s|hrs|min"
)

NUMBER_PATTERN = re.compile(
    r"(?<![\w.,])"
    r"[+-]?"
    r"(?:"
    r"\d{1,2}(?:,\d{2})+,\d{3}"
    r"|\d{1,3}(?:,\d{3})+"
    r"|\d+"
    r")"
    r"(?:\.\d+)?"
    r"(?:[eE][+-]?\d+)?"
    r"(?="
    r"(?:" + SUPPORTED_UNITS + r")\b"
    r"|[^\w.,]"
    r"|[.,](?![\d.,])"
    r"|$"
    r")"
    r"|"
    r"(?<![\w.,])"
    r"[+-]?\.\d+"
    r"(?:[eE][+-]?\d+)?"
    r"(?![\w]|\.\d|,\d)",
    re.IGNORECASE,
)


def extract_numerical_values(text: str) -> list[Decimal]:
    if not isinstance(text, str):
        raise ValueError("Text must be a string.")

    normalized_text = text.replace("−", "-")

    values = []

    for match in NUMBER_PATTERN.finditer(normalized_text):
        raw_value = match.group()
        normalized_value = raw_value.replace(",", "")

        values.append(Decimal(normalized_value))

    return values
