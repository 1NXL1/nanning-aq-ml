# 南宁市 O₃ / PM₂.₅ 次日预测与高值日识别（机器学习项目实战）

本项目围绕“城市空气质量短期预测”这一公共服务问题，自行编写采集脚本，从 4 个公开数据源获取南宁市 2023-01 至 2026-11 的气象、污染物、节假日与官方公报数据，构建日尺度建模表，比较持续性基线、气候态基线、Ridge、随机森林与梯度提升模型；辅助任务为“次日高 O₃ 潜势日识别”。仓库同时提供**预测 demo（命令行 + 网页）**，以及**与官方半月趋势预测的逐日对照**。

## 1. 环境

- Python 3.10+
- 依赖：`pip install -r requirements.txt`
- 采集脚本需要联网（Open-Meteo、timor.tech、南宁市生态环境局官网均为公开接口/页面）
- 可选的官方预测图解析需要 OCR 服务（MediaKit CLI），不跑也能复现其余全部结果

## 2. 目录结构

```
nanning-aq-ml/
├── src/
│   ├── config.py                  # 城市坐标、日期范围、路径配置
│   ├── collect_weather.py         # 数据源1：Open-Meteo 历史气象 API
│   ├── collect_air_quality.py     # 数据源2：Open-Meteo 空气质量 API（CAMS）
│   ├── collect_official.py        # 数据源3：南宁市生态环境局官网（月报/趋势预测）
│   ├── collect_holidays.py        # 数据源4：timor.tech 法定节假日 API
│   ├── collect_forecast_daily.py  # 官方半月预测图的逐日等级解析（OCR，可选）
│   ├── build_dataset.py           # 小时→日聚合、多源对齐、特征构建
│   ├── aqi.py                     # 按 HJ 633—2012 由浓度换算 AQI 与等级
│   ├── eda.py                     # 数据探索与图表
│   ├── train_eval.py              # 基线 + 模型比较 + 评估，保存模型与测试集预测
│   ├── compare_official.py        # 官方预测 / 模型预测 / 实测 三方等级对照
│   ├── predict.py                 # 命令行预测 demo
│   └── app.py                     # 网页预测 demo（Flask）
├── data/raw/                      # 采集到的原始数据（csv，含预测图与 OCR 缓存）
├── data/processed/                # 建模表、AQI 表、测试集预测与指标结果
├── models/                        # Ridge O₃、Ridge PM2.5、高值日逻辑回归
├── figures/                       # 探索与评估图表
├── report/开题报告_南宁空气质量次日预测.docx / .pdf
└── README.md
```

## 3. 运行顺序

```bash
pip install -r requirements.txt
python src/collect_weather.py        # -> data/raw/weather_hourly.csv        (34,296 行)
python src/collect_air_quality.py    # -> data/raw/air_quality_hourly.csv    (34,296 行)
python src/collect_holidays.py       # -> data/raw/holidays.csv              (145 条)
python src/collect_official.py       # -> data/raw/official_monthly.csv 等   (月报 50 篇、趋势预测 139 篇)
python src/collect_forecast_daily.py # -> data/raw/official_forecast_daily.csv (可选，需 OCR，约 10 分钟)
python src/build_dataset.py          # -> data/processed/daily_dataset.csv   (1,429 天)
python src/aqi.py                    # -> data/processed/daily_aqi.csv       (AQI 与等级)
python src/eda.py                    # -> figures/ 探索图
python src/train_eval.py             # -> metrics_*.csv、test_pred_*.csv、models/*.joblib、评估图
python src/compare_official.py       # -> grade_summary.csv、grade_comparison.csv、fig_grade_compare.png
```

`collect_official.py` 逐页抓取官网列表页，含 0.6~0.8 秒请求间隔，全量运行约 3~5 分钟；其余脚本均可在 1 分钟内完成。

## 4. 数据源

| 编号 | 数据源 | 入口 | 采集方式 | 范围与数量 | 用途 |
|---|---|---|---|---|---|
| S1 | Open-Meteo 历史气象再分析 | `archive-api.open-meteo.com/v1/archive` | HTTP API（JSON） | 2023-01-01~2026-11-29，逐小时 34,296 行 | 气温、湿度、风、降水、辐射、边界层高度等特征 |
| S2 | Open-Meteo 空气质量（CAMS） | `air-quality-api.open-meteo.com/v1/air-quality` | HTTP API（JSON） | 同上，逐小时 34,296 行 | PM2.5/PM10/O₃/NO₂/SO₂/CO 浓度，构造标签 |
| S3 | 南宁市生态环境局 | `sthjj.nanning.gov.cn` | 网页抓取（列表页+详情页解析） | 市级月报 50 篇（2022-09~2026-10）、半月趋势预测 139 篇 | 官方口径核验、外部基准、逐日等级对照 |
| S4 | timor.tech 节假日 | `timor.tech/api/holiday/year/{year}` | HTTP API（JSON） | 2023~2026 共 145 条 | 节假日、调休、补班日历特征 |

