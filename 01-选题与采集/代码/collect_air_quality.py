"""数据源 2：Open-Meteo 空气质量 API（CAMS 全球大气成分再分析/预报同化场）。

入口：https://air-quality-api.open-meteo.com/v1/air-quality
说明：无需 API key，按小时返回 PM2.5、PM10、O3、NO2、SO2、CO 浓度及 AQI。
这些量是 CAMS 对地面观测做同化后的格点产品，可作为逐小时建模标签的初版来源，
正式阶段可用国控站原始监测数据替换/校验（见 collect_official.py 的官方月报）。
输出：data/raw/air_quality_hourly.csv
"""
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C

URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
HOURLY_VARS = ["pm2_5", "pm10", "ozone", "nitrogen_dioxide", "sulphur_dioxide", "carbon_monoxide", "us_aqi"]


def fetch(start: str, end: str) -> pd.DataFrame:
    params = {
        "latitude": C.LAT, "longitude": C.LON,
        "start_date": start, "end_date": end,
        "hourly": ",".join(HOURLY_VARS),
        "timezone": C.TIMEZONE,
    }
    for attempt in range(3):
        r = requests.get(URL, params=params, timeout=60)
        if r.status_code == 200:
            break
        time.sleep(3)
    r.raise_for_status()
    payload = r.json()["hourly"]
    df = pd.DataFrame(payload)
    df["time"] = pd.to_datetime(df["time"])
    return df


def main():
    df = fetch(C.START_DATE, C.END_DATE)
    out = C.RAW / "air_quality_hourly.csv"
    df.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"[air-quality] {len(df)} 行, {df['time'].min()} ~ {df['time'].max()} -> {out}")
    print(f"[air-quality] 缺失率: {df.isna().mean().round(3).to_dict()}")


if __name__ == "__main__":
    main()
