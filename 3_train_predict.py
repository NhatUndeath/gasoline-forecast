"""Step 3 - Preprocess, train Decision Tree / K-NN / Random Forest, predict January 2027.

Preprocessing
  1. Turn the price adjustments into a WEEKLY series: the price in effect every Sunday.
  2. Two model setups:
       level  : features = the 3 previous weekly prices,  target = this week's price
       change : features = the 3 previous weekly changes, target = this week's change
                (predicted price = last week's price + predicted change)
     Note: 3 changes are computed from 4 previous prices, and each setup has its own
     tuned setting, so this compares two ways of building the model, not the target alone.
  3. Split by time, no shuffling:
       train      : weeks up to 31/05/2026
       validation : 01/06/2026 - 31/08/2026  -> used to pick each model's setting and framing
       test       : weeks after 31/08/2026   -> final score (these weeks were seen in
                                                earlier trials, so the score is exploratory)
     Baseline to beat: "next week's price = this week's price".
Then each model's framing + setting with the best validation score is refit on all
weeks and forecasts week by week up to 31/01/2027.
"""
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeRegressor

N = 3  # weeks of history

# 1. weekly series ---------------------------------------------------------------
adj = pd.read_csv("data/prices.csv")
adj["at"] = pd.to_datetime(adj.date + " " + adj.time)
price = adj.set_index("at").price_vnd
sundays = pd.date_range("2025-01-05 23:59", "2026-12-13 23:59", freq="W-SUN")
weekly = pd.Series([price[price.index <= s].iloc[-1] for s in sundays], index=sundays.normalize())

# 2. features for both framings --------------------------------------------------
change = weekly.diff()
data = pd.DataFrame({"price": weekly, "last_price": weekly.shift(1), "change": change})
for k in range(1, N + 1):
    data[f"price_lag_{k}"] = weekly.shift(k)
    data[f"change_lag_{k}"] = change.shift(k)
data = data.dropna()
data.to_csv("data/weekly_features.csv", index_label="week_end")
FEATURES = {"level": [f"price_lag_{k}" for k in range(1, N + 1)],
            "change": [f"change_lag_{k}" for k in range(1, N + 1)]}
TARGET = {"level": "price", "change": "change"}


def to_price(framing, rows, pred):
    return pred if framing == "level" else rows.last_price.values + pred


# 3. split -----------------------------------------------------------------------
train = data[data.index <= "2026-05-31"]
val = data[(data.index > "2026-05-31") & (data.index <= "2026-08-31")]
dev = data[data.index <= "2026-08-31"]  # train + validation
test = data[data.index > "2026-08-31"]
print(f"weeks - train: {len(train)}, validation: {len(val)}, test: {len(test)}")

# each model and the settings tried on the validation weeks
GRID = {
    "Decision Tree": [(f"max_depth={d}", lambda d=d: DecisionTreeRegressor(max_depth=d, random_state=0))
                      for d in (2, 3, 4, 5)],
    "K-NN": [(f"k={k}", lambda k=k: make_pipeline(StandardScaler(), KNeighborsRegressor(n_neighbors=k)))
             for k in (3, 5, 10, 15)],
    "Random Forest": [(f"min_samples_leaf={m}",
                       lambda m=m: RandomForestRegressor(n_estimators=300, min_samples_leaf=m, random_state=0))
                      for m in (1, 3, 5, 10)],
}

# 4. pick the setting on validation, then score once on test -------------------
rows = [{"model": "Baseline (no change)", "framing": "-", "setting": "-",
         "val_mae": mean_absolute_error(val.price, val.last_price),
         "test_mae": mean_absolute_error(test.price, test.last_price), "make": None}]
test_pred = {}
for name, options in GRID.items():
    for framing in ("level", "change"):
        X, y = FEATURES[framing], TARGET[framing]
        scores = []
        for setting, make in options:
            m = make().fit(train[X], train[y])
            scores.append((mean_absolute_error(val.price, to_price(framing, val, m.predict(val[X]))), setting, make))
        val_mae, setting, make = min(scores, key=lambda s: s[0])
        m = make().fit(dev[X], dev[y])
        pred = to_price(framing, test, m.predict(test[X]))
        test_pred[(name, framing)] = pred
        rows.append({"model": name, "framing": framing, "setting": setting, "val_mae": val_mae,
                     "test_mae": mean_absolute_error(test.price, pred), "make": make})
res = pd.DataFrame(rows)
res.drop(columns="make").round(0).to_csv("model_results.csv", index=False)
print("\nMAE in VND per litre (setting chosen on validation; test weeks seen in earlier trials):")
print(res.drop(columns="make").round(0).to_string(index=False))

# 5. forecast to January 2027: each model with the framing that won on VALIDATION -
best = res[res.model != "Baseline (no change)"].sort_values("val_mae").groupby("model").head(1)
future = pd.date_range("2026-12-20", "2027-01-31", freq="W-SUN")
forecast = pd.DataFrame(index=future)
for r in best.itertuples():
    X, y = FEATURES[r.framing], TARGET[r.framing]
    m = r.make().fit(data[X], data[y])
    prices, changes = list(weekly.iloc[-N:]), list(change.iloc[-N:])
    for week in future:
        lags = (prices if r.framing == "level" else changes)[::-1][:N]  # most recent first
        step = m.predict(pd.DataFrame([lags], columns=X))[0]
        new = step if r.framing == "level" else prices[-1] + step
        changes.append(new - prices[-1])
        prices.append(new)
        forecast.loc[week, f"{r.model} ({r.framing})"] = round(new, -1)
forecast.index.name = "week_end"
forecast.to_csv("forecast_jan2027.csv")
print("\nForecast, VND per litre (each week ends on Sunday):\n", forecast.astype(int).to_string())
jan = forecast[forecast.index >= "2027-01-01"].mean().round(-1).astype(int)
print("\nJanuary 2027 average:", jan.to_dict())

# 6. plot: test check + forecast ------------------------------------------------
fig, ax = plt.subplots(figsize=(11, 4.8))
recent = weekly[weekly.index >= "2026-06-01"]
ax.plot(recent.index, recent.values, color="#191919", lw=2, label="Actual weekly price")
colors = {"Decision Tree": "#f47230", "K-NN": "#00b894", "Random Forest": "#6a4ce2"}
for r in best.itertuples():
    col = f"{r.model} ({r.framing})"
    ax.plot(test.index, test_pred[(r.model, r.framing)], color=colors[r.model], lw=1.2, ls="--")
    ax.plot([weekly.index[-1], *future], [weekly.iloc[-1], *forecast[col]], color=colors[r.model], lw=2,
            marker="o", ms=4, label=f"{col}: test MAE {r.test_mae:.0f}, Jan 2027 avg {jan[col]:,}")
ax.axvline(test.index[0], color="#999999", lw=1)
ax.text(test.index[0], recent.min(), " test weeks (dashed = model)", va="bottom", color="#666666", fontsize=9)
ax.axvspan(pd.Timestamp("2027-01-01"), pd.Timestamp("2027-01-31"), color="#eeeeee", zorder=0)
ax.text(pd.Timestamp("2027-01-03"), recent.max(), "Jan 2027", va="top", color="#666666", fontsize=9)
ax.set_title(f"E10 RON 95-III Region 1 - forecast to January 2027 "
             f"(baseline 'no change' test MAE {res.iloc[0].test_mae:.0f})", loc="left")
ax.set_ylabel("VND per litre")
ax.legend(frameon=False, fontsize=9, loc="upper left", bbox_to_anchor=(0, 0.93))
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig("forecast.png", dpi=150)
print("saved forecast.png")
