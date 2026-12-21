"""官方半月趋势预测 vs 模型预测 vs 实测等级 三方对照。

输入：
  data/raw/official_forecast_daily.csv   官方逐日等级（OCR 自官网预测图）
  data/processed/daily_aqi.csv           实测 AQI 等级（由格点浓度按 HJ 633 换算）
  data/processed/test_pred_*.csv         模型在 2026 年测试集上的逐日预测
输出：
  data/processed/grade_comparison.csv    逐日三方等级
  data/processed/grade_summary.csv       准确率/召回等汇总
  figures/fig_grade_compare.png
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import re
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C
from aqi import iaqi, grade_of

plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC", "WenQuanYi Zen Hei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

LEVELS = ["优", "良", "轻度污染", "中度污染", "重度污染", "严重污染"]
LEVEL_IDX = {g: i for i, g in enumerate(LEVELS)}


def worst(text: str) -> str:
    """把“优-良”“良—轻度污染”这类区间取较差的一档（保守口径），作为官方预测等级。"""
    t = str(text).replace("艮", "良")
    parts = [p for p in re.split(r"[-—–一－]", t) if p in LEVEL_IDX]
    return max(parts, key=lambda x: LEVEL_IDX[x]) if parts else t


def main():
    off = pd.read_csv(C.RAW / "official_forecast_daily.csv", parse_dates=["date"])
    off["official_grade"] = off["grade_text"].apply(worst)

    act = pd.read_csv(C.PROCESSED / "daily_aqi.csv", parse_dates=["date"])[["date", "aqi", "grade"]]
    act = act.rename(columns={"grade": "actual_grade"})

    m = off.merge(act, on="date", how="inner")
    print(f"[compare] 官方预测覆盖 {len(off)} 天（{off.date.min().date()}~{off.date.max().date()}），"
          f"与实测可对齐 {len(m)} 天")

    # 模型等级：用 Ridge 预测的次日 O3 与 PM2.5 换算 AQI
    p_o3 = pd.read_csv(C.PROCESSED / "test_pred_y_next_o3_mda8.csv", parse_dates=["date"])
    p_pm = pd.read_csv(C.PROCESSED / "test_pred_y_next_pm25_mean.csv", parse_dates=["date"])
    p = p_o3.merge(p_pm, on="date", suffixes=("_o3", "_pm"))
    p["model_aqi"] = p.apply(lambda r: max(iaqi(r["ridge_pred_o3"], "o3_8h"),
                                           iaqi(r["ridge_pred_pm"], "pm25_24h")), axis=1)
    p["model_grade"] = p["model_aqi"].apply(grade_of)

    # 预测日期：模型输出的是 t+1 日；test_pred 的 date 是 t 日，需 +1 天对齐目标日
    p["target_date"] = p["date"] + pd.Timedelta(days=1)
    p = p[["target_date", "model_aqi", "model_grade"]].rename(columns={"target_date": "date"})

    # 官方预测在 2026 年测试期的部分
    test_start = pd.Timestamp("2026-01-01")
    m26 = m[m["date"] >= test_start].merge(p, on="date", how="left")
    mall = act[act["date"] >= test_start].merge(p, on="date", how="left")  # 模型全覆盖期（不要求有官方预测）

    def acc(df, col):
        d = df.dropna(subset=[col, "actual_grade"])
        exact = (d[col] == d["actual_grade"]).mean()
        near = (d.apply(lambda r: abs(LEVEL_IDX.get(r[col], 9) - LEVEL_IDX.get(r["actual_grade"], 9)) <= 1, axis=1)).mean()
        return len(d), exact, near

    def pollution(df, col):
        d = df.dropna(subset=[col, "actual_grade"])
        obs = d["actual_grade"].apply(lambda g: LEVEL_IDX[g] >= 2)
        pred = d[col].apply(lambda g: LEVEL_IDX.get(g, 0) >= 2)
        tp = (obs & pred).sum(); fp = (~obs & pred).sum(); fn = (obs & ~pred).sum()
        rec = tp / (tp + fn) if tp + fn else np.nan
        prec = tp / (tp + fp) if tp + fp else np.nan
        f1 = 2 * prec * rec / (prec + rec) if tp + fp + fn and prec and rec else np.nan
        return int(tp + fn), int(tp), rec, prec, f1

    rows = []
    for name, df, col in [("官方半月预测（全期）", m, "official_grade"),
                          ("官方半月预测（2026测试期）", m26, "official_grade"),
                          ("模型预测（2026测试期，共同日期）", m26, "model_grade"),
                          ("模型预测（2026测试期，全部332天）", mall, "model_grade")]:
        n, exact, near = acc(df, col)
        npol, tp, rec, prec, f1 = pollution(df, col)
        rows.append({"预测": name, "天数": n, "等级完全命中率": round(exact, 3),
                     "相邻档命中率": round(near, 3), "污染日数": npol, "污染日命中": tp,
                     "污染日召回": round(rec, 3) if rec == rec else np.nan,
                     "污染日精度": round(prec, 3) if prec == prec else np.nan,
                     "污染日F1": round(f1, 3) if f1 == f1 else np.nan})
    summary = pd.DataFrame(rows)
    print(summary.to_string(index=False))
    summary.to_csv(C.PROCESSED / "grade_summary.csv", index=False, encoding="utf-8-sig")

    comp = m26[["date", "official_grade", "actual_grade", "model_grade"]].copy()
    comp.to_csv(C.PROCESSED / "grade_comparison.csv", index=False, encoding="utf-8-sig")

    # 图：三方等级分布对照
    fig, ax = plt.subplots(figsize=(7.2, 4))
    width = 0.26
    x = np.arange(4)
    for i, (col, lab, color) in enumerate([("actual_grade", "实测", "#1F2329"),
                                           ("official_grade", "官方预测", "#FF7D00"),
                                           ("model_grade", "模型预测", "#165DFF")]):
        counts = comp[col].value_counts().reindex(LEVELS[:4]).fillna(0)
        ax.bar(x + (i - 1) * width, counts.values, width, label=lab, color=color, alpha=0.85)
    ax.set_xticks(x); ax.set_xticklabels(LEVELS[:4])
    ax.set_ylabel("天数"); ax.set_title("2026 年测试期：实测 / 官方预测 / 模型预测 等级分布")
    ax.legend(); ax.grid(alpha=0.25, axis="y")
    plt.tight_layout(); plt.savefig(C.FIGURES / "fig_grade_compare.png", dpi=160); plt.close()
    print("\n图已保存 figures/fig_grade_compare.png")


if __name__ == "__main__":
    main()
