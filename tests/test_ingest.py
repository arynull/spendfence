import pytest

from spendfence.errors import PricingError
from spendfence.ingest import ingest_file

GOOD = '{"model": "gpt-4o", "usage": {"prompt_tokens": 1000, "completion_tokens": 100}}'
BAD = '{"model": "no-such-model", "usage": {"prompt_tokens": 1000, "completion_tokens": 100}}'


def test_failed_ingest_writes_nothing(tmp_path):
    log = tmp_path / "log.jsonl"
    log.write_text(f"{GOOD}\n{BAD}\n{GOOD}\n", encoding="utf-8")
    ledger = tmp_path / "ledger.jsonl"

    with pytest.raises(PricingError):
        ingest_file(log, ledger_path=ledger)

    assert not ledger.exists() or ledger.read_text(encoding="utf-8") == ""


def test_ingest_writes_every_record(tmp_path):
    log = tmp_path / "log.jsonl"
    log.write_text(f"{GOOD}\n{GOOD}\n", encoding="utf-8")
    ledger = tmp_path / "ledger.jsonl"

    written, skipped = ingest_file(log, ledger_path=ledger)

    assert (written, skipped) == (2, 0)
    assert len(ledger.read_text(encoding="utf-8").splitlines()) == 2
