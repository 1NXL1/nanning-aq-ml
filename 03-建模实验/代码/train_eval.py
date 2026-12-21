"""模型比较实验：次日 O3(MDA8) 回归 + 次日 O3 超标分类。

设定：只用 t 日及以前可获得的观测（气象、污染物、日历），预测 t+1 日。
      训练集 2023-01-01 ~ 2025-12-31，测试集 2026-01-01 ~ 2026-11-29（严格时间切分，不打乱）。

对照：持续性预测（明天=今天）、气候态（训练集同月均值）
模型：Ridge、随机森林、梯度提升（HistGradientBoosting）
指标：MAE / RMSE / R² / 偏差；超标分类用 Precision / Recall / F1

输出：data/processed/model_metrics.csv、figures/fig_pred_vs_obs.png、figures/fig_importance.png
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor, HistGradientBoostingClassifier
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.metrics import (mean_absolute_error, mean_squared_error, r2_score,
                             precision_score, recall_score, f1_score, confusion_matrix,
                             average_precision_score)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import joblib

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C

plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC", "WenQuanYi Zen Hei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

SPLIT_DATE = pd.Timestamp("2026-01-01")

WX = ["t_max", "t_min", "t_mean", "rh_mean", "rh_min", "dew_point_mean", "precip_sum",
      "pressure_mean", "cloud_mean", "wind_speed_mean", "wind_u_mean", "wind_v_mean",
      "radiation_sum", "blh_max"]
AQ = ["o3_mda8", "o3_mean", "pm25_mean", "pm10_mean", "no2_mean", "so2_mean", "co_max8h", "us_aqi_max"]
LAG = [f"{c}_lag{i}" for c in ["o3_mda8", "pm25_mean", "pm10_mean"] for i in (1, 2, 3)] + \
      [f"{c}_roll{n}" for c in ["o3_mda8", "pm25_mean", "pm10_mean"] for n in (3, 7)] + ["o3_mda8_diff1"]
CAL = ["dow", "month", "doy_sin", "doy_cos", "is_weekend", "is_day_off", "is_makeup_workday", "days_to_day_off"]

CN = {
    "t_max": "最高气温", "t_min": "最低气温", "t_mean": "平均气温", "rh_mean": "平均湿度",
    "rh_min": "最小湿度", "dew_point_mean": "露点", "precip_sum": "降水量",
    "pressure_mean": "气压", "cloud_mean": "云量", "wind_speed_mean": "平均风速",
    "wind_u_mean": "风场u分量", "wind_v_mean": "风场v分量", "radiation_sum": "太阳辐射",
    "blh_max": "边界层高度", "o3_mda8": "当日O3(MDA8)", "o3_mean": "当日O3均值",
    "pm25_mean": "当日PM2.5", "pm10_mean": "当日PM10", "no2_mean": "当日NO2",
    "so2_mean": "当日SO2", "co_max8h": "当日CO最大8h", "us_aqi_max": "当日AQI最大值",
    "o3_mda8_lag1": "O3滞后1天", "o3_mda8_lag2": "O3滞后2天", "o3_mda8_lag3": "O3滞后3天",
    "o3_mda8_roll3": "O3近3天均值", "o3_mda8_roll7": "O3近7天均值",
    "pm25_mean_lag1": "PM2.5滞后1天", "pm25_mean_lag2": "PM2.5滞后2天", "pm25_mean_lag3": "PM2.5滞后3天",
    "pm25_mean_roll3": "PM2.5近3天均值", "pm25_mean_roll7": "PM2.5近7天均值",
    "pm10_mean_lag1": "PM10滞后1天", "pm10_mean_lag2": "PM10滞后2天", "pm10_mean_lag3": "PM10滞后3天",
    "pm10_mean_roll3": "PM10近3天均值", "pm10_mean_roll7": "PM10近7天均值",
    "o3_mda8_diff1": "O3日变化",
    "next_dow": "次日星期", "next_month": "次日月份", "next_doy_sin": "次日年周期sin",
    "next_doy_cos": "次日年周期cos", "next_is_weekend": "次日周末", "next_is_day_off": "次日放假",
    "next_is_makeup_workday": "次日补班", "next_days_to_day_off": "距节假日天数",
}


def load() -> pd.DataFrame:
    df = pd.read_csv(C.PROCESSED / "daily_dataset.csv", parse_dates=["date"], index_col="date")
    # 目标日的日历特征（日历可提前获得，因此把日历前移一天不构成信息泄露）
    for c in ["dow", "month", "doy_sin", "doy_cos", "is_weekend", "is_day_off", "is_makeup_workday", "days_to_day_off"]:
        df[f"next_{c}"] = df[c].shift(-1)
    return df


def xy(df: pd.DataFrame, target: str):
    feats = WX + AQ + LAG + [f"next_{c}" for c in CAL]
    d = df.dropna(subset=feats + [target])
    X = d[feats].astype(float)
    y = d[target].astype(float)
    return X, y, feats


def metrics(y_true, y_pred) -> dict:
    return {
        "MAE": mean_absolute_error(y_true, y_pred),
        "RMSE": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "R2": r2_score(y_true, y_pred),
        "Bias": float(np.mean(np.asarray(y_pred) - np.asarray(y_true))),
        "n_test": int(len(y_true)),
    }


def run_regression(df: pd.DataFrame, target: str, label_cn: str) -> pd.DataFrame:
    X, y, feats = xy(df, target)
    train = X.index < SPLIT_DATE
    Xtr, ytr, Xte, yte = X[train], y[train], X[~train], y[~train]
    print(f"\n== 回归目标 {target}: 训练 {len(Xtr)} 天 / 测试 {len(Xte)} 天 ==")

    rows = []

    # 1) 持续性：明天 = 今天
    base_col = "o3_mda8" if "o3" in target else "pm25_mean"
    persist = Xte[base_col]
    rows.append({"model": "持续性(今天=明天)", **metrics(yte, persist.values)})

    # 2) 气候态：训练集该月均值
    clim = ytr.groupby(Xtr["next_month"]).mean()
    clim_pred = Xte["next_month"].map(clim)
    rows.append({"model": "气候态(同月均值)", **metrics(yte, clim_pred.values)})

    # 3) Ridge
    ridge = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    ridge.fit(Xtr, ytr)
    rows.append({"model": "Ridge 回归", **metrics(yte, ridge.predict(Xte))})

    # 4) 随机森林
    rf = RandomForestRegressor(n_estimators=400, min_samples_leaf=2, max_features=0.6,
                               random_state=42, n_jobs=-1)
    rf.fit(Xtr, ytr)
    rows.append({"model": "随机森林", **metrics(yte, rf.predict(Xte))})

    # 5) 梯度提升（对缺失值鲁棒）
    hgb = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.06, max_leaf_nodes=31,
                                        l2_regularization=1.0, random_state=42)
    hgb.fit(Xtr, ytr)
    rows.append({"model": "梯度提升(HistGB)", **metrics(yte, hgb.predict(Xte))})

    res = pd.DataFrame(rows)
    print(res.round(3).to_string(index=False))
    res.to_csv(C.PROCESSED / f"metrics_{target}.csv", index=False, encoding="utf-8-sig")

    # 保存最优线性模型与测试集预测（供 demo、官方对照复用）
    model_dir = C.ROOT / "models"
    model_dir.mkdir(exist_ok=True)
    joblib.dump({"model": ridge, "features": feats}, model_dir / f"ridge_{target}.joblib")
    pd.DataFrame({"date": Xte.index, "y_true": yte.values, "ridge_pred": ridge.predict(Xte),
                  "persist_pred": persist.values}).to_csv(
        C.PROCESSED / f"test_pred_{target}.csv", index=False, encoding="utf-8-sig")

    # 预测 vs 观测图
    fig, ax = plt.subplots(figsize=(6.2, 5.6))
    ax.scatter(yte, ridge.predict(Xte), s=10, alpha=0.65, color="#165DFF",
               label="Ridge (R²=%.2f)" % res.loc[2, "R2"])
    ax.scatter(yte, persist, s=6, alpha=0.35, color="#FF7D00", label="持续性基线")
    lim = [0, max(yte.max(), 200) * 0.95]
    ax.plot(lim, lim, "k--", lw=0.8, label="理想线 y=x")
    lab = label_cn.replace("O₃", "O3")
    ax.set_xlabel("实际 " + lab + "（μg/m³）"); ax.set_ylabel("预测 " + lab + "（μg/m³）")
    ax.set_title(f"测试集（2026年）预测效果：{label_cn}".replace("O₃", "O3"))
    ax.legend(fontsize=9); ax.grid(alpha=0.3)
    plt.tight_layout(); plt.savefig(C.FIGURES / f"fig_pred_{target}.png", dpi=160); plt.close()
    return res, hgb, rf, feats, Xte, yte


def run_classification(df: pd.DataFrame) -> pd.DataFrame:
    """辅助任务：识别次日“高 O3 日”。

    阈值不直接使用国标 160 μg/m³：CAMS 格点产品在南宁高值端比国控站偏高约 20 μg/m³，
    绝对阈值会产生大量“假超标”。因此以训练期次日 MDA8 的 90 分位作为高值阈值，
    任务表述为“高 O3 潜势日识别”，阈值在训练集上确定，测试集不参与定阈值。
    """
    target = "y_next_o3_mda8"
    X, y, feats = xy(df, target)
    train = X.index < SPLIT_DATE
    Xtr, ytr, Xte, yte = X[train], y[train], X[~train], y[~train]
    thr = float(np.round(ytr.quantile(0.90), 1))
    ytr_c, yte_c = (ytr >= thr).astype(int), (yte >= thr).astype(int)
    print(f"\n== 分类目标 {target} >= {thr} μg/m³（训练集90分位）: 训练 {len(Xtr)} 天（正例 {int(ytr_c.sum())}）"
          f" / 测试 {len(Xte)} 天（正例 {int(yte_c.sum())}，占 {yte_c.mean():.1%}）==")

    def cls_metrics(name, pred, prob=None):
        return {"model": name,
                "Precision": precision_score(yte_c, pred, zero_division=0),
                "Recall": recall_score(yte_c, pred, zero_division=0),
                "F1": f1_score(yte_c, pred, zero_division=0),
                "PR_AUC": average_precision_score(yte_c, prob) if prob is not None else np.nan,
                "正例数": int(yte_c.sum())}

    rows = []
    # 持续性规则：今天高 -> 明天高
    rows.append(cls_metrics("持续性规则(今天=明天)", (Xte["o3_mda8"] >= thr).astype(int).values))

    # 逻辑回归（平衡类权重）作为线性对照
    lr = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=3000))
    lr.fit(Xtr, ytr_c)
    prob_lr = lr.predict_proba(Xte)[:, 1]
    rows.append(cls_metrics("逻辑回归(阈值0.5)", (prob_lr >= 0.5).astype(int), prob_lr))

    # 梯度提升
    clf = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.06, max_leaf_nodes=15,
                                         l2_regularization=1.0, class_weight="balanced", random_state=42)
    clf.fit(Xtr, ytr_c)
    prob = clf.predict_proba(Xte)[:, 1]
    rows.append(cls_metrics("HistGB 分类(阈值0.5)", (prob >= 0.5).astype(int), prob))
    rows.append(cls_metrics("HistGB 分类(阈值0.3，偏召回)", (prob >= 0.3).astype(int), prob))

    dfm = pd.DataFrame(rows)
    print(dfm.round(3).to_string(index=False))
    print("混淆矩阵(HistGB 阈值0.5):\n", confusion_matrix(yte_c, (prob >= 0.5).astype(int)))
    dfm.to_csv(C.PROCESSED / "metrics_o3_high_classifier.csv", index=False, encoding="utf-8-sig")
    model_dir = C.ROOT / "models"
    model_dir.mkdir(exist_ok=True)
    joblib.dump({"model": lr, "features": feats, "threshold": thr}, model_dir / "highday_lr.joblib")
    pd.DataFrame({"date": Xte.index, "prob_high": prob_lr, "y_high": yte_c.values}).to_csv(
        C.PROCESSED / "test_pred_highday.csv", index=False, encoding="utf-8-sig")
    return dfm, prob, yte_c


def plot_importance(model, feats, Xtr):
    try:
        imp = pd.Series(model.feature_importances_, index=feats).sort_values()
    except AttributeError:
        return
    top = imp.tail(15)
    top.index = [CN.get(x, x) for x in top.index]
    fig, ax = plt.subplots(figsize=(6.5, 5))
    ax.barh(top.index, top.values, color="#165DFF")
    ax.set_title("特征重要性（随机森林，前15）")
    ax.tick_params(labelsize=8)
    plt.tight_layout(); plt.savefig(C.FIGURES / "fig_importance.png", dpi=160); plt.close()


if __name__ == "__main__":
    df = load()
    res_o3, hgb_o3, rf_o3, feats, Xte, yte = run_regression(df, "y_next_o3_mda8", "次日 O₃ MDA8")
    res_pm, hgb_pm, rf_pm, _, _, _ = run_regression(df, "y_next_pm25_mean", "次日 PM2.5 日均")
    cls_df, prob, ytest = run_classification(df)
    plot_importance(rf_o3, feats, None)
    print("\n全部指标已保存到 data/processed/")
