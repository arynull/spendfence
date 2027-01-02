import json

import pytest

from spendfence.errors import IngestError, PricingError
from spendfence.ingest import (
    ingest_file,
    parse_claude_code,
    parse_codex,
    parse_generic,
    parse_openai,
)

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


VENDOR = '{"engine": "gpt-4o", "usage": {"in": 1000, "out": 100}}'


@pytest.mark.parametrize(
    "field_map",
    [
        "inputs=usage.in,outputs=usage.out,model=engine",
        "inputs=usage.in,output=usage.out,model=engine",
        "input=usage.in,output=usage.out,cached=usage.cached",
        "model=engine",
        "cache_read=usage.cached",
        "input=usage.in,input=usage.other,output=usage.out",
        {"inputs": "usage.in", "output": "usage.out"},
        {"input": "", "output": "usage.out"},
    ],
)
def test_invalid_field_map_is_refused(tmp_path, field_map):
    log = tmp_path / "vendor.log"
    log.write_text(f"{VENDOR}\n", encoding="utf-8")
    ledger = tmp_path / "ledger.jsonl"

    with pytest.raises(IngestError, match="field map"):
        ingest_file(log, shape="generic", field_map=field_map, ledger_path=ledger)

    assert not ledger.exists() or ledger.read_text(encoding="utf-8") == ""


def test_field_map_without_generic_shape_is_refused(tmp_path):
    log = tmp_path / "log.jsonl"
    log.write_text(f"{GOOD}\n", encoding="utf-8")

    with pytest.raises(IngestError, match="only applies to the generic shape"):
        ingest_file(
            log,
            field_map="input=usage.in,output=usage.out",
            ledger_path=tmp_path / "ledger.jsonl",
        )


def test_generic_field_map_still_meters(tmp_path):
    log = tmp_path / "vendor.log"
    log.write_text(f"{VENDOR}\n", encoding="utf-8")
    ledger = tmp_path / "ledger.jsonl"

    written, skipped = ingest_file(
        log,
        shape="generic",
        field_map="input=usage.in,output=usage.out,model=engine",
        ledger_path=ledger,
    )

    assert (written, skipped) == (1, 0)
    record = json.loads(ledger.read_text(encoding="utf-8"))
    assert record["input_tokens"] == 1000
    assert record["output_tokens"] == 100


def test_input_only_field_map_still_meters(tmp_path):
    log = tmp_path / "vendor.log"
    log.write_text(f"{VENDOR}\n", encoding="utf-8")

    written, skipped = ingest_file(
        log,
        shape="generic",
        field_map={"input": "usage.in", "model": "engine"},
        ledger_path=tmp_path / "ledger.jsonl",
    )

    assert (written, skipped) == (1, 0)


def test_junk_token_count_is_skipped_not_metered_as_zero(tmp_path):
    junk = (
        '{"model": "gpt-4o", "usage": '
        '{"prompt_tokens": "lots", "completion_tokens": 100}}'
    )
    log = tmp_path / "log.jsonl"
    log.write_text(f"{GOOD}\n{junk}\n{GOOD}\n", encoding="utf-8")
    ledger = tmp_path / "ledger.jsonl"
    errors = []

    written, skipped = ingest_file(log, ledger_path=ledger, errors_out=errors)

    assert (written, skipped) == (2, 1)
    assert errors == ["line 2: no readable token usage"]
    records = [json.loads(line) for line in ledger.read_text().splitlines()]
    assert [record["input_tokens"] for record in records] == [1000, 1000]


def test_utf8_bom_does_not_drop_the_first_record(tmp_path):
    log = tmp_path / "log.jsonl"
    log.write_bytes(b"\xef\xbb\xbf" + f"{GOOD}\n{GOOD}\n".encode())
    ledger = tmp_path / "ledger.jsonl"

    written, skipped = ingest_file(log, ledger_path=ledger)

    assert (written, skipped) == (2, 0)
    assert len(ledger.read_text(encoding="utf-8").splitlines()) == 2


def test_junk_cache_count_makes_the_line_unreadable():
    claude = parse_claude_code(
        {"message": {"model": "claude-sonnet-4", "usage": {
            "input_tokens": 1000, "output_tokens": 100,
            "cache_read_input_tokens": "lots"}}}
    )
    assert claude is None

    generic = parse_generic(
        {"engine": "gpt-4o", "usage": {"in": "lots", "out": 100}},
        {"input": "usage.in", "output": "usage.out", "model": "engine"},
    )
    assert generic is None
