"""桌面应用核心服务层：资源定位、数据与模型加载、特征组装、预测、在线取数、批量预测。

设计说明
--------
* 模型与特征口径完全沿用「指南三」保存的模型（models/stage3/），特征顺序取自 model_card.json，
  保证桌面端与命令行 demo（03-建模实验/代码/m3_predict.py）得到一致的预测结果。
* 三种数据接入方式：
    - replay：历史回放，直接使用最终建模表中该日已算好的 47 维特征（与训练完全同口径）；
    - manual：手动录入当日观测，滞后/滚动特征由内置历史序列重算，未录入的气象要素用同月历史中位数补齐；
    - live  ：在线获取 Open-Meteo 实况（空气质量 + 气象），按与 build_dataset.py 相同的小时→日聚合规则汇总。
"""
from __future__ import annotations

import json
import math
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

APP_TITLE = "南宁市空气质量次日预测与高值日识别系统"
APP_VERSION = "1.0.0"
LAT, LON = 22.817, 108.366
TZ = "Asia/Shanghai"

# 当日可观测的 21 个日尺度要素（与 finalize_dataset.py 的 FEATURES 前 21 项一致）
DAILY_COLS = [
    "o3_mda8", "o3_mean", "pm25_mean", "pm10_mean", "no2_mean", "so2_mean", "co_max8h",
    "t_max", "t_min", "t_mean", "rh_mean", "rh_min", "dew_point_mean", "precip_sum",
    "pressure_mean", "cloud_mean", "wind_speed_mean", "wind_u_mean", "wind_v_mean",
    "radiation_sum", "blh_max_imputed",
]

FIELD_LABELS = {
    "o3_mda8": ("O₃ 日最大 8 小时均值", "μg/m³"),
    "o3_mean": ("O₃ 日均浓度", "μg/m³"),
    "pm25_mean": ("PM2.5 日均浓度", "μg/m³"),
    "pm10_mean": ("PM10 日均浓度", "μg/m³"),
    "no2_mean": ("NO₂ 日均浓度", "μg/m³"),
    "so2_mean": ("SO₂ 日均浓度", "μg/m³"),
    "co_max8h": ("CO 最大 8 小时均值", "μg/m³"),
    "t_max": ("最高气温", "°C"),
    "t_min": ("最低气温", "°C"),
    "t_mean": ("平均气温", "°C"),
    "rh_mean": ("平均相对湿度", "%"),
    "rh_min": ("最小相对湿度", "%"),
    "dew_point_mean": ("平均露点温度", "°C"),
    "precip_sum": ("日累计降水", "mm"),
    "pressure_mean": ("平均海平面气压", "hPa"),
    "cloud_mean": ("平均云量", "%"),
    "wind_speed_mean": ("平均风速", "m/s"),
    "wind_u_mean": ("纬向风分量（东正）", "m/s"),
    "wind_v_mean": ("经向风分量（北正）", "m/s"),
    "radiation_sum": ("太阳短波辐射累计", "MJ/m²"),
    "blh_max_imputed": ("边界层高度日最大值", "m"),
}

FIELD_RANGES = {
    "o3_mda8": (0, 600), "o3_mean": (0, 500), "pm25_mean": (0, 500), "pm10_mean": (0, 800),
    "no2_mean": (0, 500), "so2_mean": (0, 800), "co_max8h": (0, 5000),
    "t_max": (-20, 60), "t_min": (-30, 50), "t_mean": (-30, 55),
    "rh_mean": (0, 100), "rh_min": (0, 100), "dew_point_mean": (-40, 40),
    "precip_sum": (0, 500), "pressure_mean": (850, 1100), "cloud_mean": (0, 100),
    "wind_speed_mean": (0, 60), "wind_u_mean": (-40, 40), "wind_v_mean": (-40, 40),
    "radiation_sum": (0, 60), "blh_max_imputed": (0, 5000),
}

