"""指南三 步骤6：针对第 5 步发现的问题改进模型。

第 5 步定位到两个问题：
  P1 高浓度段系统性低估：实际 >143.2 的 40 天，平均偏差 −26.5 μg/m³、MAE 27.2，
     预测值整体被拉回均值（回归压缩）。
  P2 高值日漏报偏多：40 个高值日漏报 17 个（召回 0.575）；对“降水洗脱”“雨后回升”
     这类突变响应不足。

改进手段（均只改一处，其余设置与第 4 步基准 A0 一致）：
  I-a/I-b/I-c 高值加权训练：样本权重 1 + k·I[y≥143.2]，k = 0.5 / 1 / 2；
  I-d 高值专家模型：单独用 y≥130 的样本训练一个模型，当主模型预测 ≥130 时按 0.3 权重混入；
  I-e 双模型组合：Lasso + HistGB，权重由 dev 内时序交叉验证 OOF 预测确定（不看 val）；
  G 高值日判定改用回归结果（预测值 ≥143.2 即报高值），替代独立分类器。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from sklearn.model_selection import TimeSeriesSplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import m3_common as M

d = M.load()
dev, val, _ = M.split_parts(d)
feats = M.feature_cols(d)
HIGH = 143.2

Xd, yd = dev[feats].values, dev["y_next_o3_mda8"].values
Xv, yv = val[feats].values, val["y_next_o3_mda8"].values


def fit_lasso(X, y, w=None):
    m = M.make_o3()
    if w is None:
        m.fit(X, y)
    else:
        Xs = m[:-1].fit_transform(X)
        m[-1].fit(Xs, y, sample_weight=w)
    return m


# ---------------------------------------------- dev 内 OOF：确定组合权重
tscv = TimeSeriesSplit(n_splits=4)
oof_l, oof_h = np.zeros(len(yd)), np.zeros(len(yd))
for tr, te in tscv.split(Xd):
    oof_l[te] = fit_lasso(Xd[tr], yd[tr]).predict(Xd[te])
    oof_h[te] = M.make_pm25().fit(Xd[tr], yd[tr]).predict(Xd[te])
keep = (oof_l != 0) & (oof_h != 0)
res = minimize_scalar(lambda a: np.mean(np.abs(a * oof_l[keep] + (1 - a) * oof_h[keep] - yd[keep])),
                      bounds=(0, 1), method="bounded")
w_l = float(res.x)
print(f"OOF MAE：Lasso {np.mean(np.abs(oof_l[keep]-yd[keep])):.2f}，"
      f"HistGB {np.mean(np.abs(oof_h[keep]-yd[keep])):.2f}；组合权重 Lasso={w_l:.2f}")

# ---------------------------------------------- 各改进方案
rows, store = [], {}


def evaluate(name, pred, desc):
    met = M.reg_metrics(yv, pred, HIGH)
    rows.append({"方案": name, "说明": desc, **met})
    store[name] = pred


base = fit_lasso(Xd, yd)
evaluate("M0 基线", base.predict(Xv), "Lasso α=1（第 3、4 步入选，未改进）")
for tag, k in zip("abc", (0.5, 1.0, 2.0)):
    evaluate(f"I-{tag} 高值加权 k={k}",
             fit_lasso(Xd, yd, 1 + k * (yd >= HIGH)).predict(Xv),
             f"样本权重 1+{k}·I[y≥143.2]")

p_expert = base.predict(Xv).copy()
ex = fit_lasso(Xd[yd >= 130], yd[yd >= 130]).predict(Xv)
m130 = p_expert >= 130
p_expert[m130] = 0.7 * p_expert[m130] + 0.3 * ex[m130]
evaluate("I-d 高值专家模型", p_expert, "y≥130 子样本专家，预测≥130 时混入 30%")

p_blend = w_l * base.predict(Xv) + (1 - w_l) * M.make_pm25().fit(Xd, yd).predict(Xv)
evaluate("I-e Lasso+HistGB 组合", p_blend, f"按 OOF 最优权重 {w_l:.2f}/{1-w_l:.2f} 平均")

comp = pd.DataFrame(rows)
comp.to_csv(M.MODELING / "step6_improve.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------- 高值日判定规则对比
prob_val = M.make_high().fit(Xd, dev["y_high90"].values).predict_proba(Xv)[:, 1]
y_hi = val.y_high90.values.astype(int)
rule_rows = [
    {"判定方式": "独立逻辑回归（阈值 0.5）", **M.clf_metrics(y_hi, prob_val, 0.5)},
    {"判定方式": "规则：今天已超标", **M.clf_metrics(y_hi, M.rule_high_pred(val, HIGH).astype(float), 0.5)},
    {"判定方式": "M0 预测值 ≥143.2", **M.clf_metrics(y_hi, (store["M0 基线"] >= HIGH).astype(float), 0.5)},
    {"判定方式": "I-b 预测值 ≥143.2", **M.clf_metrics(y_hi, (store["I-b 高值加权 k=1.0"] >= HIGH).astype(float), 0.5)},
    {"判定方式": "I-e 预测值 ≥143.2", **M.clf_metrics(y_hi, (store["I-e Lasso+HistGB 组合"] >= HIGH).astype(float), 0.5)},
]
rules = pd.DataFrame(rule_rows)
rules.to_csv(M.MODELING / "step6_rules.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------- 第 5 步的两个问题是否改善
hi = yv >= HIGH
probe = pd.DataFrame([
    {"检查项": "全样本 MAE", "M0 基线": M.reg_metrics(yv, store["M0 基线"], HIGH)["MAE"],
     "I-b(加权)": M.reg_metrics(yv, store["I-b 高值加权 k=1.0"], HIGH)["MAE"],
     "I-e(组合)": M.reg_metrics(yv, store["I-e Lasso+HistGB 组合"], HIGH)["MAE"]},
    {"检查项": "高值段 MAE", "M0 基线": np.abs(store["M0 基线"][hi] - yv[hi]).mean(),
     "I-b(加权)": np.abs(store["I-b 高值加权 k=1.0"][hi] - yv[hi]).mean(),
     "I-e(组合)": np.abs(store["I-e Lasso+HistGB 组合"][hi] - yv[hi]).mean()},
    {"检查项": "高值段偏差", "M0 基线": (store["M0 基线"][hi] - yv[hi]).mean(),
     "I-b(加权)": (store["I-b 高值加权 k=1.0"][hi] - yv[hi]).mean(),
     "I-e(组合)": (store["I-e Lasso+HistGB 组合"][hi] - yv[hi]).mean()},
    {"检查项": "高值日漏报数", "M0 基线": int(((store["M0 基线"] < HIGH) & (yv >= HIGH)).sum()),
     "I-b(加权)": int(((store["I-b 高值加权 k=1.0"] < HIGH) & (yv >= HIGH)).sum()),
     "I-e(组合)": int(((store["I-e Lasso+HistGB 组合"] < HIGH) & (yv >= HIGH)).sum())},
])
probe.to_csv(M.MODELING / "step6_probe.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------- 作图
fig, axes = M.plt.subplots(1, 2, figsize=(11.6, 4.0))
order = comp["方案"].tolist()
ax = axes[0]
vals = comp.set_index("方案").loc[order, "MAE"].values
ax.bar(range(len(order)), vals, color=[M.C_GREY] + [M.C_BLUE] * (len(order) - 1))
for i, v in enumerate(vals):
    ax.text(i, v + 0.03, f"{v:.2f}", ha="center", fontsize=8)
ax.set_ylim(min(vals) * 0.97, max(vals) * 1.02)
ax.set_xticks(range(len(order)))
ax.set_xticklabels([o.split(" ")[0] for o in order], fontsize=8)
M.fmt(ax, "改进方案：验证集整体 MAE（M0 为未改进）", None, "MAE (μg/m³)")

ax = axes[1]
hv = comp.set_index("方案").loc[order, "高值段MAE"].values
bv = comp.set_index("方案").loc[order, "高值段Bias"].values
x = np.arange(len(order))
ax.bar(x - 0.2, hv, width=0.38, color=M.C_ORANGE, label="高值段 MAE")
ax.bar(x + 0.2, bv, width=0.38, color=M.C_BLUE, label="高值段偏差")
ax.axhline(0, color=M.C_GREY, lw=0.8)
ax.set_xticks(x)
ax.set_xticklabels([o.split(" ")[0] for o in order], fontsize=8)
M.fmt(ax, "高浓度段（实测>143.2）表现", None, "μg/m³")
ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(M.FIG_M / "fig_s6_improve.png")
M.plt.close(fig)

fig, ax = M.plt.subplots(figsize=(5.8, 4.4))
m = yv >= 110
ax.scatter(yv[m], store["M0 基线"][m], s=22, color=M.C_GREY, alpha=0.55, label="改进前 M0", edgecolor="none")
ax.scatter(yv[m], store["I-b 高值加权 k=1.0"][m], s=22, color=M.C_ORANGE, alpha=0.7, label="改进后 I-b", edgecolor="none")
ax.plot([110, 240], [110, 240], "--", color=M.C_BLUE, lw=0.9, label="理想 1:1")
M.fmt(ax, "高浓度段（实测≥110）：改进前后的收缩情况", "实测 (μg/m³)", "预测 (μg/m³)")
ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(M.FIG_M / "fig_s6_high_scatter.png")
M.plt.close(fig)

pd.set_option("display.width", 230, "display.max_columns", 30)
print(comp[["方案", "MAE", "RMSE", "R2", "Bias", "高值段MAE", "高值段Bias"]].round(2).to_string(index=False))
print("\n" + rules[["判定方式", "F1", "Precision", "Recall", "PR_AUC"]].round(3).to_string(index=False))
print("\n" + probe.round(2).to_string(index=False))
