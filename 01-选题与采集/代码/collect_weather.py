"""数据源 1：Open-Meteo 历史气象再分析 API（ECMWF/ERA5 网格）。

入口：https://archive-api.open-meteo.com/v1/archive
说明：无需 API key，按小时返回南宁网格点的气温、湿度、风、降水、辐射、边界层高度等。
输出：data/raw/weather_hourly.csv
"""
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C

URL = "https://archive-api.open-meteo.com/v1/archive"
HOURLY_VARS = [
    "temperature_2m", "relative_humidity_2m", "dew_point_2m",
    "precipitation", "pressure_msl", "cloud_cover",
    "wind_speed_10m", "wind_direction_10m",
    "shortwave_radiation", "boundary_layer_height",
]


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
    out = C.RAW / "weather_hourly.csv"
    df.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"[weather] {len(df)} 行, {df['time'].min()} ~ {df['time'].max()} -> {out}")
    print(f"[weather] 缺失率: {df.isna().mean().round(3).to_dict()}")


if __name__ == "__main__":
    main()
