import pytest

from app.assessment.log_failures import classify_log_failure
from app.schemas.enums import FailureDomain


@pytest.mark.parametrize(
    ("message", "domain"),
    [
        ("consumer expected STRING stop_key; got INTEGER", FailureDomain.SCHEMA_CONTRACT),
        ("Import rejected: required field item_class missing", FailureDomain.SCHEMA_CONTRACT),
        (
            "service principal denied SELECT on finance.daily_totals",
            FailureDomain.AUTHORIZATION,
        ),
        (
            "manifest fetch timed out while blob-store-west reported unavailable",
            FailureDomain.API_DEPENDENCY,
        ),
        (
            "deployment blocked: approval revision does not match requested revision rev-104",
            FailureDomain.CONFIGURATION,
        ),
    ],
)
def test_classifies_generic_operational_error_phrasing(message, domain):
    classification = classify_log_failure(message)

    assert classification is not None
    assert classification[0] == domain
