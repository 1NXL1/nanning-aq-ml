"""确定并保存后续建模使用的最终数据集。

入选方案：C2_core_blh（全季样本、核心特征、边界层历史同月插补+缺失标记），
并保留 C3 的 90 分位高值标签与 C5 的 PM2.5 高值标签，供分类任务使用。

输出：
  data/final/model_dataset.csv     最终建模表（含 split 列）
  data/final/data_dictionary.csv   字段说明
  data/final/split_records.csv     划分记录
  data/final/metadata.json         数据集元信息
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C

FEATURES = [
    ("o3_mda8", "float", "μg/m³", "特征", "当日 O₃ 日最大 8 小时滑动平均（MDA8）"),
    ("o3_mean", "float", "μg/m³", "特征", "当日 O₃ 小时均值"),
    ("pm25_mean", "float", "μg/m³", "特征", "当日 PM2.5 24 小时均值"),
    ("pm10_mean", "float", "μg/m³", "特征", "当日 PM10 24 小时均值"),
    ("no2_mean", "float", "μg/m³", "特征", "当日 NO₂ 小时均值"),
    ("so2_mean", "float", "μg/m³", "特征", "当日 SO₂ 小时均值"),
    ("co_max8h", "float", "μg/m³", "特征", "当日 CO 最大 8 小时滑动均值（未换算为 mg/m³）"),
    ("t_max", "float", "°C", "特征", "当日最高气温"),
    ("t_min", "float", "°C", "特征", "当日最低气温"),
    ("t_mean", "float", "°C", "特征", "当日平均气温"),
    ("rh_mean", "float", "%", "特征", "当日平均相对湿度"),
    ("rh_min", "float", "%", "特征", "当日最小相对湿度"),
    ("dew_point_mean", "float", "°C", "特征", "当日平均露点温度"),
    ("precip_sum", "float", "mm", "特征", "当日累计降水"),
    ("pressure_mean", "float", "hPa", "特征", "当日平均海平面气压"),
    ("cloud_mean", "float", "%", "特征", "当日平均云量"),
    ("wind_speed_mean", "float", "m/s", "特征", "当日平均风速"),
    ("wind_u_mean", "float", "m/s", "特征", "当日平均纬向风分量（东正）"),
    ("wind_v_mean", "float", "m/s", "特征", "当日平均经向风分量（北正）"),
    ("radiation_sum", "float", "MJ/m²", "特征", "当日太阳短波辐射累计"),
    ("blh_max_imputed", "float", "m", "特征", "边界层高度：缺失时用 2023 年同月中位数插补（缺测前历史）"),
    ("blh_missing", "int", "0/1", "特征", "边界层高度缺失标记（1=原始值缺测）"),
    ("dow", "int", "0—6", "特征", "星期几（0=周一）"),
    ("month", "int", "1—12", "特征", "月份"),
    ("doy", "int", "1—366", "特征", "一年中的第几天"),
    ("doy_sin", "float", "[-1,1]", "特征", "年内日期的正弦编码"),
    ("doy_cos", "float", "[-1,1]", "特征", "年内日期的余弦编码"),
    ("is_weekend", "int", "0/1", "特征", "是否周末"),
    ("is_day_off", "int", "0/1", "特征", "是否法定放假日（含调休）"),
    ("is_makeup_workday", "int", "0/1", "特征", "是否调休补班日"),
    ("days_to_day_off", "float", "天", "特征", "距最近法定假日的天数，负值表示假日尚未到来"),
    ("o3_mda8_lag1", "float", "μg/m³", "特征", "前 1 日 O₃ MDA8"),
    ("o3_mda8_lag2", "float", "μg/m³", "特征", "前 2 日 O₃ MDA8"),
    ("o3_mda8_lag3", "float", "μg/m³", "特征", "前 3 日 O₃ MDA8"),
    ("o3_mda8_roll3", "float", "μg/m³", "特征", "前 1—3 日 O₃ MDA8 均值"),
    ("o3_mda8_roll7", "float", "μg/m³", "特征", "前 1—7 日 O₃ MDA8 均值"),
    ("pm25_mean_lag1", "float", "μg/m³", "特征", "前 1 日 PM2.5 日均"),
    ("pm25_mean_lag2", "float", "μg/m³", "特征", "前 2 日 PM2.5 日均"),
    ("pm25_mean_lag3", "float", "μg/m³", "特征", "前 3 日 PM2.5 日均"),
    ("pm25_mean_roll3", "float", "μg/m³", "特征", "前 1—3 日 PM2.5 日均"),
    ("pm25_mean_roll7", "float", "μg/m³", "特征", "前 1—7 日 PM2.5 日均"),
    ("pm10_mean_lag1", "float", "μg/m³", "特征", "前 1 日 PM10 日均"),
    ("pm10_mean_lag2", "float", "μg/m³", "特征", "前 2 日 PM10 日均"),
    ("pm10_mean_lag3", "float", "μg/m³", "特征", "前 3 日 PM10 日均"),
    ("pm10_mean_roll3", "float", "μg/m³", "特征", "前 1—3 日 PM10 日均"),
    ("pm10_mean_roll7", "float", "μg/m³", "特征", "前 1—7 日 PM10 日均"),
    ("o3_mda8_diff1", "float", "μg/m³", "特征", "当日 O₃ MDA8 与前一日之差"),
    ("y_next_o3_mda8", "float", "μg/m³", "标签", "t+1 日 O₃ MDA8（回归主目标）"),
    ("y_next_pm25_mean", "float", "μg/m³", "标签", "t+1 日 PM2.5 日均（回归副目标）"),
    ("y_next_pm10_mean", "float", "μg/m³", "标签", "t+1 日 PM10 日均（备选目标）"),
    ("y_next_o3_exceed", "int", "0/1", "标签", "t+1 日 O₃ MDA8 是否超过 160 μg/m³"),
    ("y_high90", "int", "0/1", "标签", "t+1 日 O₃ MDA8 是否超过训练集 90 分位（143.2）"),
    ("y_pm25_high", "int", "0/1", "标签", "t+1 日 PM2.5 是否超过训练集 90 分位（43.3）"),
    ("split", "str", "train/test", "划分", "按时间划分：train=2023-01-08—2025-12-31，test=2026-01-01—2026-11-28"),
]

META = {
    "dataset": "南宁市次日空气质量建模数据集（指南二最终版）",
    "source_candidate": "C2_core_blh",
    "rows": None, "features": 47,
    "date_range": None,
    "targets": ["y_next_o3_mda8", "y_next_pm25_mean"],
    "classification_labels": {"y_next_o3_exceed": ">160 μg/m³", "y_high90": ">143.2 μg/m³",
                              "y_pm25_high": ">43.3 μg/m³"},
    "threshold_rule": "90 分位阈值仅用训练集（2023-01-08—2025-12-31）计算，测试集不参与",
    "split": "时间外推：train 2023-01-08—2025-12-31；test 2026-01-01—2026-11-28",
    "leakage_control": "特征只使用 t 日及以前可获得的观测与 t+1 日日历；边界层插补只用 2023 年同月历史中位数；标签为 t+1 日实测",
}


def main():
    d = pd.read_csv(C.CANDIDATES / "C2_core_blh.csv", parse_dates=["date"]).sort_values("date")
    d["y_high90"] = (d["y_next_o3_mda8"] > 143.2).astype(int)
    d["y_pm25_high"] = (d["y_next_pm25_mean"] > 43.3).astype(int)
    d["split"] = np.where(d.date < "2026-01-01", "train", "test")

    fcols = [f[0] for f in FEATURES]
    out = d[["date"] + fcols].copy()
    assert out.notna().all().all(), "最终数据集存在缺失"
    assert out.date.duplicated().sum() == 0

    out.to_csv(C.FINAL / "model_dataset.csv", index=False, encoding="utf-8-sig")

    dd = pd.DataFrame([dict(字段=f, 类型=t, 单位或取值=u, 角色=r, 说明=s) for f, t, u, r, s in FEATURES])
    dd.to_csv(C.FINAL / "data_dictionary.csv", index=False, encoding="utf-8-sig")

    recs = []
    for name in ["train", "test"]:
        s = out[out.split == name]
        recs.append(dict(划分=name, 起始=str(s.date.min().date()), 结束=str(s.date.max().date()),
                         样本数=len(s), 占比=f"{len(s)/len(out):.1%}",
                         O3均值=round(s.y_next_o3_mda8.mean(), 1),
                         O3高值日率=f"{(s.y_high90.mean()*100):.1f}%",
                         PM25均值=round(s.y_next_pm25_mean.mean(), 1),
                         PM25高值日率=f"{(s.y_pm25_high.mean()*100):.1f}%"))
    split = pd.DataFrame(recs)
    split.to_csv(C.FINAL / "split_records.csv", index=False, encoding="utf-8-sig")

    META["rows"] = len(out)
    META["date_range"] = f"{out.date.min().date()} — {out.date.max().date()}"
    META["feature_count"] = len(fcols) - 3  # 去掉 date 与 3 个划分列? 不适用，直接写
    META["feature_count"] = 47
    (C.FINAL / "metadata.json").write_text(json.dumps(META, ensure_ascii=False, indent=2), encoding="utf-8")

    print(out.shape)
    print(split.to_string(index=False))
    print("缺失:", int(out.isna().sum().sum()), "重复日期:", int(out.date.duplicated().sum()))


if __name__ == "__main__":
    main()
