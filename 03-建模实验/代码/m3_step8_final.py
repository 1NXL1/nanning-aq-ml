"""指南三 步骤8—9：确定最终方案，在预留的 2026 测试集上测试，并保存模型。

入选方案（按验证结果）：
  常规预报  O3  : M0 Lasso α=1（全样本 MAE 最优、稳定性最好）
  高值预警  O3  : S2 高值加权 Lasso（高值段 MAE/偏差最优，5 个验证批次里高值段 5 次全胜）
  PM2.5        : HistGB H2
  高值日概率    : 逻辑回归 C=0.5（作为概率口径与 S2 的阈值口径互补）
最终模型用 train 全部 1,089 天重训（dev + val），test 只在这里用一次。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import m3_common as M

d = M.load()
dev, val, test = M.split_parts(d)
train = pd.concat([dev, val]).sort_values("date")
feats = M.feature_cols(d)
HIGH = 143.2
OUT = C = M.C.ROOT / "models" / "stage3"
OUT.mkdir(parents=True, exist_ok=True)

Xt, yt_o3 = train[feats].values, train["y_next_o3_mda8"].values
Xs, ys = test[feats].values, test["y_next_o3_mda8"].values


def fit_lasso(X, y, w=None):
    m = M.make_o3()
    if w is None:
        m.fit(X, y)
    else:
        Xs_ = m[:-1].fit_transform(X)
        m[-1].fit(Xs_, y, sample_weight=w)
    return m


# ---------------------------------------------------------------- 训练最终模型
m_o3 = fit_lasso(Xt, yt_o3)
m_o3w = fit_lasso(Xt, yt_o3, 1.0 + 1.0 * (yt_o3 >= HIGH))
m_pm = M.make_pm25().fit(train[feats], train["y_next_pm25_mean"])
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
m_pm_ridge = make_pipeline(StandardScaler(), Ridge(alpha=300)).fit(train[feats], train["y_next_pm25_mean"])
m_hi = M.make_high().fit(train[feats], train["y_high90"])

# ---------------------------------------------------------------- 测试集评估
rows = []


def reg_row(name, pred, note=""):
    met = M.reg_metrics(ys, pred, HIGH)
    rows.append({"方案": name, "备注": note, **met})


reg_row("持续性(明天=今天)", test["o3_mda8"].values, "参照")
reg_row("气候态(2023—2025 同月均值)", M.climatology_pred(train, test, "o3"), "参照")
reg_row("M0 基线 Lasso", m_o3.predict(Xs), "常规预报入选")
reg_row("S2 高值加权 Lasso", m_o3w.predict(Xs), "高值预警入选")
reg_row("HistGB H2", M.make_pm25().fit(Xt, yt_o3).predict(Xs), "非线性对照")

pm = pd.DataFrame(rows)
pm.to_csv(M.MODELING / "step8_test_o3.csv", index=False, encoding="utf-8-sig")

# PM2.5 测试
pm25_rows = []
for name, pred in [("持续性(明天=今天)", test["pm25_mean"].values),
                   ("气候态(同月均值)", M.climatology_pred(train, test, "pm25")),
                   ("Ridge α=300（验证第二）", m_pm_ridge.predict(Xs)),
                   ("HistGB H2（入选）", m_pm.predict(Xs))]:
    met = M.reg_metrics(test["y_next_pm25_mean"].values, pred, 43.3)
    pm25_rows.append({"方案": name, **met})
pm25 = pd.DataFrame(pm25_rows)
pm25.to_csv(M.MODELING / "step8_test_pm25.csv", index=False, encoding="utf-8-sig")

# 高值日判定
y_hi = test["y_high90"].values.astype(int)
prob = m_hi.predict_proba(Xs)[:, 1]
pred_w = m_o3w.predict(Xs)
rule_rows = [
    {"判定方式": "独立逻辑回归（阈值 0.5）", **M.clf_metrics(y_hi, prob, 0.5)},
    {"判定方式": "规则：今天已超标", **M.clf_metrics(y_hi, M.rule_high_pred(test, HIGH).astype(float), 0.5)},
    {"判定方式": "S2 预测值 ≥143.2", **M.clf_metrics(y_hi, (pred_w >= HIGH).astype(float), 0.5)},
    {"判定方式": "两者取并（任一报警）", **M.clf_metrics(y_hi, np.maximum((pred_w >= HIGH).astype(float), (prob >= 0.5).astype(float)), 0.5)},
]
rules = pd.DataFrame(rule_rows)
rules.to_csv(M.MODELING / "step8_test_high.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- 分季节 / 分区间误差
tt = test.reset_index(drop=True).copy()
tt["pred_o3"] = m_o3.predict(Xs)
tt["pred_o3w"] = pred_w
tt["err"] = tt.pred_o3 - tt.y_next_o3_mda8
tt["季节"] = pd.cut(tt.date.dt.month, [0, 3, 6, 9, 12], labels=["1—3月", "4—6月", "7—9月", "10—12月"])
tt["区间"] = pd.cut(tt.y_next_o3_mda8, [0, 100, 120, 143.2, 400], labels=["低(<100)", "中(100–120)", "偏高(120–143)", "高值(>143)"])
season = tt.groupby("季节", observed=True).apply(
    lambda g: pd.Series({"天数": len(g), "MAE": g.err.abs().mean(), "Bias": g.err.mean(),
                         "高值日": int(g.y_high90.sum())}), include_groups=False).reset_index()
band = tt.groupby("区间", observed=True).apply(
    lambda g: pd.Series({"天数": len(g), "MAE": g.err.abs().mean(), "Bias": g.err.mean()}), include_groups=False).reset_index()
season.to_csv(M.MODELING / "step8_season.csv", index=False, encoding="utf-8-sig")
band.to_csv(M.MODELING / "step8_band.csv", index=False, encoding="utf-8-sig")
tt.to_csv(M.MODELING / "step8_test_predictions.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- 保存模型
bundle = {
    "o3_lasso": m_o3,
    "o3_lasso_weighted": m_o3w,
    "pm25_histgb": m_pm,
    "high_logit": m_hi,
    "pm25_ridge_alt": m_pm_ridge,
}
for name, model in bundle.items():
    joblib.dump(model, OUT / f"{name}.joblib", compress=3)

card = {
    "版本": "stage3-v1",
    "训练数据": f"{train.date.min().date()} — {train.date.max().date()}，共 {len(train)} 天",
    "特征": {"数量": len(feats), "列表": feats,
             "说明": "只用 t 日及以前可获得的观测与 t+1 日日历；按顺序输入，缺一不可"},
    "模型": {
        "o3_lasso": {"用途": "常规次日 O3 MDA8 预报", "类型": "StandardScaler + Lasso", "alpha": M.O3_ALPHA},
        "o3_lasso_weighted": {"用途": "高值预警（偏高以上更敏感）", "类型": "StandardScaler + Lasso(加权)",
                              "alpha": M.O3_ALPHA, "样本权重": "1 + I[y≥143.2]"},
        "pm25_histgb": {"用途": "次日 PM2.5 日均", "类型": "HistGradientBoostingRegressor",
                        "参数": M.HGB_PARAMS | {"random_state": 42}},
        "pm25_ridge_alt": {"用途": "PM2.5 备选（验证第二、测试更优，见报告局限）",
                           "类型": "StandardScaler + Ridge", "alpha": 300},
        "high_logit": {"用途": "次日高 O3 高值日概率", "类型": "StandardScaler + LogisticRegression",
                       "C": M.LOGIT_C, "标签": "y_high90（>143.2）", "阈值": 0.5},
    },
    "测试集结果": pm.set_index("方案").round(3).to_dict(orient="index"),
    "高值日结果": rules.set_index("判定方式").round(3).to_dict(orient="index"),
    "局限": ["测试年 O3 整体偏高（116.3 vs 训练期 106），存在分布漂移",
             "气象特征为再分析实况而非预报值（完美气象设定）",
             "污染物来自 CAMS 格点，与国控站观测有系统差"],
}
(M.C.ROOT / "models" / "stage3" / "model_card.json").write_text(
    json.dumps(card, ensure_ascii=False, indent=2), encoding="utf-8")

# ---------------------------------------------------------------- 作图
fig, ax = M.plt.subplots(figsize=(6.0, 4.6))
ax.scatter(ys, m_o3.predict(Xs), s=14, color=M.C_BLUE, alpha=0.6, label="M0 常规模型", edgecolor="none")
ax.scatter(ys, pred_w, s=14, color=M.C_ORANGE, alpha=0.55, label="S2 高值加权", edgecolor="none")
lim = [40, 260]
ax.plot(lim, lim, "--", color=M.C_GREY, lw=0.9)
ax.set_xlim(lim); ax.set_ylim(lim)
M.fmt(ax, "2026 预留测试集：O3 实测 vs 预测", "实测 (μg/m³)", "预测 (μg/m³)")
ax.legend(fontsize=8, loc="upper left")
fig.tight_layout()
fig.savefig(M.FIG_M / "fig_s8_test_scatter.png")
M.plt.close(fig)

fig, axes = M.plt.subplots(2, 1, figsize=(11.2, 5.6), sharex=True)
ax = axes[0]
ax.plot(tt.date, tt.y_next_o3_mda8, color=M.C_GREY, lw=1.0, label="实测")
ax.plot(tt.date, tt.pred_o3w, color=M.C_BLUE, lw=1.0, alpha=0.9, label="S2 主模型预测")
ax.axhline(HIGH, color=M.C_RED, lw=0.8, ls=":")
M.fmt(ax, "2026 测试集逐日对比", None, "O3 (μg/m³)")
ax.legend(fontsize=8, ncol=2, loc="upper left")

ax = axes[1]
ax.bar(tt.date, tt.err, width=1.0, color=np.where(tt.err < 0, M.C_BLUE, M.C_ORANGE))
ax.axhline(0, color=M.C_GREY, lw=0.8)
M.fmt(ax, "逐日误差（预测−实测）", None, "μg/m³")
fig.tight_layout()
fig.savefig(M.FIG_M / "fig_s8_test_series.png")
M.plt.close(fig)

fig, ax = M.plt.subplots(figsize=(7.2, 3.6))
x = np.arange(len(season))
ax.bar(x - 0.2, season.MAE, width=0.38, color=M.C_BLUE, label="MAE")
ax.bar(x + 0.2, season.Bias, width=0.38, color=M.C_ORANGE, label="偏差")
ax.axhline(0, color=M.C_GREY, lw=0.8)
ax.set_xticks(x); ax.set_xticklabels(season["季节"])
M.fmt(ax, "2026 测试集分季节误差", None, "μg/m³")
ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(M.FIG_M / "fig_s8_season.png")
M.plt.close(fig)

pd.set_option("display.width", 230)
print(pm.round(2).to_string(index=False))
print("\n" + pm25.round(2).to_string(index=False))
print("\n" + rules[["判定方式", "F1", "Precision", "Recall", "PR_AUC"]].round(3).to_string(index=False))
print("\n" + season.round(2).to_string(index=False))
print("\n" + band.round(2).to_string(index=False))
print("\n测试集高值日比例: %.1f%%（训练期 %.1f%%）" % (100 * y_hi.mean(), 100 * train.y_high90.mean()))
