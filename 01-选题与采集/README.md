# 01 选题与数据采集

## 1. 选题

**南宁市 O₃ 与 PM₂.₅ 次日预测及高值日识别**。面向城市空气质量短期预报这一公共服务问题：
用当天及以前可获得的气象、污染物观测，预测次日 O₃ 日最大 8 小时滑动平均（MDA8）与 PM₂.₅ 日均浓度，
并识别“次日高 O₃ 潜势日”；同时把模型结果与南宁市生态环境局发布的半月趋势预测做逐日对照。

开题报告见 `../report/开题报告_南宁空气质量次日预测.docx`。

## 2. 数据源（4 个公开来源，全部自行编写脚本采集）

| 编号 | 数据源 | 入口 | 采集方式 | 范围与数量 | 用途 |
|---|---|---|---|---|---|
| S1 | Open-Meteo 历史气象再分析 | `archive-api.open-meteo.com/v1/archive` | HTTP API（JSON） | 2023-01-01—2026-11-29，逐小时 34,296 行 | 气温、湿度、风、降水、辐射、边界层高度等 |
| S2 | Open-Meteo 空气质量（CAMS） | `air-quality-api.open-meteo.com/v1/air-quality` | HTTP API（JSON） | 同上，逐小时 34,296 行 | PM2.5/PM10/O₃/NO₂/SO₂/CO 浓度，用于构造标签 |
| S3 | 南宁市生态环境局 | `sthjj.nanning.gov.cn` | 网页抓取（列表页+详情页解析） | 市级月报 50 篇（2022-09—2026-10）、半月趋势预测 139 篇 | 官方口径核验、外部基准、逐日等级对照 |
| S4 | timor.tech 节假日 | `timor.tech/api/holiday/year/{year}` | HTTP API（JSON） | 2023—2026 共 145 条 | 节假日、调休、补班日历特征 |

## 3. 代码与运行顺序

```bash
pip install -r ../requirements.txt

python 代码/collect_weather.py        # -> ../data/raw/weather_hourly.csv      (34,296 行)
python 代码/collect_air_quality.py    # -> ../data/raw/air_quality_hourly.csv  (34,296 行)
python 代码/collect_holidays.py       # -> ../data/raw/holidays.csv            (145 条)
python 代码/collect_official.py       # -> ../data/raw/official_monthly.csv 等 (月报 50 篇、趋势预测 139 篇)
python 代码/collect_forecast_daily.py # -> ../data/raw/official_forecast_daily.csv（可选，需 OCR，约 10 分钟）
python 代码/make_report.py            # -> ../report/开题报告_南宁空气质量次日预测.docx
```

| 脚本 | 作用 | 关键实现 |
|---|---|---|
| `collect_weather.py` | 拉取逐小时气象再分析 | 分年请求，字段含气温、露点、湿度、降水、气压、云量、风速风向、短波辐射、边界层高度 |
| `collect_air_quality.py` | 拉取逐小时 CAMS 空气质量 | 字段含 O₃、PM2.5、PM10、NO₂、SO₂、CO、US AQI |
| `collect_official.py` | 抓取官网月报与半月趋势预测 | 列表页翻页 + 详情页解析，请求间隔 0.6—0.8 s，保存预测图 PNG |
| `collect_holidays.py` | 节假日/调休表 | 按年请求，记录 `is_day_off`、`type`（statutory/rest/makeup_workday） |
| `collect_forecast_daily.py` | 官方半月预测图逐日等级解析（可选） | 调用 OCR 服务识别“优/良/轻度污染”等，结果存 `official_forecast_daily.csv`（1,654 条） |

采集脚本均可在 1 分钟内完成（`collect_official.py` 约 3—5 分钟），全部可重跑。

## 4. 产出

- `../data/raw/`：4 个源的原始表、官方预测图（139 张，体积较大，未纳入 Git）、OCR 缓存；
- `../report/开题报告_南宁空气质量次日预测.docx`：选题背景、数据源、任务定义、评价指标与计划。

数据质量盘点、清洗与最终数据集构建见 `../02-数据集构建/README.md`。
