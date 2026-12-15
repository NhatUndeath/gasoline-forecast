import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def prices():
    return pd.read_csv(ROOT / "data" / "prices.csv")


@pytest.fixture(scope="session")
def weekly_features():
    return pd.read_csv(ROOT / "data" / "weekly_features.csv", parse_dates=["week_end"]).set_index("week_end")


@pytest.fixture(scope="session")
def ocr_words():
    """Raw OCR words per release image, keyed by the image name (e.g. 2026-12-10_1500)."""
    out = {}
    for line in (ROOT / "data" / "ocr.jsonl").read_text(encoding="utf-8").splitlines():
        o = json.loads(line)
        out[Path(o["file"].replace("\\", "/")).stem] = o["words"] or []
    return out


@pytest.fixture(scope="session")
def weekly_from_prices(prices):
    """Weekly series rebuilt independently from prices.csv: the price in effect each Sunday 23:59."""
    adj = pd.DataFrame({"at": pd.to_datetime(prices.date + " " + prices.time), "price": prices.price_vnd})
    sundays = pd.DataFrame({"at": pd.date_range("2025-01-05 23:59", "2026-12-13 23:59", freq="W-SUN")})
    w = pd.merge_asof(sundays, adj, on="at", direction="backward")
    return w.set_index(w["at"].dt.normalize())["price"]
