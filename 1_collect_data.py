"""Step 1 - Collect Petrolimex RON 95-III Region 1 prices (2025-2026) into data/prices.csv

Source: Petrolimex press releases "Petrolimex dieu chinh gia xang dau tu ... ngay ..."
(https://www.petrolimex.com.vn/ndi/thong-cao-bao-chi.html).
The price table is an image, so we read it with the Windows built-in OCR (ocr.ps1).

Note: mineral RON 95-III was sold until 28/05/2026. From 04/06/2026 Petrolimex only
sells E10 RON 95-III (later called "E10 RON 95 Muc 3"), so after that date we use it.
"""
import io
import json
import re
import subprocess
from pathlib import Path

import pandas as pd
import requests
from PIL import Image

BASE = "https://www.petrolimex.com.vn"
IMG = Path("data/img")
IMG.mkdir(parents=True, exist_ok=True)
HEAD = {"User-Agent": "Mozilla/5.0"}

# Releases whose price table is missing or unreadable on the website.
# Value = Region 1 price checked by hand (see README for each source).
MANUAL = {
    "2025-02-01 15:00": (21000, "RON 95-III", "read by eye from the release image"),
    "2025-03-06 15:00": (20400, "RON 95-III", "MOIT ceiling 20,402 rounded down to 10 VND"),
    "2025-03-13 15:00": (19640, "RON 95-III", "MOIT ceiling 19,649 rounded down to 10 VND"),
    "2025-04-03 15:00": (20910, "RON 95-III", "MOIT ceiling 20,919 rounded down to 10 VND"),
    "2025-11-27 15:00": (20000, "RON 95-III", "read from the 2nd image (1st image is a logo)"),
    "2026-10-01 15:00": (27180, "E10 RON 95-III", "read by eye from the release image"),
    "2026-11-19 15:00": (19100, "E10 RON 95-III", "read by eye from the release image"),
}


def get(url):
    return requests.get(url, headers=HEAD, timeout=30)


# 1. list the price-adjustment releases of 2025-2026 ----------------------------
releases = {}
for page in range(1, 16):
    url = f"{BASE}/ndi/thong-cao-bao-chi{'' if page == 1 else f'/{page}'}.html"
    for href, title in re.findall(r'<a[^>]+href="(/ndi/thong-cao-bao-chi/[^"]+)"[^>]*>([^<]+)</a>', get(url).text):
        m = re.search(r"từ\s+(\d+)\s*giờ\s*(\d*).*?ngày\s+(\d+)[.\-](\d+)[.\-](\d{4})", title)
        if "điều chỉnh giá" in title and m and m.group(5) in ("2025", "2026"):
            hh, mm, d, mo, y = m.groups()
            at = pd.Timestamp(int(y), int(mo), int(d)) + pd.Timedelta(hours=int(hh), minutes=int(mm or 0))
            key = at.strftime("%Y-%m-%d %H:%M")  # "24 gio ngay 26" becomes 00:00 on the 27th
            releases[key] = BASE + href
print("releases found:", len(releases))

# 2. download the first image after "muc gia moi" (= the retail price table) ------
for key, url in releases.items():
    out = IMG / (key.replace(":", "").replace(" ", "_") + ".png")
    if out.exists() or key in MANUAL:
        continue
    html = get(url).text
    body = html[html.find("mức giá mới"):]
    src = re.search(r'src="(//files\.petrolimex\.com\.vn/[^"]+)"', body)
    if src:
        Image.open(io.BytesIO(get("https:" + src.group(1)).content)).convert("RGB").save(out)

# 3. OCR all images with Windows OCR -----------------------------------------------
files = sorted(IMG.glob("*.png"))
Path("data/ocr_list.txt").write_text("\n".join(str(f.resolve()) for f in files), encoding="utf-8")
subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "ocr.ps1",
                "data/ocr_list.txt", str(Path("data/ocr.jsonl").resolve())], check=True)


def text_rows(words):
    """Group OCR words into table rows by their vertical position."""
    rows = []
    for w in sorted(words, key=lambda w: w["y"]):
        if rows and abs(rows[-1][0] - w["y"]) < 8:
            rows[-1][1].append(w)
        else:
            rows.append([w["y"], [w]])
    return [" ".join(x["t"] for x in sorted(r[1], key=lambda x: x["x"])) for r in rows]


def ron95_iii(rows):
    """Return (price_region1, product) from the RON 95 grade III row."""
    found = {}
    for t in rows:
        grade3 = re.search(r"95\s*-?\s*(III|111|Ill|lll)\b", t) or re.search(r"95\s+M\S*\s*3\b", t)
        nums = [int(n.replace(".", "")) for n in re.findall(r"\b\d{2}\.\d{3}\b", t)]
        if grade3 and len(nums) >= 2 and 0 < nums[-1] - nums[-2] < 1000:  # region 2 > region 1
            product = "E10 RON 95-III" if re.search(r"E[1I][0O]", t) else "RON 95-III"
            found.setdefault(product, nums[-2])
    for product in ("RON 95-III", "E10 RON 95-III"):  # mineral first, E10 after the switch
        if product in found:
            return found[product], product
    return None, None


ocr = {}
for line in Path("data/ocr.jsonl").read_text(encoding="utf-8").splitlines():
    o = json.loads(line)
    ocr[Path(o["file"]).stem] = o["words"] or []

# 4. build the CSV ------------------------------------------------------------------
rows = []
for key, url in sorted(releases.items()):
    if key in MANUAL:
        price, product, how = MANUAL[key]
    else:
        price, product = ron95_iii(text_rows(ocr.get(key.replace(":", "").replace(" ", "_"), [])))
        how = "OCR"
    rows.append({"date": key[:10], "time": key[11:], "price_vnd": price,
                 "product": product, "method": how, "source_url": url})
df = pd.DataFrame(rows)
missing = df[df.price_vnd.isna()]
if len(missing):
    print("NOT READ - check these by hand and add them to MANUAL:\n", missing[["date", "time", "source_url"]])
df.to_csv("data/prices.csv", index=False)
print("saved data/prices.csv:", len(df), "rows")
