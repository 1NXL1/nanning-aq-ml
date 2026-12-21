"""数据探索（EDA）：分布、季节规律、超标日、相关性。

输出：figures/ 下的 png 与终端摘要
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C

plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC", "WenQuanYi Zen Hei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

df = pd.read_csv(C.PROCESSED / "daily_dataset.csv", parse_dates=["date"], index_col="date")

print("样本区间:", df.index.min().date(), "~", df.index.max().date(), "共", len(df), "天")
print("\n[主要变量描述]\n", df[["o3_mda8", "pm25_mean", "pm10_mean", "t_max", "rh_mean", "wind_speed_mean", "blh_max"]].describe().round(1).to_string())

exceed = df[df["o3_mda8"] > 160]
print(f"\nO3 MDA8 超标日（>160 μg/m³）: {len(exceed)} 天, 占比 {len(exceed)/len(df):.1%}")
print("超标日按月分布:\n", exceed["month"].value_counts().sort_index().to_string())
print("\nPM2.5 日均 > 75 μg/m³ 的天数:", int((df["pm25_mean"] > 75).sum()))

corr_cols = ["o3_mda8", "pm25_mean", "t_max", "rh_mean", "wind_speed_mean", "wind_u_mean",
             "precip_sum", "radiation_sum", "blh_max", "cloud_mean", "pressure_mean"]
corr = df[corr_cols].corr()
corr[["o3_mda8", "pm25_mean"]].round(2).to_csv(C.FIGURES / "corr_with_targets.csv", encoding="utf-8-sig")
print("\n与 O3 相关性最强的变量:\n", corr["o3_mda8"].drop(["o3_mda8"]).sort_values(key=abs, ascending=False).head(6).round(2).to_string())

# 1) 月度箱线图
fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
for ax, col, title in [(axes[0], "o3_mda8", "O3 日最大8小时平均 (μg/m³)"),
                       (axes[1], "pm25_mean", "PM2.5 日均 (μg/m³)")]:
    data = [df.loc[df["month"] == m, col].dropna() for m in range(1, 13)]
    ax.boxplot(data, tick_labels=[f"{m}月" for m in range(1, 13)], showfliers=False)
    ax.set_title(title)
    ax.grid(alpha=0.3, axis="y")
plt.tight_layout()
plt.savefig(C.FIGURES / "fig_monthly_box.png", dpi=160)
plt.close()

# 2) 时间序列
fig, ax = plt.subplots(figsize=(13, 4))
ax.plot(df.index, df["o3_mda8"], lw=0.8, color="#165DFF", label="O3 MDA8")
ax.plot(df.index, df["pm25_mean"], lw=0.8, color="#FF7D00", alpha=0.8, label="PM2.5 日均")
ax.axhline(160, color="#D93026", ls="--", lw=1, label="O3 二级标准 160")
ax.axvspan(pd.Timestamp("2026-01-01"), df.index.max(), color="grey", alpha=0.12, label="测试集(2026)")
ax.set_ylabel("μg/m³"); ax.legend(ncol=4, fontsize=9); ax.grid(alpha=0.3)
ax.set_title("南宁市逐日 O3 与 PM2.5（2023-01 ~ 2026-11）")
plt.tight_layout(); plt.savefig(C.FIGURES / "fig_timeseries.png", dpi=160); plt.close()

# 3) 相关性热图
fig, ax = plt.subplots(figsize=(7.5, 6.2))
im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1)
ax.set_xticks(range(len(corr_cols))); ax.set_xticklabels(corr_cols, rotation=90, fontsize=8)
ax.set_yticks(range(len(corr_cols))); ax.set_yticklabels(corr_cols, fontsize=8)
for i in range(len(corr_cols)):
    for j in range(len(corr_cols)):
        ax.text(j, i, f"{corr.values[i, j]:.2f}", ha="center", va="center", fontsize=6.5)
ax.set_title("主要变量相关系数")
plt.colorbar(im, shrink=0.8)
plt.tight_layout(); plt.savefig(C.FIGURES / "fig_corr.png", dpi=160); plt.close()

print("\n图表已输出到 figures/")
