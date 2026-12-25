from spendfence.ledger import validate_record

RECORD = {
    "ts": "2026-10-02T09:00:00Z",
    "session": "s",
    "project": "p",
    "model": "gpt-4o",
    "input_tokens": 1000,
    "output_tokens": 100,
    "cache_read": 0,
    "cache_write": 0,
    "cost_usd": "0.003500",
}


def test_validate_record_accepts_iso_timestamp():
    assert validate_record(RECORD) == []


def test_validate_record_flags_unparseable_timestamp():
    reasons = validate_record({**RECORD, "ts": "not-a-date"})
    assert reasons == ["field 'ts' is not an ISO 8601 timestamp"]


def test_validate_record_flags_non_finite_cost():
    reasons = validate_record({**RECORD, "cost_usd": "NaN"})
    assert reasons == ["ledger field cost_usd must be a finite number, got 'NaN'"]
