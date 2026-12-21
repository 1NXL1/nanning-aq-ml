"""数据清洗：把原始表整理为可复现的清洗版本。

处理规则（与报告第 1.2 节一一对应）：
1. PM2.5 与 PM10 的物理一致性：同一小时 PM10 不应低于 PM2.5，
   对违反记录的 PM10 取两小时值的较大者，并保留 pm10_adjusted 标记；
2. 官方月报等级天数：当“优良+轻度污染”合计等于当月天数时，把缺失的
   轻度污染天数补 0；合计超过当月天数或不足且无法区分污染等级时，
   标记 grade_consistent=False（不参与后续月度核验）；
3. 气象表仅补 blh_missing 标记，边界层高度缺失留待候选数据集阶段处理；
4. 浓度单位保持 μg/m³，CO 亦为 μg/m³（与官方 mg/m³ 的换算在报告中说明）。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C


def clean_air() -> tuple[pd.DataFrame, pd.DataFrame]:
    a = pd.read_csv(C.RAW / "air_quality_hourly.csv", parse_dates=["time"])
    a["pm10_adjusted"] = 0
    bad = a["pm2_5"] > a["pm10"]
    a.loc[bad, "pm10"] = a.loc[bad, ["pm2_5", "pm10"]].max(axis=1)
    a.loc[bad, "pm10_adjusted"] = 1
    log = a.loc[bad, ["time", "pm2_5", "pm10", "pm10_adjusted"]].copy()
    log["rule"] = "PM10 低于 PM2.5，按物理上限修正"
    return a, log


def clean_weather() -> tuple[pd.DataFrame, pd.DataFrame]:
    w = pd.read_csv(C.RAW / "weather_hourly.csv", parse_dates=["time"])
    w["blh_missing"] = w["boundary_layer_height"].isna().astype(int)
    log = w.loc[w["blh_missing"] == 1, ["time", "boundary_layer_height", "blh_missing"]].head(3).copy()
    log["rule"] = "边界层高度缺测，保留缺失并打标"
    return w, log


def clean_official() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    m = pd.read_csv(C.RAW / "official_monthly.csv")
    m["days_in_month"] = pd.to_datetime(dict(year=m.year, month=m.month, day=1)).dt.days_in_month
    m["grade_sum"] = m[["days_excellent", "days_good", "days_light_pollution"]].sum(axis=1, min_count=2)
    # 轻度污染天数缺失且优良天数已占满全月 -> 补 0
    fill_zero = m["days_light_pollution"].isna() & (m["days_excellent"] + m["days_good"] == m["days_in_month"])
    m.loc[fill_zero, "days_light_pollution"] = 0
    m["grade_sum"] = m[["days_excellent", "days_good", "days_light_pollution"]].sum(axis=1, min_count=2)
    m["grade_consistent"] = m["grade_sum"] <= m["days_in_month"]
    # 等级天数合计异常（2022-11、2022-12）不参与核验
    m["good_rate_calc"] = (m["days_excellent"] + m["days_good"]) / m["days_in_month"] * 100
    log_rows = []
    ex = m.loc[m["year"].eq(2022) & m["month"].eq(11)].iloc[0]
    log_rows.append({"object": "2022-11 月报", "field": "等级天数合计",
                     "before": f"{int(ex.days_excellent)}+{int(ex.days_good)}+{int(ex.days_light_pollution)}={int(ex.grade_sum)} 天（当月 {int(ex.days_in_month)} 天），优良率 {ex.good_rate_pct}%",
                     "after": "标记 grade_consistent=False，剔除月度核验", "rule": "等级天数不得超过当月天数"})
    exf = m.loc[fill_zero].head(1)
    if len(exf):
        r = exf.iloc[0]
        log_rows.append({"object": f"{int(r.year)}-{int(r.month):02d} 月报", "field": "days_light_pollution",
                         "before": "缺失（null）", "after": "0", "rule": "优良天数已占满全月，轻度污染天数可确定为 0"})
    log = pd.DataFrame(log_rows)
    return m, log, pd.DataFrame()


def main():
    C.CLEANED.mkdir(parents=True, exist_ok=True)
    air, air_log = clean_air()
    weather, wx_log = clean_weather()
    official, off_log, _ = clean_official()

    air.to_csv(C.CLEANED / "air_quality_hourly.csv", index=False, encoding="utf-8-sig")
    weather.to_csv(C.CLEANED / "weather_hourly.csv", index=False, encoding="utf-8-sig")
    official.to_csv(C.CLEANED / "official_monthly.csv", index=False, encoding="utf-8-sig")

    logs = pd.concat([air_log.assign(source="S2 空气质量"), wx_log.assign(source="S1 气象"),
                      off_log.assign(source="S3 官方月报")], ignore_index=True)
    logs.to_csv(C.AUDIT / "cleaning_log.csv", index=False, encoding="utf-8-sig")
    print(f"[clean] 空气质量修正 {len(air_log)} 条；气象缺测标记 {int(weather.blh_missing.sum())} 条；"
          f"官方月报异常 {int((~official.grade_consistent).sum())} 个月")


if __name__ == "__main__":
    main()
