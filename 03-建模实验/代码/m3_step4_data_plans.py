"""指南三 步骤4：调整数据方案并比较效果（每次只改一项，模型与参数固定）。

固定模型：O3 → Lasso(alpha=1.0)；PM2.5 → HistGB(H2: lr=0.05, iter=300, leaves=15)。
固定划分：dev 训练、val (2025 全年) 评估；固定指标 MAE / RMSE / R²。
特征筛选、截尾阈值、时间权重等统计量全部只用 dev 计算，val 不参与。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Lasso
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import m3_common as M

d = M.load()
# 派生特征：只用当日及以前的信息滚动计算，先在全表上构造再切分，不会引入未来信息
d["o3_roll14"] = d["o3_mda8"].rolling(14, min_periods=7).mean()
d["pm25_roll14"] = d["pm25_mean"].rolling(14, min_periods=7).mean()
d["o3_diff3"] = d["o3_mda8"] - d["o3_mda8"].shift(3)
d["no2_o3_ratio"] = d["no2_mean"] / d["o3_mda8"].clip(lower=1)
d["t_rad"] = d["t_max"] * d["radiation_sum"]
d["blh_rad"] = d["blh_max_imputed"] * d["radiation_sum"]
d["dryness"] = d["t_max"] - d["dew_point_mean"]
d["rainy"] = (d["precip_sum"] > 0.5).astype(int)
DERIVED = ["o3_roll14", "pm25_roll14", "o3_diff3", "no2_o3_ratio", "t_rad", "blh_rad", "dryness", "rainy"]
dev, val, _ = M.split_parts(d)
feats = M.feature_cols(M.load())
HIGH = 143.2
BLH = ["blh_max_imputed", "blh_missing"]


def lasso(alpha=1.0): return make_pipeline(StandardScaler(), Lasso(alpha=alpha, max_iter=50000))
def histgb(): return HistGradientBoostingRegressor(learning_rate=0.05, max_iter=300, max_leaf_nodes=15,
                                                   l2_regularization=0.0, min_samples_leaf=20, random_state=42)

# 在 dev 上做特征筛选与截尾阈值（不触碰 val）
sel_lasso = make_pipeline(StandardScaler(), Lasso(alpha=1.0, max_iter=50000)).fit(dev[feats], dev["y_next_o3_mda8"])
coef = sel_lasso[-1].coef_
selected = [f for f, c in zip(feats, coef) if abs(c) > 1e-8]
q_lo, q_hi = dev[feats].quantile(0.01), dev[feats].quantile(0.99)

PLANS = {}


def plan(name, desc, feats_use, dev_mask=None, weight=None, target_tf="none", winsor=False, alpha=1.0):
    PLANS[name] = dict(desc=desc, feats=feats_use, dev_mask=dev_mask, weight=weight,
                       target_tf=target_tf, winsor=winsor, alpha=alpha)


allf = feats
plan("A0 基准", "47 个特征，dev 全部 724 天", allf)
plan("A1 去掉边界层", "删除 blh_max_imputed、blh_missing（45 个特征）", [c for c in feats if c not in BLH])
plan("A2 精简特征", f"按 dev 上 Lasso(α=1) 非零系数保留 {len(selected)} 个特征", selected)
plan("A3 log 目标", "对标签取 log 训练后指数还原；α 需按 log 尺度重选（0.01）", allf, target_tf="log", alpha=0.01)
plan("A4 只用近 18 个月", "训练样本限定 2023-07-01 之后（约 550 天）", allf,
     dev_mask=dev.date >= "2023-07-01")
plan("A5 只用暖季训练", "训练样本限定 3—10 月，验证仍为 2025 全年", allf,
     dev_mask=dev.date.dt.month.isin([3, 4, 5, 6, 7, 8, 9, 10]))
plan("A6 输入 1%/99% 截尾", "按 dev 的 1%/99% 分位数截断输入特征（47 个特征）", allf, winsor=True)
plan("A7 近期样本加权", "时间衰减权重，半衰期 365 天（47 个特征）", allf, weight="decay")
plan("A8 增加派生特征", "新增 14 日滚动、3 日变化、NO₂/O₃ 比、辐射×温/边界层等 8 个特征（55 个特征）", allf + DERIVED)


def build(p, key):
    """返回训练矩阵、标签、权重、验证矩阵；派生特征首尾缺失的行直接剔除（仅 dev 受影响）。"""
    t = M.TARGETS[key]
    tr = dev if p["dev_mask"] is None else dev[p["dev_mask"].values]
    cols = p["feats"]
    Xd = tr[cols].copy()
    y = tr[t["col"]].values.astype(float)
    w = None
    if p["weight"] == "decay":
        w = (0.5 ** ((dev.date.max() - tr.date).dt.days.values / 365.0))
    if p["winsor"]:
        cols_w = [c for c in cols if c in q_lo.index]
        Xd[cols_w] = Xd[cols_w].clip(q_lo[cols_w], q_hi[cols_w], axis=1)
    keep = ~Xd.isna().any(axis=1).values
    Xd, y = Xd[keep], y[keep]
    if w is not None:
        w = w[keep]
    if p["target_tf"] == "log":
        y = np.log(y)
    Xv = val[cols].copy()
    Xv = Xv.fillna(Xd.median(numeric_only=True))
    return Xd, y, Xv, w, p["target_tf"], int(keep.sum())


rows = []
for name, p in PLANS.items():
    for key, factory in [("o3", lambda p=p: lasso(p["alpha"])), ("pm25", histgb)]:
        Xd, yd, Xv, w, tf, n = build(p, key)
        m = factory()
        if w is None:
            m.fit(Xd, yd)
        elif hasattr(m, "steps"):          # Pipeline：先缩放，再把权重交给最终估计器
            Xs = m[:-1].fit_transform(Xd)
            m[-1].fit(Xs, yd, sample_weight=w)
        else:
            m.fit(Xd, yd, sample_weight=w)
        pred = m.predict(Xv)
        if tf == "log":
            pred = np.exp(pred)
        met = M.reg_metrics(val[M.TARGETS[key]["col"]].values, pred, HIGH)
        rows.append({"方案": name, "调整内容": p["desc"], "task": key,
                     "特征数": len(p["feats"]), "训练样本数": int(n), **met})

tab = pd.DataFrame(rows)
tab.to_csv(M.MODELING / "step4_data_plans.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- 作图
fig, axes = M.plt.subplots(1, 2, figsize=(11.6, 4.0))
for ax, key in zip(axes, ("o3", "pm25")):
    sub = tab[tab.task == key].reset_index(drop=True)
    base = sub.loc[0, "MAE"]
    colors = [M.C_GREY if i == 0 else (M.C_GREEN if v < base else M.C_RED)
              for i, v in enumerate(sub.MAE)]
    ax.barh(sub["方案"], sub.MAE, color=colors)
    ax.invert_yaxis()
    for i, v in enumerate(sub.MAE):
        ax.text(v + 0.05, i, f"{v:.2f}", va="center", fontsize=7.5)
    ax.axvline(base, color=M.C_GREY, ls="--", lw=0.9)
    ax.set_xlim(0, sub.MAE.max() * 1.16)
    M.fmt(ax, f"{M.FIGLAB[key]}：不同数据方案的验证 MAE（虚线=A0 基准）", "MAE (μg/m³)")
fig.tight_layout()
fig.savefig(M.FIG_M / "fig_s4_data_plans.png")
M.plt.close(fig)

print(f"精简特征数 {len(selected)}：{', '.join(selected)}")
print(tab.pivot_table(index="方案", columns="task", values="MAE").round(2).to_string())
print(tab.pivot_table(index="方案", columns="task", values="训练样本数").to_string())
