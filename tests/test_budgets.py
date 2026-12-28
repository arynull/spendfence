import json

import pytest

from spendfence.budgets import list_budgets, normalize_key, set_budget
from spendfence.errors import BudgetError


@pytest.mark.parametrize(
    ("scope", "key"),
    [
        ("day", "not-a-date"),
        ("day", "2026-02-30"),
        ("week", "2021-W53"),  # 2021 has 52 ISO weeks
        ("month", "0000-10"),
    ],
)
def test_impossible_keys_are_rejected(scope, key):
    with pytest.raises(BudgetError):
        normalize_key(scope, key)


@pytest.mark.parametrize(
    ("scope", "key"),
    [("day", "2026-10-11"), ("week", "2026-W41"), ("month", "2026-10")],
)
def test_real_keys_are_kept(scope, key):
    assert normalize_key(scope, key) == key


@pytest.mark.parametrize("cap", ["1e999", "1e30"])
def test_out_of_range_cap_is_a_clean_error(tmp_path, cap):
    path = tmp_path / "budgets.json"

    with pytest.raises(BudgetError, match="out of range"):
        set_budget(path, "global", None, cap)
    assert not path.exists()


def test_out_of_range_cap_in_file_is_a_clean_error(tmp_path):
    path = tmp_path / "budgets.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "budgets": [
                    {
                        "scope": "global",
                        "key": "",
                        "cap_usd": "1e999",
                        "warn_pct": 80,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(BudgetError, match="out of range"):
        list_budgets(path)


@pytest.mark.parametrize(
    "payload",
    [
        {"version": 1, "budget": [{"scope": "global", "key": "", "cap_usd": "1.00"}]},
        {"version": 1},
        {},
        {"version": 2, "budgets": []},
        {
            "version": 1,
            "budgets": [
                {"scope": "global", "key": "", "cap_usd": "1.00", "warn-pct": 10}
            ],
        },
    ],
)
def test_typo_in_budgets_file_is_rejected(tmp_path, payload):
    path = tmp_path / "budgets.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(BudgetError):
        list_budgets(path)


def test_valid_budgets_file_still_loads(tmp_path):
    path = tmp_path / "budgets.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "budgets": [
                    {"scope": "global", "key": "", "cap_usd": "1.00", "warn_pct": 50}
                ],
            }
        ),
        encoding="utf-8",
    )

    budgets = list_budgets(path)
    assert budgets[0]["warn_pct"] == 50
