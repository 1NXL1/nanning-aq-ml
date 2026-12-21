"""采集官方“中长期空气质量趋势预测”：下载预测图 + OCR + 解析逐日等级。

官方预测正文是图片表格（日期 × 空气质量等级），因此：
1. 从 data/raw/official_forecast.csv 的详情页里找到正文图片并下载；
2. 调 mediakit-cli image image-ocr 识别文字块（带坐标）；
3. 按坐标把“日期”与“等级”配成对，得到逐日官方预测等级。

输出：data/raw/forecast_images/、data/raw/official_forecast_daily.csv、data/raw/ocr_cache.json
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C

IMG_DIR = C.RAW / "forecast_images"
IMG_DIR.mkdir(parents=True, exist_ok=True)
CACHE = C.RAW / "ocr_cache.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}

GRADES = ["优", "良", "轻度污染", "中度污染", "重度污染", "严重污染"]


def find_image_url(page_url: str) -> str | None:
    r = requests.get(page_url, headers=HEADERS, timeout=30)
    r.encoding = "utf-8"
    m = re.search(r'<img[^>]+src="(\./W\w+\.(?:png|jpg|jpeg))"', r.text)
    if not m:
        return None
    return page_url.rsplit("/", 1)[0] + "/" + m.group(1)[2:]


def ocr(path: Path) -> list[dict]:
    out = subprocess.run(["mediakit-cli", "image", "image-ocr", "--image-url", str(path)],
                         capture_output=True, text=True, timeout=180)
    data = json.loads(out.stdout)
    return data.get("ocr_result") or []


def parse_blocks(blocks: list[dict], year: int) -> list[dict]:
    """把 OCR 文本块按列配对成 (日期, 等级)。"""
    dates, grades = [], []
    for b in blocks:
        txt = b["content"].strip().replace(" ", "")
        cx = (b["top_left_x"] + b["bottom_right_x"]) / 2
        cy = (b["top_left_y"] + b["bottom_right_y"]) / 2
        m = re.match(r"(\d{1,2})月(\d{1,2})日", txt)
        if m:
            dates.append({"month": int(m.group(1)), "day": int(m.group(2)), "x": cx, "y": cy})
        elif any(g in txt for g in GRADES) and len(txt) <= 12:
            g = next(g for g in GRADES if g in txt)
            grades.append({"grade": g, "raw": txt, "x": cx, "y": cy})

    rows = []
    for d in dates:
        cand = [g for g in grades if abs(g["x"] - d["x"]) < 40 and 0 < g["y"] - d["y"] < 80]
        if not cand:
            continue
        g = min(cand, key=lambda x: g_y_distance(x, d))
        rows.append({"date": pd.Timestamp(year=year, month=d["month"], day=d["day"]).date(),
                     "official_grade": g["grade"], "grade_text": g["raw"]})
    return rows


def g_y_distance(g: dict, d: dict) -> float:
    return abs(g["y"] - d["y"])


def date_range_from_title(title: str) -> tuple[int, str, str] | None:
    title = title.replace(" ", "").replace("—", "-").replace("–", "-")
    m = re.search(r"（(\d{4})年(\d{1,2})月(\d{1,2})日-(?:(\d{1,2})月)?(\d{1,2})日）", title)
    if not m:
        return None
    y, m1, d1 = int(m.group(1)), int(m.group(2)), int(m.group(3))
    m2 = int(m.group(4)) if m.group(4) else m1
    d2 = int(m.group(5))
    s = f"{y:04d}-{m1:02d}-{d1:02d}"
    e = f"{y + (1 if m2 < m1 else 0):04d}-{m2:02d}-{d2:02d}"
    return y, s, e


def main():
    fc = pd.read_csv(C.RAW / "official_forecast.csv")
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    all_rows = []

    for _, row in fc.iterrows():
        rng = date_range_from_title(row["title"])
        if rng is None:
            print("  bad title:", row["title"])
            continue
        year, _s, _e = rng
        img_url = find_image_url(row["url"])
        if not img_url:
            print("  no image:", row["title"])
            continue
        name = img_url.rsplit("/", 1)[-1]
        path = IMG_DIR / name
        if not path.exists():
            path.write_bytes(requests.get(img_url, headers=HEADERS, timeout=60).content)
            time.sleep(0.3)
        blocks = cache.get(name)
        if blocks is None:
            try:
                blocks = ocr(path)
            except Exception as e:
                print("  ocr fail:", name, type(e).__name__)
                continue
            cache[name] = blocks
            CACHE.write_text(json.dumps(cache, ensure_ascii=False))
        rows = parse_blocks(blocks, year)
        for r in rows:
            r.update({"publish_date": row["publish_date"], "title": row["title"], "img": name})
        all_rows.extend(rows)
        print(f"  {row['title']}: {len(rows)} 天")

    df = pd.DataFrame(all_rows).drop_duplicates("date").sort_values("date")
    df.to_csv(C.RAW / "official_forecast_daily.csv", index=False, encoding="utf-8-sig")
    print(f"[forecast] 解析出 {len(df)} 个“日期-官方等级”记录, 覆盖 {df.date.min()} ~ {df.date.max()}")


if __name__ == "__main__":
    main()
