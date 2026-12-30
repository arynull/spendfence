from spendfence.cli import main
from spendfence.ledger import (
    GENESIS,
    PAYLOAD_FIELDS,
    canonical_json,
    record_digest,
    validate_record,
    verify,
)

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


def _write_ledger(path, records):
    prev = GENESIS
    lines = []
    for record in records:
        payload = {field: record[field] for field in PAYLOAD_FIELDS}
        stored = {**payload, "prev_hash": prev, "hash": record_digest(prev, payload)}
        prev = stored["hash"]
        lines.append(canonical_json(stored))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_verify_accepts_valid_record(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    _write_ledger(ledger, [RECORD])
    assert verify(ledger) == (True, -1)


def test_verify_rejects_invalid_record_with_recomputed_hash(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    _write_ledger(ledger, [RECORD, {**RECORD, "cost_usd": "-4.500000"}])
    assert verify(ledger) == (False, 1)
    _write_ledger(ledger, [{**RECORD, "ts": "not-a-date"}])
    assert verify(ledger) == (False, 0)


def test_check_refuses_invalid_record_with_recomputed_hash(tmp_path, monkeypatch):
    monkeypatch.setenv("SPENDFENCE_DATA_DIR", str(tmp_path))
    _write_ledger(
        tmp_path / "ledger.jsonl",
        [{**RECORD, "cost_usd": "5.000000"}, {**RECORD, "cost_usd": "-4.500000"}],
    )
    assert main(["check", "--verbose"]) == 3
    assert main(["verify"]) == 3
