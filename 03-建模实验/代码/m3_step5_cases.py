"""指南三 步骤5：分析模型表现与代表性案例。

对入选模型（O3: Lasso α=1；PM2.5: HistGB H2）在 2025 验证年上按月份、天气类型、
实际浓度区间、日际变化幅度分组查看误差，并抽取代表性案例。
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

m_o3 = M.make_o3().fit(dev[feats], dev["y_next_o3_mda8"])
m_pm = M.make_pm25().fit(dev[feats], dev["y_next_pm25_mean"])
m_hi = M.make_high().fit(dev[feats], dev["y_high90"])

v = val.reset_index(drop=True).copy()
v["pred_o3"] = m_o3.predict(v[feats])
v["pred_pm25"] = m_pm.predict(v[feats])
v["prob_high"] = m_hi.predict_proba(v[feats])[:, 1]
v["pred_high"] = (v.prob_high >= 0.5).astype(int)
v["err_o3"] = v.pred_o3 - v.y_next_o3_mda8
v["err_pm25"] = v.pred_pm25 - v.y_next_pm25_mean
v["abs_err_o3"] = v.err_o3.abs()
v["月份"] = v.date.dt.month
v["雨天"] = np.where(v.precip_sum > 0.5, "有降水", "无降水")
v["日际变化"] = pd.cut(v.o3_mda8_diff1.abs(), [-1, 5, 15, 100], labels=["平稳(<5)", "中等(5–15)", "剧烈(>15)"])
v["实际区间"] = pd.cut(v.y_next_o3_mda8, [0, 100, 120, 143.2, 400],
                       labels=["低(<100)", "中(100–120)", "偏高(120–143)", "高值(>143)"])

def agg(g):
    return pd.Series({
        "样本数": len(g),
        "O3_MAE": g.abs_err_o3.mean(),
        "O3_Bias": g.err_o3.mean(),
        "PM25_MAE": g.err_pm25.abs().mean(),
        "高值命中": int(((g.pred_high == 1) & (g.y_high90 == 1)).sum()),
        "高值漏报": int(((g.pred_high == 0) & (g.y_high90 == 1)).sum()),
        "高值误报": int(((g.pred_high == 1) & (g.y_high90 == 0)).sum()),
    })

groups = {}
for col in ["月份", "雨天", "日际变化", "实际区间"]:
    groups[col] = v.groupby(col, observed=True).apply(agg, include_groups=False).reset_index()
    groups[col].to_csv(M.MODELING / f"step5_group_{col}.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- 代表性案例
case_cols = ["date", "o3_mda8", "y_next_o3_mda8", "pred_o3", "err_o3", "pm25_mean",
             "y_next_pm25_mean", "pred_pm25", "prob_high", "y_high90", "precip_sum",
             "wind_speed_mean", "rh_mean", "t_max", "blh_max_imputed", "radiation_sum"]

# C1 误差最大的三天
c1 = v.nlargest(3, "abs_err_o3")[case_cols].assign(类型="最大绝对误差")
# C2 高值漏报（实际>143 但概率最低）
c2 = v[(v.y_high90 == 1) & (v.pred_high == 0)].nsmallest(3, "prob_high")[case_cols].assign(类型="高值漏报")
# C3 高值误报（实际<100 但概率最高）
c3 = v[(v.y_high90 == 0) & (v.pred_high == 1)].nlargest(3, "prob_high")[case_cols].assign(类型="高值误报")
# C4 秋季平稳但偏差大的连续段
c4 = v[v.月份.isin([10, 11])].nlargest(2, "abs_err_o3")[case_cols].assign(类型="秋冬过渡期误差")
cases = pd.concat([c1, c2, c3, c4], ignore_index=True)
cases.to_csv(M.MODELING / "step5_cases.csv", index=False, encoding="utf-8-sig")

# 季节偏差与月度序列（作图）
month_stat = v.groupby("月份").agg(MAE=("abs_err_o3", "mean"), Bias=("err_o3", "mean"),
                                  n=("err_o3", "size")).reset_index()

fig, axes = M.plt.subplots(1, 2, figsize=(11.6, 3.9))
ax = axes[0]
ax.bar(month_stat.月份, month_stat.MAE, color=M.C_BLUE, alpha=0.85, label="MAE")
ax.plot(month_stat.月份, month_stat.Bias, "o-", color=M.C_ORANGE, ms=3.5, label="平均偏差（预测−实测）")
ax.axhline(0, color=M.C_GREY, lw=0.8)
M.fmt(ax, "2025 验证年：O3 误差的月度分布", "月份", "μg/m³")
ax.legend(fontsize=7.5)

ax = axes[1]
ax.scatter(v.y_next_o3_mda8, v.pred_o3, s=12, alpha=0.65, color=M.C_BLUE, edgecolor="none")
lim = [40, 240]
ax.plot(lim, lim, "--", color=M.C_GREY, lw=0.9)
ax.axhline(HIGH, color=M.C_RED, lw=0.8, ls=":")
ax.axvline(HIGH, color=M.C_RED, lw=0.8, ls=":")
ax.set_xlim(lim); ax.set_ylim(lim)
M.fmt(ax, "O3 实测 vs 预测（红点线=高值阈值 143.2）", "实测 (μg/m³)", "预测 (μg/m³)")
fig.tight_layout()
fig.savefig(M.FIG_M / "fig_s5_error_diag.png")
M.plt.close(fig)

# 高值段散点：看压缩现象
fig, ax = M.plt.subplots(figsize=(5.6, 4.2))
hh = v[v.y_next_o3_mda8 >= 120]
ax.scatter(hh.y_next_o3_mda8, hh.pred_o3, s=26, color=M.C_ORANGE, alpha=0.8, edgecolor="none")
ax.plot([120, 240], [120, 240], "--", color=M.C_GREY, lw=0.9)
b = np.polyfit(hh.y_next_o3_mda8, hh.pred_o3, 1)
xs = np.linspace(120, 240, 10)
ax.plot(xs, np.polyval(b, xs), color=M.C_BLUE, lw=1.6, label=f"拟合斜率 {b[0]:.2f}")
M.fmt(ax, "高浓度段（实测≥120）预测压缩情况", "实测 (μg/m³)", "预测 (μg/m³)")
ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(M.FIG_M / "fig_s5_high_segment.png")
M.plt.close(fig)

v.to_csv(M.MODELING / "step5_val_predictions.csv", index=False, encoding="utf-8-sig")

pd.set_option("display.width", 240, "display.max_columns", 40)
for k, g in groups.items():
    print(f"\n== 按{k} ==")
    print(g.round(2).to_string(index=False))
print("\n== 案例 ==")
print(cases[["类型", "date", "o3_mda8", "y_next_o3_mda8", "pred_o3", "err_o3", "prob_high", "y_high90", "precip_sum", "wind_speed_mean"]].round(2).to_string(index=False))
print(f"\n高值日：实际 {(v.y_high90==1).sum()} 天，命中 {((v.pred_high==1)&(v.y_high90==1)).sum()}，"
      f"漏报 {((v.pred_high==0)&(v.y_high90==1)).sum()}，误报 {((v.pred_high==1)&(v.y_high90==0)).sum()}")
