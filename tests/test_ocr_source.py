"""Check every OCR price in data/prices.csv against the raw OCR output in data/ocr.jsonl.

The table row is rebuilt here with its own simple code (not imported from 1_collect_data.py), so a
parsing bug in the collector would show up as a mismatch.
"""


def table_rows(words):
    rows = []
    for w in sorted(words, key=lambda w: w["y"]):
        if rows and abs(rows[-1][0] - w["y"]) < 8:
            rows[-1][1].append(w)
        else:
            rows.append([w["y"], [w]])
    return [" ".join(x["t"] for x in sorted(r[1], key=lambda x: x["x"])) for r in rows]


def vn(n):
    """20410 -> '20.410' (Vietnamese thousands separator, as printed in the price table)."""
    return f"{n:,}".replace(",", ".")


def test_every_ocr_price_has_raw_ocr_output(prices, ocr_words):
    ocr_rows = prices[prices.method == "OCR"]
    keys = (ocr_rows.date + "_" + ocr_rows.time.str.replace(":", "")).tolist()
    missing = [k for k in keys if not ocr_words.get(k)]
    assert not missing


def test_ocr_price_is_in_the_image_with_matching_region_2_price(prices, ocr_words):
    """Region 2 price = Region 1 x 1.02, rounded down to 10 VND, on the same table row.

    Finding both numbers on one row confirms the value was read from the right row and column.
    """
    bad = []
    for r in prices[prices.method == "OCR"].itertuples():
        rows = table_rows(ocr_words[f"{r.date}_{r.time.replace(':', '')}"])
        region1, region2 = vn(r.price_vnd), vn(r.price_vnd * 102 // 1000 * 10)
        if not any(region1 in t and region2 in t for t in rows):
            bad.append((r.date, r.price_vnd))
    assert not bad
