"""数据源 3：timor.tech 中国法定节假日与调休 API。

入口：https://timor.tech/api/holiday/year/{year}
说明：返回该年全部法定节假日、调休补班日，用于构造“节假日/放假窗口/补班”日历特征。
输出：data/raw/holidays.csv
"""
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C

URL = "https://timor.tech/api/holiday/year/{year}"
YEARS = [2023, 2024, 2025, 2026]


def fetch_year(year: int) -> pd.DataFrame:
    for attempt in range(3):
        r = requests.get(URL.format(year=year), timeout=30,
                         headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code == 200:
            break
        time.sleep(3)
    r.raise_for_status()
    data = r.json()["holiday"]
    rows = []
    for _, item in data.items():
        # timor.tech: wage=1 放假, wage=2 补班, wage=3 调休
        rows.append({
            "date": item["date"],
            "name": item["name"],
            "type": {3: "statutory", 2: "rest", 1: "makeup_workday"}.get(item["wage"], str(item["wage"])),
            "is_day_off": bool(item.get("holiday", False)),
        })
    return pd.DataFrame(rows)


def main():
    dfs = []
    for y in YEARS:
        part = fetch_year(y)
        part["year"] = y
        dfs.append(part)
        print(f"[holiday] {y}: {len(part)} 条")
        time.sleep(0.5)
    df = pd.concat(dfs, ignore_index=True)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").drop_duplicates("date")
    out = C.RAW / "holidays.csv"
    df.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"[holiday] 合计 {len(df)} 条 -> {out}")
    print(df.head(8).to_string(index=False))


if __name__ == "__main__":
    main()
