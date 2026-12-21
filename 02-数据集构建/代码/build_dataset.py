"""数据整合与特征构建：把 4 个数据源整理成“日尺度建模表”。

输入：data/raw/{weather_hourly,air_quality_hourly,holidays,official_monthly}.csv
输出：data/processed/daily_dataset.csv

要点：
1. 小时 -> 日聚合：O3 取日最大 8 小时滑动平均（MDA8），PM2.5/PM10 取日均；
2. 气象要素做日聚合，并把风向分解为 u/v 分量；
3. 日历特征来自法定节假日表（放假 / 补班 / 距节假日天数）；
4. 官方月报按“年-月”对齐，作为外部核验口径（不参与训练，只在评估/分析中使用）；
5. 所有预测任务的标签都做 shift(-1)：用 t 日及以前的信息预测 t+1 日。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C


def _read(name: str, base, **kw) -> pd.DataFrame:
    """优先读取清洗后的表；清洗表不存在时退回原始表，保证脚本可单独运行。"""
    path = base / name
    if not path.exists():
        path = C.RAW / name
    return pd.read_csv(path, **kw)


def load_raw() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    w = _read("weather_hourly.csv", C.CLEANED, parse_dates=["time"])
    a = _read("air_quality_hourly.csv", C.CLEANED, parse_dates=["time"])
    h = pd.read_csv(C.RAW / "holidays.csv", parse_dates=["date"])
    m = _read("official_monthly.csv", C.CLEANED)
    return w, a, h, m


def daily_air(a: pd.DataFrame) -> pd.DataFrame:
    a = a.set_index("time").sort_index()
    # O3 日最大 8 小时滑动平均（MDA8），要求 8 个点齐全，避免用残缺窗口抬高峰值
    mda8 = a["ozone"].rolling(8, min_periods=8).mean()
    co8 = a["carbon_monoxide"].rolling(8, min_periods=8).mean()
    df = pd.DataFrame({
        "o3_mda8": mda8.resample("D").max(),
        "o3_mean": a["ozone"].resample("D").mean(),
        "pm25_mean": a["pm2_5"].resample("D").mean(),
        "pm10_mean": a["pm10"].resample("D").mean(),
        "no2_mean": a["nitrogen_dioxide"].resample("D").mean(),
        "so2_mean": a["sulphur_dioxide"].resample("D").mean(),
        "co_max8h": co8.resample("D").max(),
        "us_aqi_max": a["us_aqi"].resample("D").max(),
        "aq_hours": a["ozone"].resample("D").count(),
    })
    return df


def daily_weather(w: pd.DataFrame) -> pd.DataFrame:
    w = w.set_index("time").sort_index()
    rad = w["shortwave_radiation"].resample("D").sum() * 3600 / 1e6  # W/m2·h -> MJ/m2
    dr = np.deg2rad(w["wind_direction_10m"])
    u = -w["wind_speed_10m"] * np.sin(dr)
    v = -w["wind_speed_10m"] * np.cos(dr)
    df = pd.DataFrame({
        "t_max": w["temperature_2m"].resample("D").max(),
        "t_min": w["temperature_2m"].resample("D").min(),
        "t_mean": w["temperature_2m"].resample("D").mean(),
        "rh_mean": w["relative_humidity_2m"].resample("D").mean(),
        "rh_min": w["relative_humidity_2m"].resample("D").min(),
        "dew_point_mean": w["dew_point_2m"].resample("D").mean(),
        "precip_sum": w["precipitation"].resample("D").sum(),
        "pressure_mean": w["pressure_msl"].resample("D").mean(),
        "cloud_mean": w["cloud_cover"].resample("D").mean(),
        "wind_speed_mean": w["wind_speed_10m"].resample("D").mean(),
        "wind_u_mean": u.resample("D").mean(),
        "wind_v_mean": v.resample("D").mean(),
        "radiation_sum": rad,
        "blh_max": w["boundary_layer_height"].resample("D").max(),
        "blh_hours": w["boundary_layer_height"].resample("D").count(),
        "w_hours": w["temperature_2m"].resample("D").count(),
    })
    return df


def calendar_features(h: pd.DataFrame, index: pd.DatetimeIndex) -> pd.DataFrame:
    base = pd.DataFrame(index=index)
    base["dow"] = index.day_of_week
    base["month"] = index.month
    base["doy"] = index.day_of_year
    base["doy_sin"] = np.sin(2 * np.pi * base["doy"] / 365.25)
    base["doy_cos"] = np.cos(2 * np.pi * base["doy"] / 365.25)
    base["is_weekend"] = (base["dow"] >= 5).astype(int)

    hol = h.copy()
    hol["date"] = hol["date"].dt.normalize()
    flag = hol.set_index("date")
    base = base.join(flag[["type", "name", "is_day_off"]], how="left")
    base["is_day_off"] = base["is_day_off"].fillna(False).astype(int)
    base["is_makeup_workday"] = (base["type"] == "makeup_workday").astype(int)
    base["holiday_name"] = base["name"].fillna("")

    off_days = hol.loc[hol["is_day_off"], "date"].sort_values().values
    dist = []
    for d in index:
        if len(off_days) == 0:
            dist.append(np.nan)
            continue
        diff = (off_days - np.datetime64(d)) / np.timedelta64(1, "D")
        near = diff[np.abs(diff).argmin()] if len(diff) else np.nan
        dist.append(near)
    base["days_to_day_off"] = dist
    return base


def merge_official(df: pd.DataFrame, m: pd.DataFrame) -> pd.DataFrame:
    m = m.copy()
    # 只保留通过“等级天数不超过当月天数”校验的月份（2022-11、2022-12 被剔除）
    if "grade_consistent" in m.columns:
        m = m[m["grade_consistent"].astype(bool)]
    m["ym"] = m["year"].astype(int) * 100 + m["month"].astype(int)
    keep = ["ym", "pm25_ugm3", "pm10_ugm3", "days_excellent", "days_good",
            "days_light_pollution", "good_rate_pct", "composite_index"]
    m = m[[c for c in keep if c in m.columns]].drop_duplicates("ym")
    df["ym"] = df["date"].dt.year * 100 + df["date"].dt.month
    df = df.merge(m, on="ym", how="left")
    df = df.sort_values("date").reset_index(drop=True)
    df = df.rename(columns={"pm25_ugm3": "official_pm25", "pm10_ugm3": "official_pm10",
                            "days_excellent": "official_days_excellent",
                            "days_good": "official_days_good",
                            "days_light_pollution": "official_days_light_pollution",
                            "good_rate_pct": "official_good_rate",
                            "composite_index": "official_composite_index"})
    return df.drop(columns=["ym"])


def add_lag_features(df: pd.DataFrame) -> pd.DataFrame:
    for col in ["o3_mda8", "pm25_mean", "pm10_mean"]:
        for lag in (1, 2, 3):
            df[f"{col}_lag{lag}"] = df[col].shift(lag)
        df[f"{col}_roll3"] = df[col].shift(1).rolling(3).mean()
        df[f"{col}_roll7"] = df[col].shift(1).rolling(7).mean()
    df["o3_mda8_diff1"] = df["o3_mda8"] - df["o3_mda8"].shift(1)
    return df


def main():
    w, a, h, m = load_raw()
    air_d = daily_air(a)
    wx_d = daily_weather(w)
    idx = pd.date_range(w["time"].min().normalize(), w["time"].max().normalize(), freq="D")
    air_d, wx_d = air_d.reindex(idx), wx_d.reindex(idx)
    cal = calendar_features(h, idx)

    df = pd.concat([air_d, wx_d, cal], axis=1)
    df.index.name = "date"
    df = df.reset_index()
    df = merge_official(df, m)

    # 标签：次日预测（t 日信息 -> t+1 日）
    for col in ["o3_mda8", "pm25_mean", "pm10_mean"]:
        df[f"y_next_{col}"] = df[col].shift(-1)
    df["y_next_o3_exceed"] = (df["y_next_o3_mda8"] > 160).astype(float)
    df["y_next_o3_exceed"] = df["y_next_o3_exceed"].where(df["y_next_o3_mda8"].notna())

    df = df.sort_values("date").reset_index(drop=True)
    df = add_lag_features(df)

    # 只保留建模需要的特征列 + 标签
    drop = ["holiday_name", "type", "name"]
    df = df.drop(columns=[c for c in drop if c in df.columns]).set_index("date")
    out = C.PROCESSED / "daily_dataset.csv"
    df.to_csv(out, encoding="utf-8-sig")
    print(f"[dataset] 日尺度样本 {len(df)} 行, {df.index.min().date()} ~ {df.index.max().date()} -> {out}")
    print(f"[dataset] 边界层高度缺测小时: {int(df['blh_hours'].isna().sum())} 天")
    print(f"[dataset] 缺失率 Top10:\n{df.isna().mean().sort_values(ascending=False).head(10).round(3).to_string()}")
    print(f"[dataset] O3 超标日占比(标签): {df['y_next_o3_exceed'].mean():.2%}")


if __name__ == "__main__":
    main()
