import json

from spendfence import cli, ledger


def test_padded_session_label_still_hits_its_cap(tmp_path, monkeypatch):
    monkeypatch.setenv("SPENDFENCE_DATA_DIR", str(tmp_path))
    log = tmp_path / "log.jsonl"
    log.write_text(
        '{"model": "gpt-4o", "usage": {"prompt_tokens": 1000000,'
        ' "completion_tokens": 0}}\n',
        encoding="utf-8",
    )

    assert cli.main(["ingest", str(log), "--session", " nightly "]) == 0
    record = json.loads((tmp_path / "ledger.jsonl").read_text(encoding="utf-8"))
    assert record["session"] == "nightly"

    assert (
        cli.main(
            ["budget", "set", "--scope", "session", "--key", "nightly", "--cap", "1.00"]
        )
        == 0
    )
    assert cli.main(["check", "--session", "nightly"]) == 2
    assert cli.main(["check", "--session", " nightly "]) == 2


def test_existing_padded_ledger_label_still_counts(tmp_path, monkeypatch):
    monkeypatch.setenv("SPENDFENCE_DATA_DIR", str(tmp_path))
    ledger.append_record(
        tmp_path / "ledger.jsonl",
        ts="2026-10-02T09:00:00Z",
        session=" nightly ",
        project=" web ",
        model="gpt-4o",
        input_tokens=1000000,
        output_tokens=0,
        cache_read=0,
        cache_write=0,
        cost_usd="2.50",
    )

    assert (
        cli.main(
            ["budget", "set", "--scope", "project", "--key", "web", "--cap", "1.00"]
        )
        == 0
    )
    assert cli.main(["check", "--project", "web"]) == 2
    assert cli.main(["check", "--project", " web "]) == 2
