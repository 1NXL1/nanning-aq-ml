"""用指南三保存的模型做次日预测 demo（历史回放）。

用法：
    python src/m3_predict.py 2026-11-28
"""
from __future__ import annotations

import sys
from pathlib import Path

import joblib
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C
import m3_common as M

MODELS = C.ROOT / "models" / "stage3"
HIGH = 143.2


def level(o3: float) -> str:
    for thr, name in [(50, "优"), (100, "良"), (150, "轻度污染"), (200, "中度污染")]:
        if o3 <= thr:
            return name
    return "重度污染"


def main(date_str: str):
    d = M.load()
    row = d[d.date == pd.Timestamp(date_str)]
    if row.empty:
        raise SystemExit(f"数据集中没有 {date_str}（可用范围 {d.date.min().date()} — {d.date.max().date()}）")
    row = row.iloc[[0]]
    feats = M.feature_cols(d)
    X = row[feats].values          # 模型以 numpy 数组训练，避免特征名告警

    m_o3 = joblib.load(MODELS / "o3_lasso_weighted.joblib")   # 主模型：高值加权
    m_o3_base = joblib.load(MODELS / "o3_lasso.joblib")       # 对照：等权
    m_pm = joblib.load(MODELS / "pm25_histgb.joblib")
    m_hi = joblib.load(MODELS / "high_logit.joblib")

    o3 = float(m_o3.predict(X)[0])
    o3b = float(m_o3_base.predict(X)[0])
    pm = float(m_pm.predict(X)[0])
    prob = float(m_hi.predict_proba(X)[0, 1])

    print(f"观测日 {row.date.iloc[0].date()} → 预测日 {(row.date.iloc[0] + pd.Timedelta(days=1)).date()}")
    print("-" * 46)
    print(f"预测 O3 MDA8（主模型）  {o3:6.1f} μg/m³   等级：{level(o3)}")
    print(f"预测 O3 MDA8（对照）    {o3b:6.1f} μg/m³")
    print(f"预测 PM2.5 日均        {pm:6.1f} μg/m³")
    print(f"高值日概率             {prob:6.3f}   {'报警' if o3 >= HIGH or prob >= 0.5 else '不报警'}")
    if "y_next_o3_mda8" in row:
        print("-" * 46)
        print(f"实测 O3 MDA8           {row.y_next_o3_mda8.iloc[0]:6.1f} μg/m³")
        print(f"实测 PM2.5 日均        {row.y_next_pm25_mean.iloc[0]:6.1f} μg/m³")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "2026-11-28")
