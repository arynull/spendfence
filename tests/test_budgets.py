import pytest

from spendfence.budgets import normalize_key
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
