import json
from decimal import Decimal

import pytest

from spendfence.errors import PricingError
from spendfence.pricing import (
    cost_usd,
    format_usd,
    load_pricing,
    save_pricing,
    user_overrides,
)


def write_pricing(tmp_path, payload):
    path = tmp_path / "pricing.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_typo_field_names_do_not_meter_at_zero(tmp_path):
    path = write_pricing(tmp_path, {"my-model": {"input": 5, "output": 25}})

    with pytest.raises(PricingError, match="unknown field"):
        load_pricing(path)


def test_unknown_field_alongside_valid_ones_is_rejected(tmp_path):
    path = write_pricing(
        tmp_path, {"gpt-4o": {"input_per_1m": 5, "output": 99}}
    )

    with pytest.raises(PricingError, match="unknown field"):
        load_pricing(path)
    with pytest.raises(PricingError, match="unknown field"):
        user_overrides(path)


@pytest.mark.parametrize(
    "payload",
    [
        {"gpt-4o": 5},
        {"gpt-4o": 5, "claude-sonnet-4": {"input_per_1m": 99}},
        {"models": "oops"},
        {
            "models": {"gpt-4o": {"input_per_1m": 99}},
            "claude-sonnet-4": {"input_per_1m": 1},
        },
    ],
)
def test_mistyped_pricing_entry_is_not_dropped_to_defaults(tmp_path, payload):
    path = write_pricing(tmp_path, payload)

    with pytest.raises(PricingError):
        load_pricing(path)
    with pytest.raises(PricingError):
        user_overrides(path)


@pytest.mark.parametrize(
    "payload",
    [
        {"version": 1, "gpt-4o": {"input_per_1m": 99}},
        {"version": 1, "models": {"gpt-4o": {"input_per_1m": 99}}},
        {"models": {"gpt-4o": {"input_per_1m": 99}}},
    ],
)
def test_pricing_wrapper_forms_still_load(tmp_path, payload):
    path = write_pricing(tmp_path, payload)

    assert load_pricing(path)["gpt-4o"]["input_per_1m"] == Decimal(99)


def test_empty_pricing_row_is_rejected(tmp_path):
    path = write_pricing(tmp_path, {"my-model": {}})

    with pytest.raises(PricingError, match="sets no prices"):
        load_pricing(path)


@pytest.mark.parametrize(
    "row", [{"input_per_1m": 5}, {"output_per_1m": 25}, {"cache_read_per_1m": 1}]
)
def test_new_model_missing_a_side_is_rejected(tmp_path, row):
    path = write_pricing(tmp_path, {"my-model": row})

    with pytest.raises(PricingError, match="missing"):
        load_pricing(path)


def test_new_model_cache_defaults_to_input_price(tmp_path):
    path = write_pricing(
        tmp_path, {"my-model": {"input_per_1m": 5, "output_per_1m": 25}}
    )

    table = load_pricing(path)

    assert table["my-model"]["cache_read_per_1m"] == Decimal(5)
    assert table["my-model"]["cache_write_per_1m"] == Decimal(5)
    assert cost_usd("my-model", 1_000_000, 1_000_000, 1_000_000, 0, table=table) == Decimal(
        "35.000000"
    )


def test_partial_override_keeps_shipped_defaults(tmp_path):
    path = write_pricing(tmp_path, {"gpt-4o": {"input_per_1m": 5}})

    table = load_pricing(path)

    assert table["gpt-4o"]["input_per_1m"] == Decimal(5)
    assert table["gpt-4o"]["output_per_1m"] == Decimal("10.0")


@pytest.mark.parametrize("name", ["GPT-4O", "gpt-4o-2024-11-20", "openai.gpt-4o"])
def test_partial_override_under_variant_name_keeps_defaults(tmp_path, name):
    path = write_pricing(tmp_path, {name: {"input_per_1m": 5}})

    table = load_pricing(path)

    assert table[name]["output_per_1m"] == Decimal("10.0")
    assert cost_usd(name, 1_000_000, 1_000_000, table=table) == Decimal("15.000000")


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), "NaN", "Infinity"])
def test_non_finite_price_is_rejected(tmp_path, bad):
    path = write_pricing(
        tmp_path, {"my-model": {"input_per_1m": bad, "output_per_1m": 25}}
    )

    with pytest.raises(PricingError, match="finite"):
        load_pricing(path)


@pytest.mark.parametrize("price", ["1e999", "1e-999"])
def test_out_of_range_price_is_not_saved(tmp_path, price):
    path = tmp_path / "pricing.json"

    with pytest.raises(PricingError, match="out of range"):
        save_pricing(
            path,
            {"my-model": {"input_per_1m": Decimal(price), "output_per_1m": 1}},
        )
    assert not path.exists()


def test_out_of_range_amount_is_a_clean_error():
    with pytest.raises(PricingError, match="out of range"):
        format_usd(Decimal("1e999"))
