"""命令行预测工具：给定观测日 t，输出 t+1 日的 O₃、PM2.5 与高值日概率。

用法：
    python src/predict.py            # 默认用数据里最后一天
    python src/predict.py 2026-11-28 # 指定观测日（该日之前的信息都视为已知）

说明：这是一个“历史回放”式 demo——用数据集中该日及以前的特征做预测，
      便于在没有实时接口的情况下演示端到端流程；接入实时数据只需替换特征来源。
"""
import sys
from pathlib import Path

import joblib
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C
from aqi import iaqi, grade_of

MODEL_DIR = C.ROOT / "models"


def load_models():
    m_o3 = joblib.load(MODEL_DIR / "ridge_y_next_o3_mda8.joblib")
    m_pm = joblib.load(MODEL_DIR / "ridge_y_next_pm25_mean.joblib")
    m_hi = joblib.load(MODEL_DIR / "highday_lr.joblib")
    return m_o3, m_pm, m_hi


def predict(date_str: str | None = None):
    df = pd.read_csv(C.PROCESSED / "daily_dataset.csv", parse_dates=["date"], index_col="date")
    for c in ["dow", "month", "doy_sin", "doy_cos", "is_weekend", "is_day_off", "is_makeup_workday", "days_to_day_off"]:
        df[f"next_{c}"] = df[c].shift(-1)

    if date_str:
        t = pd.Timestamp(date_str)
        if t not in df.index:
            t = df.index[df.index <= t].max()
    else:
        t = df.dropna(subset=["y_next_o3_mda8"]).index.max()

    m_o3, m_pm, m_hi = load_models()
    row = df.loc[[t]]
    o3 = float(m_o3["model"].predict(row[m_o3["features"]])[0])
    pm = float(m_pm["model"].predict(row[m_pm["features"]])[0])
    prob = float(m_hi["model"].predict_proba(row[m_hi["features"]])[:, 1][0])
    aqi = max(iaqi(o3, "o3_8h"), iaqi(pm, "pm25_24h"))

    target = t + pd.Timedelta(days=1)
    actual_o3 = df.loc[t, "y_next_o3_mda8"]
    actual_pm = df.loc[t, "y_next_pm25_mean"]
    return {
        "观测日": t.date(), "预测日": target.date(),
        "预测_O3_MDA8": round(o3, 1), "预测_PM25": round(pm, 1),
        "预测_AQI": round(aqi, 0), "预测_等级": grade_of(aqi),
        "高值日概率": round(prob, 3),
        "实测_O3_MDA8": None if pd.isna(actual_o3) else round(float(actual_o3), 1),
        "实测_PM25": None if pd.isna(actual_pm) else round(float(actual_pm), 1),
        "样本覆盖": "是" if row[m_o3["features"]].isna().sum(axis=1).iloc[0] == 0 else "部分缺失(已按训练中位数处理)",
    }


def main():
    date_str = sys.argv[1] if len(sys.argv) > 1 else None
    res = predict(date_str)
    print(f"\n观测日 {res['观测日']} → 预测日 {res['预测日']}")
    print("-" * 44)
    for k in ["预测_O3_MDA8", "预测_PM25", "预测_AQI", "预测_等级", "高值日概率", "实测_O3_MDA8", "实测_PM25"]:
        print(f"{k:<16}{res[k]}")
    if res["样本覆盖"].startswith("部分"):
        print("提示：", res["样本覆盖"])


if __name__ == "__main__":
    main()
