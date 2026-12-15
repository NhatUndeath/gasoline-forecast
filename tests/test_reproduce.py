"""Re-run 3_train_predict.py in a clean folder and compare with the committed results.

This shows that the numbers in README, model_results.csv and forecast_jan2027.csv come from the
committed code and data, with the versions in requirements.txt.
"""
import os
import shutil
import subprocess
import sys

import pandas as pd
import pytest

from conftest import ROOT
from test_split_and_features import check_lags


@pytest.fixture(scope="module")
def rerun(tmp_path_factory):
    work = tmp_path_factory.mktemp("rerun")
    (work / "data").mkdir()
    shutil.copy(ROOT / "data" / "prices.csv", work / "data" / "prices.csv")
    shutil.copy(ROOT / "3_train_predict.py", work)
    env = {**os.environ, "MPLBACKEND": "Agg"}
    out = subprocess.run([sys.executable, "3_train_predict.py"], cwd=work, env=env,
                         capture_output=True, text=True, timeout=600)
    assert out.returncode == 0, out.stderr
    return work, out.stdout


def test_split_sizes_printed(rerun):
    _, stdout = rerun
    assert "weeks - train: 70, validation: 13, test: 15" in stdout


@pytest.mark.parametrize("name", ["model_results.csv", "forecast_jan2027.csv", "data/weekly_features.csv"])
def test_outputs_match_committed_files(rerun, name):
    work, _ = rerun
    new = pd.read_csv(work / name)
    old = pd.read_csv(ROOT / name)
    pd.testing.assert_frame_equal(new, old)


def test_rerun_features_only_use_earlier_weeks(rerun, weekly_from_prices):
    """The same look-ahead check as in test_split_and_features, on the features the script makes now."""
    work, _ = rerun
    f = pd.read_csv(work / "data" / "weekly_features.csv", parse_dates=["week_end"]).set_index("week_end")
    check_lags(f, weekly_from_prices)