IAQI_LIMITS = [0, 50, 100, 150, 200, 300, 400, 500]
IAQI_BP = {
    "pm25_24h": [0, 35, 75, 115, 150, 250, 350, 500],
    "pm10_24h": [0, 50, 150, 250, 350, 420, 500, 600],
    "so2_24h": [0, 50, 150, 475, 800, 1600, 2100, 2620],
    "no2_24h": [0, 40, 80, 180, 280, 565, 750, 940],
    "co_24h": [0, 2, 4, 14, 24, 36, 48, 60],
    "o3_8h": [0, 100, 160, 215, 265, 800],
}
GRADE_BINS = [(50, "优"), (100, "良"), (150, "轻度污染"), (200, "中度污染"), (300, "重度污染"), (10 ** 9, "严重污染")]

GRADE_ADVICE = {
    "优": "空气质量令人满意，各类人群可正常户外活动。",
    "良": "空气质量可接受，极少数敏感人群应减少长时间户外剧烈运动。",
    "轻度污染": "儿童、老年人及心脏病、呼吸系统疾病患者应减少长时间、高强度的户外锻炼。",
    "中度污染": "敏感人群应避免户外活动，一般人群适量减少户外运动。",
    "重度污染": "建议儿童、老年人和病人留在室内，一般人群减少户外活动。",
    "严重污染": "建议留在室内并关闭门窗，避免户外活动，必要时佩戴口罩。",
}


# ---------------------------------------------------------------- 资源与 AQI
def resource_root() -> Path:
    """打包后指向 PyInstaller 的资源目录，源码运行指向仓库根目录。"""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[2]


def asset(rel: str) -> Path:
    """优先使用 assets/ 下随程序分发的资源，其次回退到仓库中的原始路径（便于源码调试）。"""
    for base in (resource_root() / "assets", resource_root()):
        p = base / rel
        if p.exists():
            return p
    return resource_root() / "assets" / rel


def iaqi(conc: float, pollutant: str) -> float:
    bp = IAQI_BP[pollutant]
    n = min(len(bp), len(IAQI_LIMITS))
    if conc is None or (isinstance(conc, float) and math.isnan(conc)) or conc <= 0:
        return 0.0
    if conc >= bp[n - 1]:
        return float(IAQI_LIMITS[n - 1])
    for i in range(1, n):
        if conc <= bp[i]:
            lo_c, hi_c = bp[i - 1], bp[i]
            lo_i, hi_i = IAQI_LIMITS[i - 1], IAQI_LIMITS[i]
            return lo_i + (hi_i - lo_i) * (conc - lo_c) / (hi_c - lo_c)
    return float(IAQI_LIMITS[n - 1])


LEVELS = ["优", "良", "轻度污染", "中度污染", "重度污染", "严重污染"]
LEVEL_IDX = {g: i for i, g in enumerate(LEVELS)}


def worst_grade(text: str) -> str:
    """把“优-良”“良—轻度污染”这类区间等级取较差的一档（与指南三 compare_official.py 同口径）。"""
    import re
    t = str(text).replace("艮", "良")
    parts = [p for p in re.split(r"[-—–一－]", t) if p in LEVEL_IDX]
    return max(parts, key=lambda x: LEVEL_IDX[x]) if parts else t


def grade_of(aqi: float) -> str:
    for th, g in GRADE_BINS:
        if aqi <= th:
            return g
    return "严重污染"


# ---------------------------------------------------------------- 结果结构
@dataclass
class PredictionResult:
    obs_date: str
    target_date: str
    来源: str
    o3: float
    o3_alt: float
    pm25: float
    aqi: float
    等级: str
    高值日概率: float
    报警: bool
    o3_阈值: float
    实测_o3: float | None = None
    实测_pm25: float | None = None
    补齐字段: list[str] = field(default_factory=list)
    提示: list[str] = field(default_factory=list)

    @property
    def advice(self) -> str:
        return GRADE_ADVICE.get(self.等级, "")

    def rows(self) -> list[tuple[str, str, str]]:
        """(指标, 数值, 含义) —— 供界面表格与报告使用。"""
        aqi_txt = f"{self.aqi:.0f}"
        prob_txt = f"{self.高值日概率:.1%}"
        return [
            ("次日 O₃ MDA8", f"{self.o3:.1f} μg/m³",
             "预测日 O₃ 日最大 8 小时滑动平均峰值，是 O₃ 污染判定的核心指标"),
            ("次日 PM2.5 日均", f"{self.pm25:.1f} μg/m³",
             "预测日 PM2.5 24 小时平均浓度，反映颗粒物污染水平"),
            ("预测 AQI / 等级", f"{aqi_txt} · {self.等级}",
             "按 HJ 633—2012 由 O₃-8h 与 PM2.5-24h 的 IAQI 取最大值换算的公众等级"),
            ("高 O₃ 高值日概率", prob_txt,
             f"次日 O₃ 超过训练集 90 分位（{self.o3_阈值:.1f} μg/m³）的概率，"
             + ("达到 0.5，触发高值日预警" if self.报警 else "低于 0.5，不触发预警")),
        ]


