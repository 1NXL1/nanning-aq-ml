"""指南三 步骤7：检验结果是否稳定。

两套方案：
  S1 = M0 基线 Lasso（α=1，等权训练）
  S2 = I-b 高值加权 Lasso（样本权重 1 + I[y≥143.2]）
每轮两套方案使用完全相同的训练样本、验证样本和评价指标，只改变一项实验设置：
  实验 A（重抽验证样本）：把 2025 年按时间顺序切成 5 段连续验证批次，每批 73 天；
  实验 B（重抽训练样本）：固定验证集，用 10 个随机种子做有放回重抽样训练集。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import m3_common as M

d = M.load()
dev, val, _ = M.split_parts(d)
feats = M.feature_cols(d)
HIGH = 143.2
X_all, y_all = dev[feats].values, dev["y_next_o3_mda8"].values
Xv, yv = val[feats].values, val["y_next_o3_mda8"].values


def fit(kind, X, y, seed=0):
    if kind == "S1":
        m = M.make_o3()
        m.fit(X, y)
    else:
        w = 1.0 + 1.0 * (y >= HIGH)
        m = M.make_o3()
        Xs = m[:-1].fit_transform(X)
        m[-1].fit(Xs, y, sample_weight=w)
    return m


# ---------------------------------------------------------------- 实验 A：5 个验证批次
val_sorted = val.sort_values("date")
batches = np.array_split(np.arange(len(val_sorted)), 5)
rows_a = []
for i, idx in enumerate(batches, 1):
    sub = val_sorted.iloc[idx]
    for kind, name in [("S1", "S1 基线 Lasso"), ("S2", "S2 高值加权")]:
        m = fit(kind, X_all, y_all)
        p = m.predict(sub[feats].values)
        met = M.reg_metrics(sub["y_next_o3_mda8"].values, p, HIGH)
        rows_a.append({"批次": f"第{i}批", "起始": str(sub.date.min().date()), "结束": str(sub.date.max().date()),
                       "天数": len(sub), "方案": name, "MAE": met["MAE"], "RMSE": met["RMSE"],
                       "R2": met["R2"], "高值段MAE": met["高值段MAE"], "正例数": int(sub.y_high90.sum())})
A = pd.DataFrame(rows_a)
A.to_csv(M.MODELING / "step7_batches.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- 实验 B：10 次训练样本重抽
rows_b = []
for seed in range(1, 11):
    rs = np.random.RandomState(seed)
    idx = rs.choice(len(X_all), size=len(X_all), replace=True)
    for kind, name in [("S1", "S1 基线 Lasso"), ("S2", "S2 高值加权")]:
        m = fit(kind, X_all[idx], y_all[idx])
        p = m.predict(Xv)
        met = M.reg_metrics(yv, p, HIGH)
        rows_b.append({"种子": seed, "方案": name, "MAE": met["MAE"], "RMSE": met["RMSE"],
                       "R2": met["R2"], "高值段MAE": met["高值段MAE"], "高值段Bias": met["高值段Bias"]})
B = pd.DataFrame(rows_b)
B.to_csv(M.MODELING / "step7_seeds.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- 汇总
summary = []
for tag, tab, group in [("实验A 验证批次", A, "批次"), ("实验B 训练重抽", B, "种子")]:
    for name, g in tab.groupby("方案"):
        summary.append({"实验": tag, "方案": name,
                        "MAE均值": g.MAE.mean(), "MAE标准差": g.MAE.std(ddof=1),
                        "MAE最小": g.MAE.min(), "MAE最大": g.MAE.max(),
                        "高值段MAE均值": g["高值段MAE"].mean(), "轮数": len(g)})
S = pd.DataFrame(summary)
S.to_csv(M.MODELING / "step7_summary.csv", index=False, encoding="utf-8-sig")

# 优劣是否翻转
rank_a = A.pivot_table(index="批次", columns="方案", values="MAE")
flip_a = int((rank_a.iloc[:, 0] < rank_a.iloc[:, 1]).sum())
rank_b = B.pivot_table(index="种子", columns="方案", values="MAE")
flip_b = int((rank_b.iloc[:, 0] < rank_b.iloc[:, 1]).sum())

# ---------------------------------------------------------------- 作图
fig, axes = M.plt.subplots(1, 2, figsize=(11.4, 4.0))
ax = axes[0]
x = np.arange(len(rank_a))
ax.plot(x, rank_a.iloc[:, 0], "o-", color=M.C_BLUE, ms=5, label="S1 基线 Lasso")
ax.plot(x, rank_a.iloc[:, 1], "s-", color=M.C_ORANGE, ms=5, label="S2 高值加权")
ax.set_xticks(x)
ax.set_xticklabels([f"第{i}批\n{b}" for i, b in enumerate(A.groupby('批次')['起始'].first(), 1)], fontsize=7.5)
M.fmt(ax, "实验 A：5 个连续验证批次的 MAE", None, "MAE (μg/m³)")
ax.legend(fontsize=8)

ax = axes[1]
ax.boxplot([B[B.方案 == "S1 基线 Lasso"].MAE, B[B.方案 == "S2 高值加权"].MAE],
           tick_labels=["S1 基线 Lasso", "S2 高值加权"], widths=0.5,
           medianprops=dict(color=M.C_RED))
for i, (name, c) in enumerate([("S1 基线 Lasso", M.C_BLUE), ("S2 高值加权", M.C_ORANGE)]):
    v = B[B.方案 == name].MAE.values
    ax.scatter(np.random.RandomState(0).normal(i + 1, 0.05, len(v)), v, s=14, color=c, alpha=0.8)
M.fmt(ax, "实验 B：10 次训练样本重抽的 MAE 分布", None, "MAE (μg/m³)")
fig.tight_layout()
fig.savefig(M.FIG_M / "fig_s7_stability.png")
M.plt.close(fig)

pd.set_option("display.width", 230)
print(A.round(2).to_string(index=False))
print("\n" + S.round(3).to_string(index=False))
print(f"\n实验A 中 S1 优于 S2 的批次数：{flip_a}/5；实验B 中：{flip_b}/10")
print("实验B 各轮差值(S2-S1) 均值 %.2f，标准差 %.2f" % ((B[B.方案 == 'S2 高值加权'].MAE.values -
                                                 B[B.方案 == 'S1 基线 Lasso'].MAE.values).mean(),
                                                (B[B.方案 == 'S2 高值加权'].MAE.values -
                                                 B[B.方案 == 'S1 基线 Lasso'].MAE.values).std(ddof=1)))