## 5. 建模设定

- 预测目标：t+1 日 O₃ 日最大 8 小时平均（MDA8）、t+1 日 PM2.5 日均浓度
- 输入：只用 t 日及以前可获得的观测（气象、污染物、滞后/滚动统计）＋ t+1 日日历（可提前获知）
- 切分：训练 2023-01-01~2025-12-31（908 天），测试 2026-01-01~2026-11-29（332 天），严格按时间，不打乱
- 对照：持续性（明天=今天）、气候态（训练集同月均值）
- 模型：Ridge、随机森林、HistGradientBoosting；分类任务另加带平衡权重的逻辑回归

## 6. 结果（测试集）

| 任务 | 模型 | MAE | RMSE | R² |
|---|---|---|---|---|
| 次日 O₃ MDA8 | 持续性 | 16.80 | 20.93 | 0.474 |
| 次日 O₃ MDA8 | Ridge | **14.98** | **18.64** | **0.583** |
| 次日 O₃ MDA8 | 随机森林 | 15.53 | 19.42 | 0.547 |
| 次日 PM2.5 | 持续性 | 5.46 | 7.50 | 0.568 |
| 次日 PM2.5 | Ridge | **5.12** | **6.56** | **0.669** |

高 O₃ 日识别（阈值取训练集 90 分位 144.6 μg/m³，测试集正例 18.4%）：逻辑回归 F1 0.582 / PR-AUC 0.655，优于持续性规则 F1 0.525。

### 6.1 与官方半月趋势预测的对照

把 139 篇官方半月预测的逐日等级表 OCR 成结构化数据（1,654 条日期—等级记录，1,099 天可与实测对齐；区间等级取较差一档）：

| 预测来源 | 对照天数 | 等级完全命中 | 污染日召回 | 污染日精度 | 污染日 F1 |
|---|---|---|---|---|---|
| 官方半月预测（全期） | 1,099 | 0.561 | 0.119 | 0.206 | 0.151 |
| 官方半月预测（2026） | 241 | 0.631 | 0.250 | 0.385 | 0.303 |
| 本模型（2026，共同日期） | 240 | 0.742 | 0.350 | 0.636 | 0.452 |
| 本模型（2026，全部） | 332 | 0.738 | 0.280 | 0.636 | 0.389 |

官方是提前半个月发布的区间预报，天然偏保守、几乎不报污染；模型使用当天观测，信息条件更好，因此上面的差距应理解为“互补”而非“模型优于官方”。

## 7. 已知问题与后续工作

1. **标签口径**：S2 为 CAMS 格点同化产品，与国控站观测存在系统差异（官方 2026-10 的 O₃-8h 第 90 百分位为 142 μg/m³，格点同月 p90 为 167 μg/m³）。因此绝对阈值（160 μg/m³）不宜直接用作“超标”标签，本项目改用训练集分位数定义“高值日”。后续计划接入国控站逐日数据重标。
2. **官网预警栏目为动态加载页面**，本次未采集到预警通知，改用月报中的污染天数作为事件信息。
3. 气象使用再分析值而非当日预报值，属“完美气象”设定；业务化时需换成预报场并重新评估。
4. 超标/高值样本偏少，分类任务对阈值敏感，需进一步做重采样与代价敏感学习。
5. demo 为历史回放模式（用数据集中该日及以前的特征推理），接实时数据需替换特征来源。

## 8. 预测 demo

命令行（给定观测日，输出次日预测）：

```bash
python src/predict.py 2026-11-28
```

```
观测日 2026-11-28 → 预测日 2026-11-29
--------------------------------------------
预测_O3_MDA8      111.9
预测_PM25         20.2
预测_AQI          60.0
预测_等级           良
高值日概率           0.051
实测_O3_MDA8      122.6
实测_PM25         23.0
```

网页（单页表单，输入日期即可）：

```bash
python src/app.py          # 打开 http://127.0.0.1:8000
```

两个入口都加载 `models/` 下三个模型，特征组装与 `build_dataset.py` 保持一致。

## 9. 代码仓库

已托管于 GitHub：<https://github.com/1NXL1/nanning-aq-ml>

```bash
git clone https://github.com/1NXL1/nanning-aq-ml.git
```
