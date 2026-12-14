"""指南三建模实验公共模块：数据读取、三段划分、评价指标、模型库、作图配置。

划分（沿用指南二的时间外推方案，只在训练时段内部再切出验证集）：
  dev  : 2023-01-08 — 2024-12-31   724 天  用于训练
  val  : 2025-01-01 — 2025-12-31   365 天  用于选模型 / 选参数 / 选数据方案
  test : 2026-01-01 — 2026-11-28   332 天  预留，只在第 8 步用一次
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import (ExtraTreesClassifier, ExtraTreesRegressor,
                              HistGradientBoostingClassifier,
                              HistGradientBoostingRegressor,
                              RandomForestClassifier, RandomForestRegressor)
from sklearn.linear_model import Lasso, LogisticRegression, Ridge
from sklearn.metrics import (accuracy_score, average_precision_score, brier_score_loss,
                             f1_score, mean_absolute_error, precision_score,
                             r2_score, recall_score, roc_auc_score)
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC, SVR

import config as C

MODELING = C.ROOT / "data" / "modeling"
FIG_M = C.FIGURES / "stage3"
MODELING.mkdir(parents=True, exist_ok=True)
FIG_M.mkdir(parents=True, exist_ok=True)

DEV_END = "2024-12-31"
VAL_START = "2025-01-01"
VAL_END = "2025-12-31"

# 图上标注用的纯 ASCII 名称（中文字体缺少下标字符 ₃/₂.₅，会显示方框）
FIGLAB = {"o3": "次日 O3 MDA8", "pm25": "次日 PM2.5 日均", "high": "次日 O3 高值日"}

TARGETS = {
    "o3": {"col": "y_next_o3_mda8", "kind": "reg", "unit": "μg/m³", "name": "次日 O₃ MDA8"},
    "pm25": {"col": "y_next_pm25_mean", "kind": "reg", "unit": "μg/m³", "name": "次日 PM2.5 日均"},
    "high": {"col": "y_high90", "kind": "clf", "unit": "", "name": "次日 O₃ 高值日"},
}

LABEL_COLS = ["y_next_o3_mda8", "y_next_pm25_mean", "y_next_pm10_mean",
              "y_next_o3_exceed", "y_high90", "y_pm25_high"]


def load() -> pd.DataFrame:
    d = pd.read_csv(C.FINAL / "model_dataset.csv", parse_dates=["date"])
    return d


def feature_cols(d: pd.DataFrame) -> list[str]:
    return [c for c in d.columns if c not in LABEL_COLS + ["date", "split"]]


def split_parts(d: pd.DataFrame):
    """返回 dev / val / test 三份数据。test 只在第 8 步调用。"""
    dev = d[(d.date <= DEV_END)].copy()
    val = d[(d.date >= VAL_START) & (d.date <= VAL_END)].copy()
    test = d[(d.date > VAL_END)].copy()
    assert len(dev) + len(val) == (d.split == "train").sum(), "划分与指南二不一致"
    return dev, val, test


def get_xy(df: pd.DataFrame, target_key: str, feats=None):
    t = TARGETS[target_key]
    feats = feats or feature_cols(df)
    return df[feats], df[t["col"]].values, feats


# ---------------------------------------------------------------- 回归评价
def reg_metrics(y_true, y_pred, high_thr: float) -> dict:
    err = y_pred - y_true
    hi = y_true >= high_thr
    return {
        "MAE": float(mean_absolute_error(y_true, y_pred)),
        "RMSE": float(np.sqrt(np.mean(err ** 2))),
        "R2": float(r2_score(y_true, y_pred)),
        "Bias": float(np.mean(err)),
        "高值段MAE": float(mean_absolute_error(y_true[hi], y_pred[hi])) if hi.sum() else np.nan,
        "高值段Bias": float(np.mean(err[hi])) if hi.sum() else np.nan,
        "MAPE": float(np.mean(np.abs(err) / np.clip(y_true, 1, None)) * 100),
    }


# ---------------------------------------------------------------- 分类评价
def clf_metrics(y_true, prob, thr: float = 0.5) -> dict:
    pred = (prob >= thr).astype(int)
    out = {
        "F1": float(f1_score(y_true, pred, zero_division=0)),
        "Precision": float(precision_score(y_true, pred, zero_division=0)),
        "Recall": float(recall_score(y_true, pred, zero_division=0)),
        "PR_AUC": float(average_precision_score(y_true, prob)),
        "ROC_AUC": float(roc_auc_score(y_true, prob)),
        "Brier": float(brier_score_loss(y_true, prob)),
        "Accuracy": float(accuracy_score(y_true, pred)),
        "预测正例数": int(pred.sum()),
    }
    return out


# ---------------------------------------------------------------- 模型库
def regressors(seed: int = 42) -> dict:
    """默认参数（sklearn 默认值），需要缩放的方法统一加 StandardScaler。"""
    return {
        "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        "Lasso": make_pipeline(StandardScaler(), Lasso(alpha=0.1, max_iter=50000)),
        "KNN": make_pipeline(StandardScaler(), KNeighborsRegressor(n_neighbors=5)),
        "SVR": make_pipeline(StandardScaler(), SVR(C=1.0, epsilon=0.1, kernel="rbf")),
        "决策树": __import__("sklearn.tree", fromlist=["DecisionTreeRegressor"]).DecisionTreeRegressor(random_state=seed),
        "随机森林": RandomForestRegressor(random_state=seed, n_jobs=-1),
        "极端随机树": ExtraTreesRegressor(random_state=seed, n_jobs=-1),
        "梯度提升(HistGB)": HistGradientBoostingRegressor(random_state=seed),
    }


def classifiers(seed: int = 42) -> dict:
    return {
        "逻辑回归": make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000)),
        "KNN": make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5)),
        "SVC": make_pipeline(StandardScaler(), SVC(C=1.0, probability=True, random_state=seed)),
        "决策树": __import__("sklearn.tree", fromlist=["DecisionTreeClassifier"]).DecisionTreeClassifier(random_state=seed),
        "随机森林": RandomForestClassifier(random_state=seed, n_jobs=-1),
        "极端随机树": ExtraTreesClassifier(random_state=seed, n_jobs=-1),
        "梯度提升(HistGB)": HistGradientBoostingClassifier(random_state=seed),
    }


# ---------------------------------------------------------------- 入选模型（第 3、4 步确定，后续步骤固定使用）
O3_ALPHA = 1.0
HGB_PARAMS = dict(learning_rate=0.05, max_iter=300, max_leaf_nodes=15,
                  l2_regularization=0.0, min_samples_leaf=20)
LOGIT_C = 0.5


def make_o3(alpha: float = O3_ALPHA):
    return make_pipeline(StandardScaler(), Lasso(alpha=alpha, max_iter=50000))


def make_pm25(params: dict | None = None, seed: int = 42):
    p = dict(HGB_PARAMS)
    p.update(params or {})
    return HistGradientBoostingRegressor(random_state=seed, **p)


def make_high(C: float = LOGIT_C, class_weight=None):
    return make_pipeline(StandardScaler(),
                         LogisticRegression(C=C, class_weight=class_weight, max_iter=3000))


# ---------------------------------------------------------------- 参照方法
def persistence_pred(df: pd.DataFrame, target_key: str):
    """非机器学习参照：明天 = 今天（持续性预报）。"""
    if target_key == "o3":
        return df["o3_mda8"].values
    if target_key == "pm25":
        return df["pm25_mean"].values
    raise ValueError(target_key)


def climatology_pred(dev: pd.DataFrame, df: pd.DataFrame, target_key: str):
    """非机器学习参照：训练期同月平均（气候态）。"""
    col = TARGETS[target_key]["col"]
    clim = dev.groupby(dev.date.dt.month)[col].mean()
    return df.date.dt.month.map(clim).values


def rule_high_pred(df: pd.DataFrame, thr: float):
    """分类参照规则：今天 O₃ 已超过阈值，就报明天高值日。"""
    return (df["o3_mda8"].values >= thr).astype(int)


def save_table(df: pd.DataFrame, name: str) -> Path:
    p = MODELING / f"{name}.csv"
    df.to_csv(p, index=False, encoding="utf-8-sig")
    return p


def save_json(obj, name: str) -> Path:
    p = MODELING / f"{name}.json"
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


# ---------------------------------------------------------------- 作图
import warnings                        # noqa: E402

import matplotlib                     # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt       # noqa: E402

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning, module="matplotlib")

plt.rcParams["font.family"] = ["Noto Sans CJK SC", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 130
plt.rcParams["savefig.bbox"] = "tight"
plt.rcParams["axes.grid"] = True
plt.rcParams["grid.alpha"] = 0.25
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False

C_BLUE, C_ORANGE, C_GREY, C_RED, C_GREEN = "#165DFF", "#FF7D00", "#8C8C8C", "#F53F3F", "#00B42A"


def fmt(ax, title=None, xlabel=None, ylabel=None):
    if title:
        ax.set_title(title, fontsize=11, pad=8)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=9)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=9)
    ax.tick_params(labelsize=8)
    return ax
