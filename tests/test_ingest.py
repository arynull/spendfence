import json

import pytest

from spendfence.errors import IngestError, PricingError
from spendfence.ingest import ingest_file, parse_codex, parse_openai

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


def test_openai_cached_tokens_not_double_counted():
    openai = parse_openai(
        {"model": "gpt-4o", "usage": {"prompt_tokens": 3000,
         "completion_tokens": 400,
         "prompt_tokens_details": {"cached_tokens": 1200}}}
    )
    assert openai["input_tokens"] == 1800
    assert openai["cache_read"] == 1200

    codex = parse_codex(
        {"model": "gpt-5", "usage": {"input_tokens": 3000,
         "output_tokens": 400, "cached_input_tokens": 1200}}
    )
    assert codex["input_tokens"] == 1800
    assert codex["cache_read"] == 1200


def test_auto_shape_sniffs_each_line(tmp_path):
    log = tmp_path / "log.jsonl"
    log.write_text(
        '{"model": "claude-sonnet-4", "message": {"usage": '
        '{"input_tokens": 100, "output_tokens": 10}}}\n'
        f"{GOOD}\n"
        '{"model": "gpt-4o", "usage": {"input_tokens": 100, '
        '"output_tokens": 10}}\n',
        encoding="utf-8",
    )
    ledger = tmp_path / "ledger.jsonl"

    written, skipped = ingest_file(log, ledger_path=ledger)

    assert (written, skipped) == (3, 0)


def test_unparseable_timestamp_refuses_ingest(tmp_path):
    bad_ts = (
        '{"timestamp": "not-a-date", "model": "gpt-4o", '
        '"usage": {"prompt_tokens": 1000, "completion_tokens": 100}}'
    )
    log = tmp_path / "log.jsonl"
    log.write_text(f"{GOOD}\n{bad_ts}\n{GOOD}\n", encoding="utf-8")
    ledger = tmp_path / "ledger.jsonl"

    with pytest.raises(IngestError, match="line 2: unparseable timestamp"):
        ingest_file(log, ledger_path=ledger)

    assert not ledger.exists() or ledger.read_text(encoding="utf-8") == ""


def test_valid_timestamp_is_kept(tmp_path):
    line = (
        '{"timestamp": "2026-10-02T09:00:00Z", "model": "gpt-4o", '
        '"usage": {"prompt_tokens": 1000, "completion_tokens": 100}}'
    )
    log = tmp_path / "log.jsonl"
    log.write_text(f"{line}\n", encoding="utf-8")
    ledger = tmp_path / "ledger.jsonl"

    written, skipped = ingest_file(log, ledger_path=ledger)

    assert (written, skipped) == (1, 0)
    record = json.loads(ledger.read_text(encoding="utf-8"))
    assert record["ts"] == "2026-10-02T09:00:00Z"
