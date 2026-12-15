"""Step 2 - Plot the price trend from data/prices.csv -> trend.png"""
import matplotlib.pyplot as plt
import pandas as pd

df = pd.read_csv("data/prices.csv", parse_dates=["date"])

fig, ax = plt.subplots(figsize=(11, 4.5))
ax.step(df.date, df.price_vnd, where="post", color="#257de0", lw=2)
switch = df[df["product"] == "E10 RON 95-III"].date.min()
ax.axvline(switch, color="#999999", ls="--", lw=1)
ax.text(switch, df.price_vnd.max(), "  from here: E10 RON 95-III\n  (mineral RON 95-III no longer sold)",
        va="top", fontsize=9, color="#666666")
ax.set_title(f"Petrolimex RON 95-III, Region 1 - {len(df)} price adjustments, 2025-2026", loc="left")
ax.set_ylabel("VND per litre")
ax.grid(axis="y", color="#eeeeee")
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig("trend.png", dpi=150)
print("saved trend.png")
