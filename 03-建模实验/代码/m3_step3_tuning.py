"""指南三 步骤3：对初始比较中排名靠前、仍有改进空间的模型测试多组参数。

每组参数固定同一 dev/val 划分、同一 47 个特征、同一评价指标，只改模型参数。
产出 data/modeling/step3_grid_*.csv 与 figures/stage3/fig_s3_*.png
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Lasso, LogisticRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import m3_common as M

d = M.load()
dev, val, _ = M.split_parts(d)
feats = M.feature_cols(d)
HIGH = 143.2
rows = []


def run(name, group, params, model_fn, tasks=("o3", "pm25")):
    for key in tasks:
        Xd, yd, _ = M.get_xy(dev, key, feats)
        Xv, yv, _ = M.get_xy(val, key, feats)
        m = model_fn().fit(Xd, yd)
        met = M.reg_metrics(yv, m.predict(Xv), HIGH)
        rows.append({"模型": name, "组": group, "参数": params, "task": key, **met})


# ---- Ridge：正则强度
for a in [0.1, 0.3, 1, 3, 10, 30, 100, 300, 1000, 3000]:
    run("Ridge", f"alpha={a}", f"alpha={a}",
        lambda a=a: make_pipeline(StandardScaler(), Ridge(alpha=a)))

# ---- Lasso：初始比较第一名，看稀疏化强度
for a in [0.005, 0.01, 0.02, 0.05, 0.08, 0.1, 0.15, 0.25, 0.5, 1.0, 2.0, 3.0]:
    run("Lasso", f"alpha={a}", f"alpha={a}",
        lambda a=a: make_pipeline(StandardScaler(), Lasso(alpha=a, max_iter=50000)))

# ---- 随机森林：树数、深度、叶节点样本、每次分裂特征比例
rf_grid = [
    ("初始: 100/None/1/1.0", 100, None, 1, 1.0),
    ("R2: 300/None/1/1.0", 300, None, 1, 1.0),
    ("R3: 500/None/2/0.5", 500, None, 2, 0.5),
    ("R4: 500/10/2/0.5", 500, 10, 2, 0.5),
    ("R5: 500/8/4/0.33", 500, 8, 4, 0.33),
    ("R6: 800/6/6/0.33", 800, 6, 6, 0.33),
]
for g, n, dep, leaf, mf in rf_grid:
    run("随机森林", g, f"n_estimators={n}, max_depth={dep}, min_samples_leaf={leaf}, max_features={mf}",
        lambda n=n, dep=dep, leaf=leaf, mf=mf: RandomForestRegressor(
            n_estimators=n, max_depth=dep, min_samples_leaf=leaf,
            max_features=mf, random_state=42, n_jobs=-1))

# ---- HistGB：学习率、迭代数、叶节点数、正则
hgb_grid = [
    ("初始: 0.1/100/31/20", 0.1, 100, 31, 0, 20),
    ("H2: 0.05/300/15/20", 0.05, 300, 15, 0, 20),
    ("H3: 0.05/400/31/40", 0.05, 400, 31, 0.0, 40),
    ("H4: 0.03/600/15/30+1.0", 0.03, 600, 15, 1.0, 30),
    ("H5: 0.02/800/7/40+1.0", 0.02, 800, 7, 1.0, 40),
    ("H6: 0.05/250/15/40+5.0", 0.05, 250, 15, 5.0, 40),
]
for g, lr, it, leaf, l2, msl in hgb_grid:
    run("梯度提升(HistGB)", g,
        f"learning_rate={lr}, max_iter={it}, max_leaf_nodes={leaf}, l2_regularization={l2}, min_samples_leaf={msl}",
        lambda lr=lr, it=it, leaf=leaf, l2=l2, msl=msl: HistGradientBoostingRegressor(
            learning_rate=lr, max_iter=it, max_leaf_nodes=leaf,
            l2_regularization=l2, min_samples_leaf=msl, random_state=42))

grid = pd.DataFrame(rows)
grid.to_csv(M.MODELING / "step3_grid.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- 分类：逻辑回归
cd_rows = []
Xd, yd, _ = M.get_xy(dev, "high", feats)
Xv, yv, _ = M.get_xy(val, "high", feats)
yv = yv.astype(int)
for C in [0.01, 0.05, 0.1, 0.5, 1, 3]:
    for cw, cwn in [(None, "不加权"), ("balanced", "平衡权重")]:
        m = make_pipeline(StandardScaler(), LogisticRegression(C=C, class_weight=cw, max_iter=3000)).fit(Xd, yd)
        p = m.predict_proba(Xv)[:, 1]
        for thr in [0.3, 0.5]:
            cd_rows.append({"C": C, "class_weight": cwn, "判定阈值": thr, **M.clf_metrics(yv, p, thr)})
cd = pd.DataFrame(cd_rows)
cd.to_csv(M.MODELING / "step3_grid_logreg.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- 作图
fig, axes = M.plt.subplots(1, 2, figsize=(11, 3.9))
for ax, name in zip(axes, ("Ridge", "Lasso")):
    sub = grid[grid.模型 == name]
    for key, c in [("o3", M.C_BLUE), ("pm25", M.C_ORANGE)]:
        s = sub[sub.task == key].copy()
        s["a"] = s["参数"].str.extract(r"alpha=([0-9.]+)").astype(float)
        s = s.sort_values("a")
        ax.plot(s.a, s.MAE / s.MAE.min(), "o-", color=c, ms=3.5,
                label=f"{M.FIGLAB[key]}（归一化）")
    ax.set_xscale("log")
    M.fmt(ax, f"{name}：正则强度对验证 MAE 的影响", "alpha（对数轴）", "MAE / 最小 MAE")
    ax.axhline(1.0, color=M.C_GREY, lw=0.8, ls="--")
    ax.legend(fontsize=7.5)
fig.tight_layout()
fig.savefig(M.FIG_M / "fig_s3_alpha.png")
M.plt.close(fig)

fig, axes = M.plt.subplots(2, 2, figsize=(11, 6.4))
for row, name in enumerate(("随机森林", "梯度提升(HistGB)")):
    sub = grid[grid.模型 == name]
    lab = list(dict.fromkeys(sub["组"]))
    x = np.arange(len(lab))
    for col, key in enumerate(("o3", "pm25")):
        ax = axes[row, col]
        s_ = sub[sub.task == key].set_index("组").loc[lab]
        ax.bar(x, s_.MAE, width=0.6, color=M.C_BLUE if key == "o3" else M.C_ORANGE)
        for i, v in enumerate(s_.MAE):
            ax.text(i, v + 0.02, f"{v:.2f}", ha="center", fontsize=6.8)
        pad = (s_.MAE.max() - s_.MAE.min()) or 1
        ax.set_ylim(s_.MAE.min() - pad * 1.6, s_.MAE.max() + pad * 1.6)
        ax.set_xticks(x)
        ax.set_xticklabels([l.split(":")[0] for l in lab], fontsize=7.5)
        M.fmt(ax, f"{name} · {M.FIGLAB[key]}", None, "MAE (μg/m³)")
fig.tight_layout()
fig.savefig(M.FIG_M / "fig_s3_trees.png")
M.plt.close(fig)

pd.set_option("display.width", 220)
for name in ("Ridge", "Lasso", "随机森林", "梯度提升(HistGB)"):
    sub = grid[grid.模型 == name]
    print(f"\n== {name} ==")
    print(sub.pivot_table(index="组", columns="task", values="MAE").round(2).to_string())
print("\n== 逻辑回归（按 F1 排序前 6）==")
print(cd.sort_values("F1", ascending=False).head(6)[["C", "class_weight", "判定阈值", "F1", "Recall", "Precision", "PR_AUC"]].round(3).to_string(index=False))
