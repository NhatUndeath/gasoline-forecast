"""Integrity checks on data/prices.csv, the cleaned input of every later step."""
import ast
import re

import pandas as pd

from conftest import ROOT

E10 = "E10 RON 95-III"
MINERAL = "RON 95-III"


def manual_entries():
    """Read the MANUAL dict from 1_collect_data.py without running the script (it downloads data)."""
    tree = ast.parse((ROOT / "1_collect_data.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "MANUAL":
            return ast.literal_eval(node.value)
    raise AssertionError("MANUAL not found in 1_collect_data.py")


def test_columns(prices):
    assert list(prices.columns) == ["date", "time", "price_vnd", "product", "method", "source_url"]
    assert prices.notna().all().all(), "no empty cells"


def test_one_row_per_adjustment_in_time_order(prices):
    at = pd.to_datetime(prices.date + " " + prices.time, format="%Y-%m-%d %H:%M")
    assert at.is_unique
    assert at.is_monotonic_increasing
    assert prices.source_url.is_unique, "each press release is used once"
    assert prices.source_url.str.startswith("https://www.petrolimex.com.vn/ndi/thong-cao-bao-chi/").all()


def test_covers_2025_2026(prices):
    years = pd.to_datetime(prices.date).dt.year
    assert set(years) == {2025, 2026}
    assert prices.date.min() <= "2025-01-15"


def test_no_long_gap_between_adjustments(prices):
    # Petrolimex normally adjusts every week. A gap of more than two weeks would point to a missed
    # release. (The longest gap, 08/10 to 22/10/2026, is exactly 14 days.)
    at = pd.to_datetime(prices.date + " " + prices.time)
    assert at.diff().dt.days.max() <= 14


def test_prices_are_plausible_vnd_per_litre(prices):
    p = prices.price_vnd
    assert (p % 10 == 0).all(), "Petrolimex prices are rounded down to 10 VND"
    assert p.between(10_000, 50_000).all()
    # No single adjustment moves the price by more than 25% (the March 2026 steps were < 20%).
    assert (p.pct_change().abs().dropna() < 0.25).all()


def test_single_switch_from_mineral_to_e10(prices):
    assert set(prices["product"]) == {MINERAL, E10}
    is_e10 = (prices["product"] == E10).astype(int)
    assert is_e10.is_monotonic_increasing, "once the series moves to E10 it never goes back"
    assert prices[prices["product"] == MINERAL].date.max() == "2026-05-28"
    assert prices[prices["product"] == E10].date.min() == "2026-06-04"


def test_manual_values_match_the_script_and_readme(prices):
    manual = manual_entries()
    by_key = prices.set_index(prices.date + " " + prices.time)
    for key, (price, product, how) in manual.items():
        row = by_key.loc[key]
        assert (row.price_vnd, row["product"], row.method) == (price, product, how), key
    hand = prices[prices.method != "OCR"]
    assert len(hand) == len(manual) == 7
    # README: 4 read from the release images, 3 derived from the MOIT ceiling price
    from_ceiling = hand[hand.method.str.startswith("MOIT ceiling")]
    assert len(from_ceiling) == 3
    assert len(hand) - len(from_ceiling) == 4
    for row in from_ceiling.itertuples():
        ceiling = int(re.search(r"ceiling ([\d,]+)", row.method).group(1).replace(",", ""))
        assert row.price_vnd == ceiling // 10 * 10, "rounded down to 10 VND"
