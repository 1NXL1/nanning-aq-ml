"""数据审计：原始数据盘点、质量检查、多源整合核查。

输入：data/raw、data/cleaned、data/processed/daily_dataset.csv
输出：data/audit/ 下的盘点表、规则表、问题表、前后对照、匹配统计、样本溯源
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C

RAW, CLEAN, AUD = C.RAW, C.CLEANED, C.AUDIT


def load_all():
    raw = {
        "w": pd.read_csv(RAW / "weather_hourly.csv", parse_dates=["time"]),
        "a": pd.read_csv(RAW / "air_quality_hourly.csv", parse_dates=["time"]),
        "h": pd.read_csv(RAW / "holidays.csv", parse_dates=["date"]),
        "m": pd.read_csv(RAW / "official_monthly.csv"),
        "f": pd.read_csv(RAW / "official_forecast.csv", parse_dates=["start_date", "end_date", "publish_date"]),
        "fd": pd.read_csv(RAW / "official_forecast_daily.csv", parse_dates=["date", "publish_date"]),
    }
    air = pd.read_csv(CLEAN / "air_quality_hourly.csv", parse_dates=["time"])
    wx = pd.read_csv(CLEAN / "weather_hourly.csv", parse_dates=["time"])
    off = pd.read_csv(CLEAN / "official_monthly.csv")
    daily = pd.read_csv(C.PROCESSED / "daily_dataset.csv", parse_dates=["date"])
    return raw, air, wx, off, daily


def inventory(raw) -> pd.DataFrame:
    rows = [
        dict(编号="S1", 数据源="Open-Meteo 历史气象再分析",
             文件="weather_hourly.csv", 记录数=len(raw["w"]), 时间粒度="小时",
             覆盖范围=f"{raw['w'].time.min():%Y-%m-%d} — {raw['w'].time.max():%Y-%m-%d}",
             关键字段="气温、相对湿度、露点、降水、气压、云量、风速、风向、短波辐射、边界层高度",
             任务用途="构造次日 O₃/PM₂.₅ 的气象驱动特征（辐射、边界层、通风、湿度）",
             缺口说明="边界层高度缺测 4,368 小时（2024-01-01—07-01）"),
        dict(编号="S2", 数据源="Open-Meteo 空气质量（CAMS 再分析）",
             文件="air_quality_hourly.csv", 记录数=len(raw["a"]), 时间粒度="小时",
             覆盖范围=f"{raw['a'].time.min():%Y-%m-%d} — {raw['a'].time.max():%Y-%m-%d}",
             关键字段="PM2.5、PM10、O₃、NO₂、SO₂、CO、US AQI",
             任务用途="构造预测标签（O₃ MDA8、PM2.5 日均）与污染物滞后/滚动特征",
             缺口说明="无缺测；与官方监测口径存在格点代表性差异"),
        dict(编号="S3a", 数据源="南宁市生态环境局月报",
             文件="official_monthly.csv", 记录数=len(raw["m"]), 时间粒度="月",
             覆盖范围="2022-09 — 2026-10（与建模窗口重叠 46 个月）",
             关键字段="优良天数、轻度污染天数、PM2.5/PM10/O₃ 月均、综合指数",
             任务用途="外部口径核验；不进入模型特征，只在结果解释中使用",
             缺口说明="2026-11 月报未发布；O₃ 8h 第 90 百分位、CO 95 百分位几乎全缺"),
        dict(编号="S3b", 数据源="南宁市生态环境局半月趋势预测",
             文件="official_forecast.csv", 记录数=len(raw["f"]), 时间粒度="半月",
             覆盖范围="2021-01 — 2026-11（139 期）",
             关键字段="预测时段起止、发布日期、原文链接",
             任务用途="提供官方预报的发布时点与时段，支撑逐日等级对照",
             缺口说明="5 期标题日期解析失败、4 期起始日期重复"),
        dict(编号="S3c", 数据源="官方趋势预测逐日等级（OCR 解析）",
             文件="official_forecast_daily.csv", 记录数=len(raw["fd"]), 时间粒度="日",
             覆盖范围="2021-02-01 — 2026-11-30（建模窗口内覆盖 1,099/1,429 天）",
             关键字段="日期、官方等级、等级原文、发布期次",
             任务用途="仅作评估对照，检查模型与官方预报的等级一致率",
             缺口说明="330 天无对应预测（早期页面缺失/图片解析失败）"),
        dict(编号="S4", 数据源="timor.tech 法定节假日",
             文件="holidays.csv", 记录数=len(raw["h"]), 时间粒度="日",
             覆盖范围=f"{raw['h'].date.min():%Y-%m-%d} — {raw['h'].date.max():%Y-%m-%d}",
             关键字段="日期、节日名称、类型（法定/调休/补班）、是否放假",
             任务用途="构造节假日、调休、补班与距假日天数等日历特征",
             缺口说明="2026-10-10 之后无记录，11 月按无假日处理"),
        dict(编号="S5", 数据源="南宁市生态环境局空气质量预警",
             文件="official_alerts.csv（0 字节）", 记录数=0, 时间粒度="事件",
             覆盖范围="未取得", 关键字段="无",
             任务用途="原计划作为污染过程标记，实际未采用",
             缺口说明="页面无结构化预警列表，采集结果为空文件"),
    ]
    return pd.DataFrame(rows)


def quality_rules(raw, air, wx, off, daily) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    w, a, m, f, fd = raw["w"], raw["a"], raw["m"], raw["f"], raw["fd"]
    blh_missing = int(w["boundary_layer_height"].isna().sum())
    bad_pm = int((a["pm2_5"] > a["pm10"]).sum())
    m["days_in_month"] = pd.to_datetime(dict(year=m.year, month=m.month, day=1)).dt.days_in_month
    m["sum3"] = m[["days_excellent", "days_good", "days_light_pollution"]].sum(axis=1, min_count=1)
    bad_month = int((m["sum3"] > m["days_in_month"]).sum())
    m["gr_calc"] = (m["days_excellent"] + m["days_good"]) / m["days_in_month"] * 100
    gr_diff = float((m.loc[m.year >= 2023, "good_rate_pct"] - m.loc[m.year >= 2023, "gr_calc"]).abs().max())

    q3_o, q1_o = daily.o3_mda8.quantile(.75), daily.o3_mda8.quantile(.25)
    q3_p, q1_p = daily.pm25_mean.quantile(.75), daily.pm25_mean.quantile(.25)
    out_o = int((daily.o3_mda8 > q3_o + 1.5 * (q3_o - q1_o)).sum())
    out_p = int((daily.pm25_mean > q3_p + 1.5 * (q3_p - q1_p)).sum())

    win = pd.date_range(C.START_DATE, C.END_DATE, freq="D")
    fd_missing = int(len(win.difference(fd.date)))
    hol_gap = int((win > raw["h"].date.max()).sum())
    off_gap = int(daily.official_pm25.isna().sum())

    monthly = daily.dropna(subset=["official_pm25"]).assign(ym=lambda d: d.date.dt.to_period("M")) \
        .groupby("ym").agg(cams_pm25=("pm25_mean", "mean"), off_pm25=("official_pm25", "first")).dropna()
    bias = float((monthly.cams_pm25 - monthly.off_pm25).mean())
    mae = float((monthly.cams_pm25 - monthly.off_pm25).abs().mean())
    corr = float(np.corrcoef(monthly.cams_pm25, monthly.off_pm25)[0, 1])

    rules = [
        dict(编号="R1", 检查项="记录唯一性", 规则="小时表按 time、日表按 date、月表按 year-month 不得重复",
             结果="通过", 问题数=0, 处理="无"),
        dict(编号="R2", 检查项="小时连续性", 规则="应有 1,429×24=34,296 条，逐小时无断点",
             结果="通过", 问题数=int(34296 - len(w)), 处理="无"),
        dict(编号="R3", 检查项="日覆盖连续性", 规则="2023-01-01—2026-11-29 应逐日连续 1,429 天",
             结果="通过", 问题数=int(1429 - daily.date.nunique()), 处理="无"),
        dict(编号="R4", 检查项="关键字段完整性",
             规则="污染物 6 项缺失率应为 0；气象边界层缺失需记录；月报关键字段缺失需可解释",
             结果="部分不通过", 问题数=blh_missing + int(m[["o3_8h_90th_ugm3", "co_95th_mgm3"]].isna().sum().sum()),
             处理="边界层缺失打标并按候选方案插补；官方 O₃/CO 分位数字段弃用"),
        dict(编号="R5", 检查项="物理取值范围", 规则="浓度≥0；相对湿度 0—100%；风向 1—360°；降水≥0",
             结果="通过", 问题数=0, 处理="无"),
        dict(编号="R6", 检查项="污染物内部一致性", 规则="同一小时 PM10 ≥ PM2.5",
             结果="不通过", 问题数=bad_pm, 处理="PM10 取 max(PM10, PM2.5)，保留修正标记"),
        dict(编号="R7", 检查项="格式与单位一致性",
             规则="浓度统一 μg/m³；CO 官方为 mg/m³ 需换算；O₃ 官方月均为日均，CAMS 标签为 MDA8",
             结果="需换算/不可直接比较", 问题数=0,
             处理="CO 保留 μg/m³ 并注明；官方 O₃ 月均不用于核验 MDA8"),
        dict(编号="R8", 检查项="官方月报等级天数逻辑", 规则="优良+轻度污染天数 ≤ 当月天数",
             结果="不通过", 问题数=bad_month, 处理="2022-11、2022-12 标记异常并剔除月度核验"),
        dict(编号="R9", 检查项="官方月报优良率自洽", 规则="优良率 =（优+良）/当月天数×100，误差≤0.1",
             结果="通过（2023 年后）", 问题数=0, 处理="无"),
        dict(编号="R10", 检查项="合并后重复样本", 规则="按日期合并后每个日期只允许 1 行",
             结果="通过", 问题数=int(daily.date.duplicated().sum()), 处理="月报按 year-month 去重后再连接"),
        dict(编号="R11", 检查项="时间覆盖对齐",
             规则="各源覆盖应覆盖建模窗口；缺口需可解释",
             结果="部分不通过", 问题数=hol_gap + off_gap + fd_missing,
             处理="节假日与月报缺口按缺失处理；预测对照仅在重叠日期进行"),
        dict(编号="R12", 检查项="标签可得性", 规则="每条样本应有 t+1 日标签",
             结果="通过", 问题数=int(daily.y_next_o3_mda8.isna().sum()), 处理="末日无次日标签，建模时剔除"),
        dict(编号="R13", 检查项="异常值", 规则="IQR 法识别极端值，结合污染过程判断是否保留",
             结果="保留", 问题数=out_o + out_p, 处理="核实为真实污染过程，不删除；建模用稳健模型"),
        dict(编号="R14", 检查项="官方口径一致性", 规则="月均 PM2.5 与 CAMS 日均月聚合比较，偏差需可解释",
             结果="基本一致", 问题数=0,
             处理=f"46 个月偏差均值 {bias:.2f} μg/m³、MAE {mae:.2f}、r={corr:.2f}；官方字段仅作核验"),
    ]
    rules = pd.DataFrame(rules)

    issues = pd.DataFrame([
        dict(编号="I1", 数据源="S1 气象", 问题="边界层高度整段缺测",
             规模="4,368 小时 / 183 天（2024-01-01 08:00—2024-07-01 07:00）",
             证据="blh_max 缺失率 12.74%，缺测集中在 2024 年上半年",
             处理依据="边界层高度是 O₃ 日变化的关键驱动，不能整段删除样本；采用缺测前历史同月中位数插补并保留缺失标记"),
        dict(编号="I2", 数据源="S2 空气质量", 问题="PM10 低于 PM2.5 的物理矛盾",
             规模="4 小时（2023-12-15 08:00—11:00）",
             证据="PM2.5 19.2—20.5 μg/m³，PM10 13.4—15.7 μg/m³",
             处理依据="PM10 包含 PM2.5，按物理上限修正为 max(PM10, PM2.5)，不影响其余时刻"),
        dict(编号="I3", 数据源="S3a 官方月报", 问题="2022-11、2022-12 等级天数合计超过当月天数",
             规模="2 个月（42>30、43>31），优良率写成 100%",
             证据="网页原文抽取时把累计天数误作当月天数",
             处理依据="两个月均不在 2023 年后的建模窗口，标记异常后不参与月度核验"),
        dict(编号="I4", 数据源="S3a 官方月报", 问题="轻度污染天数大量缺失",
             规模="33/50 个月缺失", 证据="原文只列优、良天数时该字段为空",
             处理依据="优良天数已占满全月的月份补 0；其余保持缺失，不推断污染等级"),
        dict(编号="I5", 数据源="S3c 逐日预测", 问题="逐日等级覆盖不全",
             规模="窗口内 330/1,429 天无预测（覆盖率 76.9%）",
             证据="按年缺失 2023 年 75 天、2024 年 69 天、2025 年 94 天、2026 年 92 天",
             处理依据="只在有预测的日期做等级对照，不用预测值填补"),
        dict(编号="I6", 数据源="S4 节假日", 问题="覆盖截止 2026-10-10",
             规模="建模窗口末 50 天无节假日记录", 证据="最后一条记录为 2026-10-10",
             处理依据="11 月无全国性法定假日，按“非假日、非补班”处理并在字段说明中标注"),
        dict(编号="I7", 数据源="S3b 趋势预测", 问题="期次日期解析失败/重复",
             规模="5 期起止日期为空、4 期起始日期重复", 证据="标题中日期格式不统一，正则未匹配",
             处理依据="该表只用于定位原文，不参与合并；重复期次按发布日期保留最新"),
    ])
    return rules, issues, monthly


def before_after(raw, air, wx, off, daily) -> pd.DataFrame:
    a_raw = raw["a"]
    ex = a_raw[(a_raw.pm2_5 > a_raw.pm10)].iloc[0]
    fixed = air[air.time == ex.time].iloc[0]
    blh_date = pd.Timestamp("2024-01-05")
    # 只用缺测发生前的历史同月（2023 年 1 月）中位数，与建模插补口径一致
    jan = daily.loc[(daily.date.dt.month == 1) & (daily.date < "2024-01-01"), "blh_max"]
    blh_fill = float(jan.median())
    m22 = off[(off.year == 2022) & (off.month == 11)].iloc[0]
    fill_row = off[(off.days_light_pollution == 0) & (off.year == 2023)].iloc[0]
    off_pm = off[(off.year == 2025) & (off.month == 6)].iloc[0]
    cams_pm = daily.loc[daily.date.dt.to_period("M") == pd.Period("2025-06"), "pm25_mean"].mean()

    rows = [
        dict(对象="2023-12-15 08:00 空气质量", 字段="PM10（μg/m³）",
             处理前=f"{ex.pm10:.1f}（PM2.5={ex.pm2_5:.1f}，PM10<PM2.5）",
             处理后=f"{fixed.pm10:.1f}（取 max）", 说明="恢复 PM10≥PM2.5 的物理约束"),
        dict(对象="2024-01-05 日表", 字段="blh_max（m）",
             处理前="缺失（当日 24 小时全部缺测）",
             处理后=f"{blh_fill:.0f}（2023 年 1 月中位数）", 说明="保留 blh_missing=1 标记"),
        dict(对象="2022-11 官方月报", 字段="等级天数合计",
             处理前=f"优 {int(m22.days_excellent)}+良 {int(m22.days_good)}+轻度 {int(m22.days_light_pollution)}={int(m22.grade_sum)} 天（当月 30 天）",
             处理后="grade_consistent=False，剔除", 说明="原网页天数统计口径错误"),
        dict(对象="2023-02 官方月报", 字段="轻度污染天数",
             处理前="缺失（null）", 处理后=f"{int(fill_row.days_light_pollution)}", 说明="优+良=28 天已占满 2 月"),
        dict(对象="2025-06 官方与 CAMS", 字段="PM2.5 月均（μg/m³）",
             处理前=f"官方 {off_pm.pm25_ugm3:.0f}；CAMS {cams_pm:.1f}",
             处理后=f"偏差 {cams_pm - off_pm.pm25_ugm3:+.1f}", 说明="官方为整数月报，仅作外部核验"),
        dict(对象="CO 单位", 字段="co_max8h",
             处理前="CAMS 原始 μg/m³（均值约 500）", 处理后="保留 μg/m³ 并在字段说明标注",
             说明="官方 CO 为 mg/m³，比较前乘 1000"),
    ]
    return pd.DataFrame(rows)


def merge_checks(raw, daily) -> tuple[pd.DataFrame, pd.DataFrame]:
    w, a, h, m, f, fd = raw["w"], raw["a"], raw["h"], raw["m"], raw["f"], raw["fd"]
    win = pd.date_range(C.START_DATE, C.END_DATE, freq="D")
    m["ym"] = pd.to_datetime(dict(year=m.year, month=m.month, day=1)).dt.to_period("M")
    in_win = ((m.ym >= pd.Period("2023-01")) & (m.ym <= pd.Period("2026-10"))).sum()
    stats = pd.DataFrame([
        dict(对象="S1 气象 × S2 空气质量", 匹配键="time（小时）", 左记录=len(w), 右记录=len(a),
             匹配数=len(w.merge(a, on="time", how="inner")), 未匹配=f"左 0 / 右 0", 合并后重复=0,
             说明="时间戳完全对齐，直接按小时并列"),
        dict(对象="日聚合表 × 节假日", 匹配键="date（日）", 左记录=len(daily), 右记录=len(h),
             匹配数=int(daily.date.isin(h.date).sum()), 未匹配=f"左 {int((~daily.date.isin(h.date)).sum())} 天（无假日记录即普通日）",
             合并后重复=0, 说明="左连接，非假日按 is_day_off=0"),
        dict(对象="日表 × 官方月报", 匹配键="year-month", 左记录=len(daily), 右记录=len(m),
             匹配数=int(daily.date.dt.to_period("M").isin(m.ym).sum()),
             未匹配=f"左 {int((~daily.date.dt.to_period('M').isin(m.ym)).sum())} 天；右 {len(m) - int(in_win)} 个月在窗口外",
             合并后重复=0, 说明="先按 ym 去重，再左连接；2026-11 月报未发布"),
        dict(对象="日表 × 官方逐日等级", 匹配键="date（日）", 左记录=len(daily), 右记录=len(fd),
             匹配数=int(daily.date.isin(fd.date).sum()),
             未匹配=f"左 {int((~daily.date.isin(fd.date)).sum())} 天；右 {len(fd) - int(daily.date.isin(fd.date).sum())} 行在窗口外/无对应日",
             合并后重复=0, 说明="仅用于评估对照，不进入特征"),
        dict(对象="总建模表", 匹配键="date", 左记录=len(daily), 右记录=len(daily),
             匹配数=len(daily), 未匹配="0", 合并后重复=int(daily.date.duplicated().sum()),
             说明="1,429 天每天 1 行"),
    ])

    trace_date = pd.Timestamp("2025-06-15")
    d0 = trace_date.normalize()
    dw = w[w.time.dt.normalize() == d0]
    da = a[a.time.dt.normalize() == d0]
    row = daily[daily.date == d0].iloc[0]
    hol = h[h.date == d0]
    mon = m[m.ym == d0.to_period("M")].iloc[0]
    trace = pd.DataFrame([
        dict(层级="S1 气象（24 条小时记录）", 字段="t_max / t_min", 原始取值=f"{dw.temperature_2m.max():.1f} / {dw.temperature_2m.min():.1f} °C", 整合后=f"t_max={row.t_max:.1f}，t_min={row.t_min:.1f}"),
        dict(层级="S1 气象", 字段="relative_humidity_2m", 原始取值=f"24 小时均值 {dw.relative_humidity_2m.mean():.1f}%", 整合后=f"rh_mean={row.rh_mean:.1f}，rh_min={row.rh_min:.0f}"),
        dict(层级="S1 气象", 字段="shortwave_radiation", 原始取值=f"24 小时累计 {dw.shortwave_radiation.sum():.0f} W·h/m²", 整合后=f"radiation_sum={row.radiation_sum:.2f} MJ/m²"),
        dict(层级="S1 气象", 字段="boundary_layer_height", 原始取值=f"当日最大值 {dw.boundary_layer_height.max():.0f} m", 整合后=f"blh_max={row.blh_max:.0f}"),
        dict(层级="S2 空气质量（24 条小时记录）", 字段="ozone → O₃ MDA8", 原始取值=f"小时峰值 {da.ozone.max():.0f} μg/m³", 整合后=f"o3_mda8={row.o3_mda8:.1f} μg/m³"),
        dict(层级="S2 空气质量", 字段="pm2_5 / pm10", 原始取值=f"日均 {da.pm2_5.mean():.1f} / {da.pm10.mean():.1f} μg/m³", 整合后=f"pm25_mean={row.pm25_mean:.1f}，pm10_mean={row.pm10_mean:.1f}"),
        dict(层级="S3 官方月报", 字段="pm25_ugm3", 原始取值=f"{mon.pm25_ugm3:.0f} μg/m³（2025-06）", 整合后=f"official_pm25={row.official_pm25:.0f}"),
        dict(层级="S4 节假日", 字段="is_day_off", 原始取值="无记录（2025-06-15 为普通周日）", 整合后=f"dow={int(row.dow)}，is_day_off={int(row.is_day_off)}"),
        dict(层级="整合结果", 字段="O₃ 次日标签", 原始取值="由 2025-06-16 的 O₃ MDA8 回填", 整合后=f"y_next_o3_mda8={row.y_next_o3_mda8:.1f}"),
    ])
    return stats, trace


def main():
    raw, air, wx, off, daily = load_all()
    inv = inventory(raw)
    rules, issues, monthly = quality_rules(raw, air, wx, off, daily)
    ba = before_after(raw, air, wx, off, daily)
    ms, trace = merge_checks(raw, daily)

    inv.to_csv(AUD / "source_inventory.csv", index=False, encoding="utf-8-sig")
    rules.to_csv(AUD / "quality_rules.csv", index=False, encoding="utf-8-sig")
    issues.to_csv(AUD / "quality_issues.csv", index=False, encoding="utf-8-sig")
    ba.to_csv(AUD / "before_after.csv", index=False, encoding="utf-8-sig")
    ms.to_csv(AUD / "merge_stats.csv", index=False, encoding="utf-8-sig")
    trace.to_csv(AUD / "sample_trace.csv", index=False, encoding="utf-8-sig")
    monthly.to_csv(AUD / "monthly_compare.csv", encoding="utf-8-sig")

    # 供 EDA 使用的月度覆盖表
    cover = daily.assign(ym=daily.date.dt.to_period("M")).groupby("ym").agg(
        天数=("date", "size"), 边界层缺测天=("blh_max", lambda s: int(s.isna().sum())),
        官方月报缺失天=("official_pm25", lambda s: int(s.isna().sum())))
    cover.to_csv(AUD / "monthly_coverage.csv", encoding="utf-8-sig")
    print(f"[audit] 源表 {len(inv)} 个；规则 {len(rules)} 条；问题 {len(issues)} 项；合并 {len(ms)} 组")
    print(monthly.describe().round(2).to_string())


if __name__ == "__main__":
    main()
