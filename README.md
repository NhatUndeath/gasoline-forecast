# Forecasting the Petrolimex E10 RON 95-III price (Region 1) for January 2027

Author: Minh Nhat Pham (student ID 26227494). This is evidence for UTS Assessment 3 (Professional
Practice in Computing), Goal 4.

**How this repository was made:** the analysis was done on 13/12/2026 without version control.
The first commit (15/12/2026) is a snapshot of those files. Every later change is in its own
commit or pull request.

The project has 3 scripts. Run them in order:

| Step | Script | Output |
|---|---|---|
| 1. Collect data | `1_collect_data.py` | `data/prices.csv` |
| 2. Plot the trend | `2_plot_trend.py` | `trend.png` |
| 3. Preprocess + train + forecast | `3_train_predict.py` | `model_results.csv`, `forecast.png`, `forecast_jan2027.csv` |

```
pip install -r requirements.txt
python 1_collect_data.py   # Windows only (OCR); downloads ~37 MB of images
python 2_plot_trend.py
python 3_train_predict.py
```

Step 1 needs Windows and internet access. Steps 2 and 3 only need `data/prices.csv`, which is in the repository.

### Tests

```
pip install -r requirements.txt
python -m pytest -v
```

The tests in `tests/` check four things:

- the data file is consistent;
- each OCR price appears in the raw OCR output (`data/ocr.jsonl`) for that release;
- the weekly series and train/validation/test split have no overlap or look-ahead;
- re-running step 3 reproduces `model_results.csv` and `forecast_jan2027.csv`.

GitHub Actions runs the tests on every push and pull request (`.github/workflows/tests.yml`).

## 1. Data: `data/prices.csv`

There is one row per Petrolimex price adjustment: **113 rows**, from 02/01/2025 to 10/12/2026.

| Column | Meaning |
|---|---|
| `date`, `time` | When the new price starts |
| `price_vnd` | Region 1 retail price, VND per litre |
| `product` | `RON 95-III` up to 28/05/2026, then `E10 RON 95-III` |
| `method` | `OCR`, or how the value was entered by hand |
| `source_url` | The Petrolimex press release |

- **Source:** Petrolimex press releases. The price table is an image, so the script reads it with the
  Windows built-in OCR (`ocr.ps1`).
- **Values entered by hand:** 7 releases had no table image that OCR could read. Their values
  are in the `MANUAL` list in `1_collect_data.py`:
  - 4 were read from the release images (for one release, its second image; the first is a logo).
  - 3 were derived from the Ministry of Industry and Trade (MOIT) ceiling price, rounded down to
    10 VND, which is how Petrolimex sets its price.
- **Checks:**
  - The 2025 rows matched an earlier, separately checked collection of the same releases (54/54).
    That earlier collection is not in this repository, so this check cannot be repeated from it.
  - For every 2026 OCR row, Region 2 = Region 1 × 1.02, rounded down to 10 VND (57/57).
    `tests/test_ocr_source.py` repeats this check on the raw OCR words in `data/ocr.jsonl`.
- **Not included:** the downloaded release images (`data/img/`, ~37 MB). Step 1 downloads them again.
- **Product change:** mineral RON 95-III stopped being sold after 28/05/2026, and only
  E10 RON 95-III is sold now. The series therefore continues with E10 RON 95-III.
  While both were sold, E10 was usually 100–600 VND cheaper (up to ~2,400 VND during the March 2026 spike).

## 2. Trend: `trend.png`

- **2025:** the price was stable, between 18,850 and 21,500.
- **March 2026:** a sharp spike, to a peak of 33,840 on 24/03.
- **October 2026:** a second rise to about 28,000.
- **December 2026:** back to about 18,700.

## 3. Preprocessing and models: `3_train_predict.py`

1. **Weekly series:** the price in effect every Sunday (98 usable weeks).
2. **Two model setups:**
   - *level*: features = the 3 previous weekly prices, target = this week's price.
   - *change*: features = the 3 previous weekly changes, target = this week's change.
     Predicted price = last week's price + predicted change.

   The setups do not hold the same information: 3 changes are computed from 4 previous prices.
   Each setup also has its own tuned setting. So this compares two ways of building the model;
   it does not show that switching the target alone causes the difference.
3. **Time split, no shuffling:**
   - train: weeks up to 31/05/2026 (70 weeks)
   - validation: 01/06–31/08/2026 (13 weeks), used to pick each model's setting
     (tree depth, k, leaf size) and framing
   - test: the 15 weeks after 31/08/2026, used for the final score. These same weeks were
     already looked at in earlier trials, so the test score is exploratory, not a fully
     independent check.
4. **Comparison:** every model is compared with a baseline, "next week = this week".
   The score is MAE in VND per litre. All results are in `model_results.csv`.

| Model | Framing | Setting (picked on validation) | Validation MAE | Test MAE |
|---|---|---|---|---|
| Baseline (no change) | – | – | 719 | 1,031 |
| Decision Tree | level | max_depth=4 | 1,139 | 1,848 |
| Decision Tree | change | max_depth=5 | 712 | 1,270 |
| K-NN (scaled) | level | k=15 | 947 | 2,083 |
| **K-NN (scaled)** | **change** | **k=10** | **702** | **964** |
| Random Forest | level | min_samples_leaf=1 | 950 | 1,436 |
| Random Forest | change | min_samples_leaf=1 | 787 | 1,143 |

- **The change setup scored better than the level setup** for all three models, on both validation and test (see the caveat in step 2).
- **Only K-NN (change) beats the baseline on test**, by about 7%. Decision Tree and
  Random Forest are worse than the baseline.

### Forecast for January 2027 (`forecast_jan2027.csv`)

The forecast is for **E10 RON 95-III**, the product sold since 04/06/2026. Each model uses the change setup, which won on validation, and is refit on all weeks.

| Model | Average January 2027 price (VND/litre) |
|---|---|
| Baseline (no change) | 18,730 |
| Decision Tree | 18,900 |
| K-NN | 19,210 |
| Random Forest | 19,120 |

All three models expect a small rise from 18,730 on 10/12/2026 (the last adjustment in the data) to about **19,000 VND/litre**.

## Limitations

- **Barely better than "no change":** only K-NN beats the baseline on test, and only by about 7%.
  The ranking rests on 13 validation and 15 test weeks, so it could change with other periods.
- **Forecast uncertainty:** the test MAE is about 1,000 VND/litre. This is the average one-week-ahead
  error on the test weeks. It is **not** a ±1,000 VND prediction interval, and no interval was
  computed. The January forecast is 3–7 weeks ahead, and each predicted week feeds the next, so
  its error is likely to be larger. Prices follow world oil prices, which these models do not see.
- **Test weeks were seen before:** the 15 test weeks were looked at during earlier trials, so the test
  MAE is exploratory. A fully independent check needs weeks after 13/12/2026.
- **Why level is worse is not established.** It is not because the test prices were new to
  the models: training already includes higher prices (up to 33,840 in March 2026).
- **Product change:** the series changes product on 04/06/2026 (see above).
- **OCR needs Windows:** the OCR step uses the Windows OCR engine.
