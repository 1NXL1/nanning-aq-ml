"""按《环境空气质量指数（AQI）技术规定》（HJ 633—2012）由逐小时浓度计算日 AQI 与等级。

输入：data/raw/air_quality_hourly.csv
输出：data/processed/daily_aqi.csv（date, aqi, grade, primary_pollutant, 各污染物 IAQI）

说明：国控站发布的是实测 AQI；这里用格点浓度按同一套分段线性公式换算，
      用于把“浓度预测”翻译成公众熟悉的“优/良/轻度污染”等级，便于与官方预测对照。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C

IAQI = [0, 50, 100, 150, 200, 300, 400, 500]

BP = {
    "pm25_24h": [0, 35, 75, 115, 150, 250, 350, 500],
    "pm10_24h": [0, 50, 150, 250, 350, 420, 500, 600],
    "so2_24h": [0, 50, 150, 475, 800, 1600, 2100, 2620],
    "no2_24h": [0, 40, 80, 180, 280, 565, 750, 940],
    "co_24h": [0, 2, 4, 14, 24, 36, 48, 60],
    "o3_8h": [0, 100, 160, 215, 265, 800],
}

GRADE_BINS = [(50, "优"), (100, "良"), (150, "轻度污染"), (200, "中度污染"), (300, "重度污染"), (10**9, "严重污染")]


def iaqi(conc: float, pollutant: str) -> float:
    bp = BP[pollutant]
    n = min(len(bp), len(IAQI))
    if conc <= 0 or np.isnan(conc):
        return 0.0
    if conc >= bp[n - 1]:
        return float(IAQI[n - 1])
    for i in range(1, n):
        if conc <= bp[i]:
            lo_c, hi_c = bp[i - 1], bp[i]
            lo_i, hi_i = IAQI[i - 1], IAQI[i]
            return lo_i + (hi_i - lo_i) * (conc - lo_c) / (hi_c - lo_c)
    return float(IAQI[n - 1])


def grade_of(aqi: float) -> str:
    for th, g in GRADE_BINS:
        if aqi <= th:
            return g
    return "严重污染"


def main():
    a = pd.read_csv(C.RAW / "air_quality_hourly.csv", parse_dates=["time"]).set_index("time").sort_index()
    o3_8h = a["ozone"].rolling(8, min_periods=6).mean()
    day = pd.DataFrame({
        "pm25": a["pm2_5"].resample("D").mean(),
        "pm10": a["pm10"].resample("D").mean(),
        "so2": a["sulphur_dioxide"].resample("D").mean(),
        "no2": a["nitrogen_dioxide"].resample("D").mean(),
        "co": a["carbon_monoxide"].resample("D").mean() / 1000.0,  # 原始单位 μg/m³，标准用 mg/m³
        "o3_8h": o3_8h.resample("D").max(),
    })
    pol_map = {"pm25": "pm25_24h", "pm10": "pm10_24h", "so2": "so2_24h",
               "no2": "no2_24h", "co": "co_24h", "o3_8h": "o3_8h"}
    for col, bp_key in pol_map.items():
        day[f"iaqi_{col}"] = day[col].apply(lambda v, k=bp_key: iaqi(v, k))
    iaqi_cols = [f"iaqi_{c}" for c in pol_map]
    day["aqi"] = day[iaqi_cols].max(axis=1)
    day["primary_pollutant"] = day[iaqi_cols].idxmax(axis=1).str.replace("iaqi_", "", regex=False)
    day["grade"] = day["aqi"].apply(grade_of)
    day["date"] = day.index
    out = C.PROCESSED / "daily_aqi.csv"
    day.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"[aqi] {len(day)} 天 -> {out}")
    print(day["grade"].value_counts().to_string())
    print("\nAQI 分位:", day["aqi"].quantile([.5, .9, .99]).round(1).to_dict())


if __name__ == "__main__":
    main()
