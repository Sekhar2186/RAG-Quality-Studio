
import pytest

from app.services.claim_identity_service import (
    claims_have_same_identity,
)


@pytest.mark.parametrize(
    "original, returned",
    [
        ("The clinic opens at 9 AM.",
         "The clinic opens at 9 AM"),

        ("The clinic opens at 9 AM.",
         "  The clinic opens at 9 AM.  "),

        ("The clinic opens at 9 AM.",
         "The clinic  opens at 9 AM."),

        ("Alice manages Bob.",
         "Alice manages Bob."),
    ],
)
def test_preserved_claim_identity(original, returned):
    assert claims_have_same_identity(original, returned) is True


@pytest.mark.parametrize(
    "original, returned",
    [
        ("The laptop costs 35000 rupees.",
         "The laptop costs 45000 rupees."),

        ("Photography is not permitted.",
         "Photography is permitted."),

        ("Alice manages Bob.",
         "Bob manages Alice."),

        ("The package weighs 2.5 kilograms.",
         "The package weighs 25 kilograms."),

        ("Some employees work remotely.",
         "All employees work remotely."),

        ("The clinic opens at 9 AM.",
         "The clinic opens at 11 AM."),

        ("The office is closed.",
         "The office is open."),

        ("Photography is permitted.",
         "Photography is allowed."),

        ("Alice manages Bob.", ""),

        ("", ""),
    ],
)
def test_modified_claim_identity(original, returned):
    assert claims_have_same_identity(original, returned) is False
