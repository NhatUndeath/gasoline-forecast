"""Check the weekly series, lag features and the time split used by 3_train_predict.py.

The weekly series is rebuilt here independently (with pandas.merge_asof) from data/prices.csv.
"""
import pandas as pd

TRAIN_END, VAL_END = "2026-05-31", "2026-08-31"  # as documented in README and 3_train_predict.py
N = 3


def test_weekly_price_is_the_price_in_effect_each_sunday(weekly_features, weekly_from_prices):
    expected = weekly_from_prices.loc[weekly_features.index]
    assert (weekly_features.price.values == expected.values).all()


def test_weeks_are_consecutive_sundays(weekly_features):
    idx = weekly_features.index
    assert (idx.day_of_week == 6).all()
    assert (idx.to_series().diff().dropna() == pd.Timedelta(days=7)).all()
    assert len(idx) == 98


def check_lags(f, full):
    """Each lag must equal the value from k weeks before, so no feature contains its own target."""
    change = full.diff()
    for k in range(1, N + 1):
        assert (f[f"price_lag_{k}"].values == full.shift(k).loc[f.index].values).all()
        assert (f[f"change_lag_{k}"].values == change.shift(k).loc[f.index].values).all()
    assert (f.last_price == f.price_lag_1).all()
    assert (f.change == f.price - f.last_price).all()


def test_features_only_use_earlier_weeks(weekly_features, weekly_from_prices):
    check_lags(weekly_features, weekly_from_prices)


def test_split_is_chronological_and_complete(weekly_features):
    idx = weekly_features.index
    train = idx[idx <= TRAIN_END]
    val = idx[(idx > TRAIN_END) & (idx <= VAL_END)]
    test = idx[idx > VAL_END]
    assert (len(train), len(val), len(test)) == (70, 13, 15)  # numbers stated in README
    assert train.max() < val.min() and val.max() < test.min()
    assert len(train) + len(val) + len(test) == len(idx)


def test_baseline_scores_match_model_results(weekly_features):
    """Recompute the 'no change' baseline MAE and compare with the committed model_results.csv."""
    from conftest import ROOT

    f = weekly_features
    val = f[(f.index > TRAIN_END) & (f.index <= VAL_END)]
    test = f[f.index > VAL_END]
    results = pd.read_csv(ROOT / "model_results.csv").set_index("model")
    base = results.loc["Baseline (no change)"]
    assert round((val.price - val.last_price).abs().mean()) == base.val_mae
    assert round((test.price - test.last_price).abs().mean()) == base.test_mae