# ---------------------------------------------------------------- 服务
class AQService:
    def __init__(self):
        card_path = asset("models/stage3/model_card.json")
        self.card = json.loads(Path(card_path).read_text(encoding="utf-8"))
        self.features: list[str] = self.card["特征"]["列表"]
        self.o3_threshold = 143.2
        self.pm25_threshold = 43.3

        self.models = {
            "o3_lasso_weighted": joblib.load(asset("models/stage3/o3_lasso_weighted.joblib")),
            "o3_lasso": joblib.load(asset("models/stage3/o3_lasso.joblib")),
            "pm25_histgb": joblib.load(asset("models/stage3/pm25_histgb.joblib")),
            "pm25_ridge_alt": joblib.load(asset("models/stage3/pm25_ridge_alt.joblib")),
            "high_logit": joblib.load(asset("models/stage3/high_logit.joblib")),
        }

        df = pd.read_csv(asset("data/final/model_dataset.csv"), parse_dates=["date"])
        self.df = df.set_index("date").sort_index()
        self.holidays = pd.read_csv(asset("data/raw/holidays.csv"), parse_dates=["date"])
        self.aqi_df = pd.read_csv(asset("data/processed/daily_aqi.csv"), parse_dates=["date"]).set_index("date")
        self.official = pd.read_csv(asset("data/raw/official_forecast_daily.csv"), parse_dates=["date", "publish_date"])
        tp = pd.read_csv(asset("data/modeling/step8_test_predictions.csv"), parse_dates=["date"])
        self.test_pred = tp.set_index("date").sort_index()
        # 测试集的 PM2.5 预测（原表只存了 O₃，这里用同一模型补齐，供评估图表使用）
        self.test_pred["pred_pm25"] = self.models["pm25_histgb"].predict(self.test_pred[self.features])
        self.official_monthly = pd.read_csv(asset("data/cleaned/official_monthly.csv"))
        self._month_median_cache: dict[int, pd.Series] = {}

    # ------------------------------------------------------------ 工具
    def month_median(self, month: int) -> pd.Series:
        if month not in self._month_median_cache:
            sub = self.df[self.df["month"] == month][DAILY_COLS]
            self._month_median_cache[month] = sub.median(numeric_only=True)
        return self._month_median_cache[month]

    def last_data_date(self) -> str:
        return str(self.df.dropna(subset=["y_next_o3_mda8"]).index.max().date())

    def _calendar(self, day: pd.Timestamp) -> dict[str, float]:
        doy = day.day_of_year
        hol = self.holidays.copy()
        hol["date"] = hol["date"].dt.normalize()
        row = hol[hol["date"] == day]
        is_off = int(bool(row["is_day_off"].any())) if len(row) else 0
        is_makeup = int(bool((row["type"] == "makeup_workday").any())) if len(row) else 0
        off_dates = hol.loc[hol["is_day_off"], "date"].sort_values()
        if len(off_dates):
            diff = (off_dates - day) / pd.Timedelta(days=1)
            nearest = float(diff.iloc[int(np.abs(diff.values).argmin())])
        else:
            nearest = float("nan")
        return {
            "dow": float(day.day_of_week),
            "month": float(day.month),
            "doy": float(doy),
            "doy_sin": float(np.sin(2 * np.pi * doy / 365.25)),
            "doy_cos": float(np.cos(2 * np.pi * doy / 365.25)),
            "is_weekend": float(day.day_of_week >= 5),
            "is_day_off": float(is_off),
            "is_makeup_workday": float(is_makeup),
            "days_to_day_off": nearest,
        }

    def _past_value(self, key: str, day: pd.Timestamp, fallback: float) -> float:
        if day in self.df.index:
            v = float(self.df.loc[day, key])
            if not math.isnan(v):
                return v
        return fallback

    # ------------------------------------------------------------ 特征组装
    def build_features(self, obs_date: str, overrides: dict[str, float] | None = None,
                       exact: bool | None = None) -> tuple[pd.DataFrame, list[str]]:
        """返回 (1×47 特征表, 被补齐的字段列表)。exact=True 时直接取已算好的历史特征。"""
        day = pd.Timestamp(obs_date).normalize()
        overrides = {k: float(v) for k, v in (overrides or {}).items() if v is not None and not pd.isna(v)}
        if exact is None:
            exact = (day in self.df.index) and not overrides
        if exact and day in self.df.index:
            return self.df.loc[[day], self.features].copy(), []

        med = self.month_median(day.month)
        values: dict[str, float] = {}
        filled: list[str] = []
        for k in DAILY_COLS:
            if k in overrides:
                values[k] = overrides[k]
            elif day in self.df.index and not math.isnan(float(self.df.loc[day, k])):
                values[k] = float(self.df.loc[day, k])
            else:
                values[k] = float(med[k])
                filled.append(k)

        blh_missing = 0 if "blh_max_imputed" in overrides else (1 if "blh_max_imputed" in filled else
                                                                int(self.df.loc[day, "blh_missing"]) if day in self.df.index else 1)

        feat: dict[str, float] = {k: values[k] for k in DAILY_COLS if k != "blh_max_imputed"}
        feat["blh_max_imputed"] = values["blh_max_imputed"]
        feat["blh_missing"] = float(blh_missing)
        feat.update(self._calendar(day))

        for key in ("o3_mda8", "pm25_mean", "pm10_mean"):
            for lag in (1, 2, 3):
                feat[f"{key}_lag{lag}"] = self._past_value(key, day - pd.Timedelta(days=lag), values[key])
            win3 = [self._past_value(key, day - pd.Timedelta(days=i), values[key]) for i in (1, 2, 3)]
            win7 = [self._past_value(key, day - pd.Timedelta(days=i), values[key]) for i in range(1, 8)]
            feat[f"{key}_roll3"] = float(np.mean(win3))
            feat[f"{key}_roll7"] = float(np.mean(win7))
        feat["o3_mda8_diff1"] = values["o3_mda8"] - feat["o3_mda8_lag1"]

        X = pd.DataFrame([[feat[f] for f in self.features]], columns=self.features)
        return X, filled

    # ------------------------------------------------------------ 预测
    def predict(self, obs_date: str, overrides: dict[str, float] | None = None,
                source: str = "replay") -> PredictionResult:
        X, filled = self.build_features(obs_date, overrides)
        import warnings
        warnings.filterwarnings("ignore", message="X has feature names")
        warnings.filterwarnings("ignore", message="X does not have valid feature names")
        o3w = float(self.models["o3_lasso_weighted"].predict(X)[0])
        o3 = float(self.models["o3_lasso"].predict(X)[0])
        pm25 = float(self.models["pm25_histgb"].predict(X)[0])
        prob = float(self._proba(self.models["high_logit"], X)[0, 1])
        aqi = max(iaqi(o3w, "o3_8h"), iaqi(pm25, "pm25_24h"))
        day = pd.Timestamp(obs_date).normalize()
        actual_o3 = actual_pm = None
        if day in self.df.index:
            v = self.df.loc[day, "y_next_o3_mda8"]
            actual_o3 = None if pd.isna(v) else float(v)
            v = self.df.loc[day, "y_next_pm25_mean"]
            actual_pm = None if pd.isna(v) else float(v)
        tips: list[str] = []
        if filled:
            tips.append("以下要素未录入，已用同月历史中位数补齐：" + "、".join(FIELD_LABELS[f][0] for f in filled))
        if prob >= 0.5:
            tips.append(f"高值日概率 {prob:.1%} ≥ 0.5，建议提前发布 O₃ 高值日提示。")
        elif prob >= 0.3:
            tips.append(f"高值日概率 {prob:.1%}，处于关注区间，建议持续跟踪。")
        return PredictionResult(
            obs_date=str(day.date()), target_date=str((day + pd.Timedelta(days=1)).date()),
            来源={"replay": "历史回放（内置建模数据集）", "manual": "手动录入观测",
                  "live": "在线获取（Open-Meteo 实况）"}.get(source, source),
            o3=o3w, o3_alt=o3, pm25=pm25, aqi=aqi, 等级=grade_of(aqi),
            高值日概率=prob, 报警=prob >= 0.5, o3_阈值=self.o3_threshold,
            实测_o3=actual_o3, 实测_pm25=actual_pm, 补齐字段=filled, 提示=tips,
        )

    @staticmethod
    def _proba(model, X):
        """跨版本兼容：旧版本反序列化得到的 LogisticRegression 可能缺少 multi_class 属性。"""
        try:
            return model.predict_proba(X)
        except AttributeError:
            est = getattr(model, "named_steps", {}).get("logisticregression")
            if est is not None and not hasattr(est, "multi_class"):
                est.multi_class = "auto"
            return model.predict_proba(X)

    # ------------------------------------------------------------ 批量
    BATCH_FIELDS = ["o3_mda8", "pm25_mean", "pm10_mean", "no2_mean", "so2_mean", "co_max8h",
                    "t_max", "t_min", "t_mean", "rh_mean", "rh_min", "dew_point_mean", "precip_sum",
                    "pressure_mean", "cloud_mean", "wind_speed_mean", "wind_u_mean", "wind_v_mean",
                    "radiation_sum", "blh_max_imputed"]

    def predict_batch(self, csv_path: str) -> tuple[pd.DataFrame, list[str]]:
        """读取批量 CSV（必须含 date 列，其余列为当日观测，可缺省）→ 逐行预测。"""
        df = pd.read_csv(csv_path, dtype=str)
        cols = {c.strip().lower(): c for c in df.columns}
        if "date" not in cols:
            raise ValueError("文件缺少 date 列：批量预测要求至少包含观测日期列 date（格式 YYYY-MM-DD）")
        errors: list[str] = []
        rows: list[dict[str, Any]] = []
        for i, r in df.iterrows():
            raw = (r[cols["date"]] or "").strip()
            try:
                day = pd.Timestamp(raw)
            except Exception:
                errors.append(f"第 {i + 2} 行：日期“{raw}”无法识别（应为 YYYY-MM-DD）")
                continue
            if day < pd.Timestamp("2023-01-08"):
                errors.append(f"第 {i + 2} 行：{day.date()} 早于数据集起点 2023-01-08，无法构造滞后特征")
                continue
            ov: dict[str, float] = {}
            bad = False
            for k, c in cols.items():
                if k not in self.BATCH_FIELDS:
                    continue
                txt = (r[c] or "").strip()
                if not txt:
                    continue
                try:
                    val = float(txt)
                except ValueError:
                    errors.append(f"第 {i + 2} 行：{FIELD_LABELS[k][0]}“{txt}”不是数值")
                    bad = True
                    continue
                lo, hi = FIELD_RANGES.get(k, (0, 5000))
                if not (lo <= val <= hi):
                    errors.append(f"第 {i + 2} 行：{FIELD_LABELS[k][0]}={val} 超出合理范围（{lo}—{hi}）")
                    bad = True
                    continue
                ov[k] = val
            if bad:
                continue
            try:
                res = self.predict(str(day.date()), ov, source="manual")
            except Exception as e:  # 单行失败不影响其他行
                errors.append(f"第 {i + 2} 行：预测失败（{e}）")
                continue
            rows.append({
                "观测日": res.obs_date, "预测日": res.target_date,
                "预测_O3_MDA8": round(res.o3, 1), "预测_PM25": round(res.pm25, 1),
                "预测_AQI": round(res.aqi), "等级": res.等级,
                "高值日概率": round(res.高值日概率, 3),
                "补齐字段数": len(res.补齐字段),
                "实测_O3": res.实测_o3, "实测_PM25": res.实测_pm25,
            })
        return pd.DataFrame(rows), errors

    # ------------------------------------------------------------ 在线取数
    def fetch_live(self) -> tuple[str, dict[str, float], dict[str, str]]:
        """从 Open-Meteo 拉取最近两天的逐小时空气质量与气象，聚合为“最近完整日”的日尺度要素。"""
        aq_url = "https://air-quality-api.open-meteo.com/v1/air-quality?" + urllib.parse.urlencode({
            "latitude": LAT, "longitude": LON,
            "hourly": "ozone,pm2_5,pm10,nitrogen_dioxide,sulphur_dioxide,carbon_monoxide,us_aqi",
            "past_days": 2, "forecast_days": 1, "timezone": TZ,
        })
        wx_url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
            "latitude": LAT, "longitude": LON,
            "hourly": ("temperature_2m,relative_humidity_2m,dew_point_2m,precipitation,pressure_msl,"
                       "cloud_cover,wind_speed_10m,wind_direction_10m,shortwave_radiation,boundary_layer_height"),
            "past_days": 2, "forecast_days": 1, "timezone": TZ,
        })
        aq = self._get_json(aq_url, "空气质量")
        wx = self._get_json(wx_url, "气象")
        ta = pd.DataFrame(aq["hourly"])
        ta["time"] = pd.to_datetime(ta["time"])
        ta = ta.set_index("time").sort_index()
        tw = pd.DataFrame(wx["hourly"])
        tw["time"] = pd.to_datetime(tw["time"])
        tw = tw.set_index("time").sort_index()
        ta = ta.reindex(tw.index)

        # O₃ 的 8 小时滑动平均必须 8 个整点齐全，因此选最近一个“已结束”的小时所在日
        now = pd.Timestamp(datetime.now())
        last_hour = ta.index[ta.index <= now]
        if len(last_hour) == 0:
            raise RuntimeError("在线数据为空")
        aq_day = ta.loc[:last_hour[-1]]
        weather_day = tw.loc[:last_hour[-1]]
        # 最近一个至少覆盖 18 小时的日期，避免当天刚过零点时日均不可靠
        counts = aq_day.groupby(aq_day.index.normalize())["ozone"].count()
        day = counts[counts >= 18].index.max()
        a = aq_day[aq_day.index.normalize() == day]
        w = weather_day[weather_day.index.normalize() == day]

        mda8 = a["ozone"].rolling(8, min_periods=8).mean()
        co8 = a["carbon_monoxide"].rolling(8, min_periods=8).mean()
        dr = np.deg2rad(w["wind_direction_10m"])
        vals = {
            "o3_mda8": float(mda8.max()),
            "o3_mean": float(a["ozone"].mean()),
            "pm25_mean": float(a["pm2_5"].mean()),
            "pm10_mean": float(a["pm10"].mean()),
            "no2_mean": float(a["nitrogen_dioxide"].mean()),
            "so2_mean": float(a["sulphur_dioxide"].mean()),
            "co_max8h": float(co8.max()),
            "t_max": float(w["temperature_2m"].max()),
            "t_min": float(w["temperature_2m"].min()),
            "t_mean": float(w["temperature_2m"].mean()),
            "rh_mean": float(w["relative_humidity_2m"].mean()),
            "rh_min": float(w["relative_humidity_2m"].min()),
            "dew_point_mean": float(w["dew_point_2m"].mean()),
            "precip_sum": float(w["precipitation"].sum()),
            "pressure_mean": float(w["pressure_msl"].mean()),
            "cloud_mean": float(w["cloud_cover"].mean()),
            "wind_speed_mean": float(w["wind_speed_10m"].mean()),
            "wind_u_mean": float((-w["wind_speed_10m"] * np.sin(dr)).mean()),
            "wind_v_mean": float((-w["wind_speed_10m"] * np.cos(dr)).mean()),
            "radiation_sum": float(w["shortwave_radiation"].sum() * 3600 / 1e6),
        }
        meta = {"观测日": str(day.date()), "覆盖时段": f"{a.index.min():%Y-%m-%d %H:%M}—{a.index.max():%H:%M}",
                "小时数": str(len(a)), "数据来源": "Open-Meteo（CAMS 空气质量 + 天气实况）"}
        if "boundary_layer_height" in w.columns and w["boundary_layer_height"].notna().any():
            vals["blh_max_imputed"] = float(w["boundary_layer_height"].max())
            meta["边界层高度"] = "原始值"
        return str(day.date()), vals, meta

    @staticmethod
    def _get_json(url: str, what: str) -> dict:
        req = urllib.request.Request(url, headers={"User-Agent": f"NanningAQ/{APP_VERSION}"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            raise RuntimeError(f"在线获取{what}失败：{e}（请检查网络或改用历史回放/手动录入）") from e

    # ------------------------------------------------------------ 评估与对照
    def eval_metrics(self) -> dict[str, float]:
        t = self.test_pred
        err = (t["pred_o3w"] - t["y_next_o3_mda8"]).abs()
        mae = float(err.mean())
        r2 = float(1 - ((t["pred_o3w"] - t["y_next_o3_mda8"]) ** 2).sum() /
                    ((t["y_next_o3_mda8"] - t["y_next_o3_mda8"].mean()) ** 2).sum())
        pm_err = (t["pred_pm25"] - t["y_next_pm25_mean"]).abs()
        return {"mae": mae, "r2": r2, "n": len(t), "pm25_mae": float(pm_err.mean())}

    def official_compare(self, year: int | None = None) -> pd.DataFrame:
        """官方半月预测等级 / 模型预测等级 / 实测等级 三方对照。

        口径与指南三 compare_official.py 一致：
          * 官方等级由预测图文字取“较差一档”（如“优-良”记作“良”）；
          * 模型输出的是 t+1 日，因此把测试集预测日期整体后移 1 天再与实测对齐。
        """
        off = self.official[["date", "official_grade", "grade_text", "publish_date"]].copy()
        off = off.dropna(subset=["date"])
        off["官方等级"] = off.apply(
            lambda r: worst_grade(r["grade_text"]) if isinstance(r["grade_text"], str) and r["grade_text"].strip()
            else worst_grade(r["official_grade"]), axis=1)
        off = off.drop_duplicates("date").set_index("date").sort_index()

        model_grade = {}
        for day, tp in self.test_pred.iterrows():
            target = day + pd.Timedelta(days=1)
            pm = float(tp["pred_pm25"]) if pd.notna(tp["pred_pm25"]) else None
            aq = max(iaqi(float(tp["pred_o3w"]), "o3_8h"), iaqi(pm, "pm25_24h") if pm is not None else 0)
            model_grade[target] = grade_of(aq)

        rows = []
        for day, r in off.iterrows():
            if year and day.year != year:
                continue
            rows.append({
                "日期": day.date(),
                "官方预测": r["官方等级"],
                "模型预测": model_grade.get(day),
                "实测等级": self.aqi_df.loc[day, "grade"] if day in self.aqi_df.index else None,
                "发布日期": r["publish_date"].date() if pd.notna(r["publish_date"]) else None,
            })
        return pd.DataFrame(rows)

    def test_series(self, end_date: str | None = None, days: int = 30) -> pd.DataFrame:
        end = pd.Timestamp(end_date or self.last_data_date())
        sub = self.aqi_df.loc[:end].tail(days).copy()
        if "o3_8h" not in sub.columns:
            sub["o3_8h"] = np.nan
        return sub

    def suggestion(self, res: PredictionResult) -> str:
        if res.报警:
            return (f"次日 O₃ 高值风险较高，预测峰值 {res.o3:.0f} μg/m³，"
                    f"建议提示敏感人群减少午后户外活动，并关注午后 14—17 时 O₃ 峰值时段。")
        if res.等级 in ("优", "良"):
            return "次日空气质量预计处于优—良水平，适宜正常出行与户外活动。"
        return f"次日预计为{res.等级}，{GRADE_ADVICE.get(res.等级, '')}"
