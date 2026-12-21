"""构建候选数据集：围绕同一预测任务，形成 6 套有实质差异的方案。

C0 全字段原始口径：保留官方月报与 US AQI，要求全部字段完整
C1 核心特征（弃边界层）：只用观测、气象、日历与滞后项
C2 核心特征 + 边界层插补：C1 加缺测前历史同月插补的边界层与缺失标记
C3 分位数标签：C2 的样本与特征，高值日改用训练集 90 分位定义
C4 暖季 O₃：C2 中 3—10 月样本，聚焦 O₃ 高发季
C5 冬季 PM₂.₅：C2 中 11—2 月样本，目标改为 PM₂.₅

输出：data/candidates/*.csv 与 data/audit/candidate_comparison.csv
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C

POLLUTANTS = ["o3_mda8", "o3_mean", "pm25_mean", "pm10_mean", "no2_mean", "so2_mean", "co_max8h"]
WEATHER = ["t_max", "t_min", "t_mean", "rh_mean", "rh_min", "dew_point_mean", "precip_sum",
           "pressure_mean", "cloud_mean", "wind_speed_mean", "wind_u_mean", "wind_v_mean", "radiation_sum"]
CALENDAR = ["dow", "month", "doy", "doy_sin", "doy_cos", "is_weekend", "is_day_off",
            "is_makeup_workday", "days_to_day_off"]
LAGS = [f"{c}_lag{i}" for c in ["o3_mda8", "pm25_mean", "pm10_mean"] for i in (1, 2, 3)] + \
       [f"{c}_roll{i}" for c in ["o3_mda8", "pm25_mean", "pm10_mean"] for i in (3, 7)] + ["o3_mda8_diff1"]
BASE = POLLUTANTS + WEATHER + CALENDAR + LAGS
OFFICIAL = ["official_pm25", "official_pm10", "official_days_excellent", "official_days_good",
            "official_days_light_pollution", "official_good_rate", "official_composite_index"]
TARGETS = ["y_next_o3_mda8", "y_next_pm25_mean", "y_next_pm10_mean", "y_next_o3_exceed"]


def load() -> pd.DataFrame:
    df = pd.read_csv(C.PROCESSED / "daily_dataset.csv", parse_dates=["date"]).sort_values("date")
    # 仅用缺测发生前的历史同月中位数（2023 年），避免把 2025/2026 的信息泄漏到 2024 年上半年
    hist = df[df.date < "2024-01-01"]
    month_med = hist.groupby(hist.date.dt.month)["blh_max"].median()
    df["blh_max_imputed"] = df["blh_max"].fillna(df.date.dt.month.map(month_med))
    df["blh_missing"] = df["blh_max"].isna().astype(int)
    return df


def q90_threshold(df: pd.DataFrame) -> tuple[float, float]:
    tr = df[df.date < "2026-01-01"]
    return float(tr.y_next_o3_mda8.quantile(.90)), float(tr.y_next_pm25_mean.quantile(.90))


def make(df: pd.DataFrame, features: list[str], name: str, label: str, basis: str,
         mask=None, extra=None, target_col="y_next_o3_mda8") -> dict:
    sub = df.copy()
    if mask is not None:
        sub = sub[mask(sub)].copy()
    need = features + [target_col]
    sub = sub.dropna(subset=need)
    cols = ["date"] + features + TARGETS
    if extra:
        cols += list(extra.keys())
        for k, v in extra.items():
            sub[k] = v(sub)
    out = sub[cols].reset_index(drop=True)
    path = C.CANDIDATES / f"{name}.csv"
    out.to_csv(path, index=False, encoding="utf-8-sig")
    return dict(方案=name, 样本数=len(out), 起始=str(out.date.min().date()), 结束=str(out.date.max().date()),
                特征数=len(features), 调整内容=basis, 设计依据="", 文件=path.name)


def main():
    df = load()
    th_o3, th_pm = q90_threshold(df)
    all_cols = [c for c in df.columns if c != "date" and c not in TARGETS and c != "blh_hours"
                and c not in ("blh_max_imputed", "blh_missing")]
    rows = []

    r = make(df, all_cols, "C0_full_fields", f"全部 {len(all_cols)} 个特征（含官方月报、US AQI、未插补边界层），要求每行完整", "保留所有可得信息，作为“信息最全”的上界方案")
    r["设计依据"] = "验证官方月报等外部字段是否值得纳入；完整行约束会牺牲覆盖"
    rows.append(r)

    r = make(df, BASE, "C1_core_no_blh", "观测+气象+日历+滞后 45 个核心特征，弃用边界层与官方字段", "避免口径混用与整段缺测，最大化样本覆盖")
    r["设计依据"] = "EDA-Q5 官方口径不一致；EDA-Q6 边界层整段缺失；弃用可保住 1,421 天"
    rows.append(r)

    feats_c2 = BASE + ["blh_max_imputed", "blh_missing"]
    r = make(df, feats_c2, "C2_core_blh", "C1 加边界层历史同月插补值与缺失标记（47 个特征）", "保留边界层这一强驱动，同时不丢 2024 年上半年样本")
    r["设计依据"] = "EDA-Q3 边界层与 O₃ 相关 r=0.55，是仅次于辐射的驱动；插补+标记可两全"
    rows.append(r)

    r = make(df, feats_c2, "C3_high90",
             "C2 的样本与特征，高值日标签改为训练集 90 分位（%.1f μg/m³）" % th_o3,
             "国标 160 μg/m³ 正例仅 4.8%，改用 90 分位使正例稳定在 10%",
             extra={"y_high90": lambda d: (d.y_next_o3_mda8 > th_o3).astype(int)})
    r["设计依据"] = "EDA-Q2 阈值不平衡；分位数标签每年都有足够正例"
    rows.append(r)

    r = make(df, feats_c2, "C4_warm_o3", "C2 中 3—10 月样本，保留 O₃ 双目标，聚焦暖季高值过程",
             "O₃ 春季与夏秋高值集中，暖季样本可减少冬季低值对损失的稀释",
             mask=lambda d: d.date.dt.month.isin([3, 4, 5, 6, 7, 8, 9, 10]))
    r["设计依据"] = "EDA-Q1 季节结构；O₃ 暖季均值明显高于冬季"
    rows.append(r)

    r = make(df, feats_c2, "C5_winter_pm25", "C2 中 11—2 月样本，主目标改为 PM₂.₅，附 90 分位高值标签",
             "PM₂.₅ 冬季均值约为夏季 2.1 倍，冬季单独建模可突出污染过程",
             mask=lambda d: d.date.dt.month.isin([11, 12, 1, 2]),
             extra={"y_pm25_high": lambda d: (d.y_next_pm25_mean > th_pm).astype(int)},
             target_col="y_next_pm25_mean")
    r["设计依据"] = "EDA-Q1 PM₂.₅ 冬季峰值；EDA-Q4 日历效应弱，季节才是主差异"
    rows.append(r)

    comp = pd.DataFrame(rows)
    stats_rows = []
    for _, row in comp.iterrows():
        d = pd.read_csv(C.CANDIDATES / row.文件, parse_dates=["date"])
        high = (d.y_next_o3_mda8 > th_o3).mean()
        pmhigh = (d.y_next_pm25_mean > th_pm).mean()
        if "y_high90" in d.columns:
            label, pos = "90分位高值日", d.y_high90.mean()
        elif "y_pm25_high" in d.columns:
            label, pos = "PM2.5 90分位高值日", d.y_pm25_high.mean()
        else:
            label, pos = "国标 160 超标日", d.y_next_o3_exceed.mean()
        stats_rows.append(dict(方案=row.方案, 样本数=len(d), 起始=str(d.date.min().date()),
                               结束=str(d.date.max().date()), 特征数=int(row.特征数),
                               O3均值=round(d.y_next_o3_mda8.mean(), 1),
                               O3高值率=round(high * 100, 1),
                               PM25均值=round(d.y_next_pm25_mean.mean(), 1),
                               PM25高值率=round(pmhigh * 100, 1),
                               分类标签=label, 分类正例率=round(pos * 100, 1),
                               调整内容=row.调整内容, 设计依据=row.设计依据))
    comp = pd.DataFrame(stats_rows)
    comp.to_csv(C.AUDIT / "candidate_comparison.csv", index=False, encoding="utf-8-sig")
    (C.AUDIT / "candidate_meta.json").write_text(json.dumps(
        {"o3_threshold": th_o3, "pm25_threshold": th_pm, "features": feats_c2}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print(comp.to_string(max_colwidth=55))
    print(f"[candidates] O3 90分位 {th_o3:.1f}；PM2.5 90分位 {th_pm:.1f}；输出 6 套 -> {C.CANDIDATES}")


if __name__ == "__main__":
    main()
