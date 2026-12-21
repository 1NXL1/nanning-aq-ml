"""指南三 步骤2：参照方法与 7 种机器学习模型的初始比较（全部默认参数）。

统一：dev 训练、val 评估；三套任务（O3 回归 / PM2.5 回归 / 高值日分类）共用同一划分与特征。
产出：data/modeling/step2_*.csv、figures/stage3/fig_s2_*.png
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
dev, val, test = M.split_parts(d)
feats = M.feature_cols(d)
HIGH_THR = 143.2

rows, preds = [], {}

for key in ("o3", "pm25"):
    t = M.TARGETS[key]
    Xd, yd, _ = M.get_xy(dev, key, feats)
    Xv, yv, _ = M.get_xy(val, key, feats)

    # 参照方法
    for name, p in [("持续性(明天=今天)", M.persistence_pred(val, key)),
                    ("气候态(同月均值)", M.climatology_pred(dev, val, key))]:
        m = M.reg_metrics(yv, p, HIGH_THR)
        rows.append({"任务": t["name"], "task": key, "模型": name, "类别": "参照", **m})
        preds[(key, name)] = p

    for name, model in M.regressors().items():
        model.fit(Xd, yd)
        p = model.predict(Xv)
        m = M.reg_metrics(yv, p, HIGH_THR)
        rows.append({"任务": t["name"], "task": key, "模型": name, "类别": "机器学习", **m})
        preds[(key, name)] = p

reg = pd.DataFrame(rows)
reg.to_csv(M.MODELING / "step2_reg_compare.csv", index=False, encoding="utf-8-sig")

# 逐样本结果留档，供第 5 步案例分析
for key in ("o3", "pm25"):
    t = M.TARGETS[key]
    out = val[["date", t["col"]]].rename(columns={t["col"]: "y_true"}).reset_index(drop=True)
    out["o3_today"] = val["o3_mda8"].values
    out["pm25_today"] = val["pm25_mean"].values
    for name in [k[1] for k in preds if k[0] == key]:
        out[name] = preds[(key, name)]
    out.to_csv(M.MODELING / f"step2_pred_{key}.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- 分类任务
clf_rows = []
Xd, yd, _ = M.get_xy(dev, "high", feats)
Xv, yv, _ = M.get_xy(val, "high", feats)
yv = yv.astype(int)

rule = M.rule_high_pred(val, HIGH_THR)
clf_rows.append({"模型": "规则(今天已超标→报高值)", "类别": "参照", **M.clf_metrics(yv, rule.astype(float), 0.5)})

clf_probs = {"规则(今天已超标→报高值)": rule.astype(float)}
for name, model in M.classifiers().items():
    model.fit(Xd, yd)
    p = model.predict_proba(Xv)[:, 1]
    clf_rows.append({"模型": name, "类别": "机器学习", **M.clf_metrics(yv, p, 0.5)})
    clf_probs[name] = p

clf = pd.DataFrame(clf_rows)
clf.to_csv(M.MODELING / "step2_clf_compare.csv", index=False, encoding="utf-8-sig")
out = val[["date"]].reset_index(drop=True)
out["y_true"] = yv
for k, v in clf_probs.items():
    out[k] = v
out.to_csv(M.MODELING / "step2_pred_high.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- 作图
fig, axes = M.plt.subplots(1, 2, figsize=(11.5, 4.2))
for ax, key, title in zip(axes, ("o3", "pm25"), (M.FIGLAB["o3"], M.FIGLAB["pm25"])):
    sub = reg[reg.task == key].sort_values("MAE")
    colors = [M.C_GREY if c == "参照" else M.C_BLUE for c in sub["类别"]]
    ax.barh(sub["模型"], sub["MAE"], color=colors)
    ax.invert_yaxis()
    for i, v in enumerate(sub["MAE"]):
        ax.text(v + 0.08, i, f"{v:.2f}", va="center", fontsize=7.5)
    ax.set_xlim(0, sub["MAE"].max() * 1.18)
    M.fmt(ax, f"{title}：验证集 MAE（越小越好，灰=参照）", "MAE (μg/m³)")
fig.tight_layout()
fig.savefig(M.FIG_M / "fig_s2_reg_mae.png")
M.plt.close(fig)

sub = clf.sort_values("F1", ascending=False)
fig, ax = M.plt.subplots(figsize=(7.6, 3.6))
colors = [M.C_GREY if c == "参照" else M.C_ORANGE for c in sub["类别"]]
ax.barh(sub["模型"], sub["F1"], color=colors)
ax.invert_yaxis()
for i, v in enumerate(sub["F1"]):
    ax.text(v + 0.008, i, f"{v:.3f}", va="center", fontsize=7.5)
ax.set_xlim(0, max(0.6, sub["F1"].max() * 1.2))
M.fmt(ax, f"{M.FIGLAB['high']}识别：验证集 F1（灰=参照规则）", "F1")
fig.tight_layout()
fig.savefig(M.FIG_M / "fig_s2_clf_f1.png")
M.plt.close(fig)

pd.set_option("display.width", 200, "display.max_columns", 30)
print(reg.pivot_table(index="模型", columns="task", values="MAE").round(2))
print(clf[["模型", "F1", "Precision", "Recall", "PR_AUC", "预测正例数"]].round(3).to_string(index=False))
print("\n验证集正例数:", int(yv.sum()), "/", len(yv))
