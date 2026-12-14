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
│   ├── clean_data.py              # 清洗：PM10≥PM2.5、月报等级逻辑、缺测标记
│   ├── build_dataset.py           # 小时→日聚合、多源对齐、特征构建
│   ├── audit_data.py              # 盘点、质量规则、问题案例、合并核查与样本溯源
│   ├── eda_stage2.py              # 指南二 EDA：6 个问题与图表
│   ├── build_candidates.py        # 6 套候选数据集（C0—C5）
│   ├── finalize_dataset.py        # 最终数据集、字段说明、划分记录
│   ├── check_final_dataset.py     # 最终数据集核验与 Ridge 冒烟测试
│   ├── aqi.py                     # 按 HJ 633—2012 由浓度换算 AQI 与等级
│   ├── eda.py                     # 数据探索与图表
│   ├── train_eval.py              # 基线 + 模型比较 + 评估，保存模型与测试集预测
│   ├── compare_official.py        # 官方预测 / 模型预测 / 实测 三方等级对照
│   ├── predict.py                 # 命令行预测 demo
│   └── app.py                     # 网页预测 demo（Flask）
├── data/raw/                      # 采集到的原始数据（csv，含预测图与 OCR 缓存）
├── data/cleaned/                  # 清洗后的气象、空气质量、官方月报
├── data/processed/                # 建模表、AQI 表、测试集预测与指标结果
├── data/audit/                    # 盘点表、质量规则、问题与前后对照、合并统计、EDA 结论
├── data/candidates/               # 6 套候选数据集
├── data/final/                    # 最终建模表、字段说明、划分记录、核验结果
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
python src/clean_data.py             # -> data/cleaned/*.csv               (清洗与缺测标记)
python src/build_dataset.py          # -> data/processed/daily_dataset.csv   (1,429 天)
python src/aqi.py                    # -> data/processed/daily_aqi.csv       (AQI 与等级)
python src/eda.py                    # -> figures/ 探索图
python src/train_eval.py             # -> metrics_*.csv、test_pred_*.csv、models/*.joblib、评估图
python src/compare_official.py       # -> grade_summary.csv、grade_comparison.csv、fig_grade_compare.png

# 指南二：数据质量、EDA 与数据集版本
python src/audit_data.py             # -> data/audit/*.csv                  (盘点、14 条规则、7 项问题、合并统计)
python src/eda_stage2.py             # -> figures/stage2/fig_q1—q6.png       (6 个分析问题)
python src/build_candidates.py       # -> data/candidates/C0—C5.csv         (6 套候选数据集)
python src/finalize_dataset.py       # -> data/final/model_dataset.csv 等    (1,421 行、47 个特征)
python src/check_final_dataset.py    # -> data/final/verification.json      (缺失/重复/划分/Ridge 冒烟测试)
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

高 O₃ 日识别（阈值取训练集 90 分位（本轮复核为 143.2 μg/m³），测试集正例 18.4%）：逻辑回归 F1 0.582 / PR-AUC 0.655，优于持续性规则 F1 0.525。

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


## 10. 指南二：数据质量与数据集构建

本阶段在指南一的数据与任务基础上，完成盘点、清洗、整合核查、探索性分析和候选数据集比较，最终确定 `data/final/model_dataset.csv`。

| 产出 | 路径 | 内容 |
|---|---|---|
| 数据源盘点 | `data/audit/source_inventory.csv` | 7 个源表/子表的记录数、覆盖范围、关键字段、用途与缺口 |
| 质量检查 | `data/audit/quality_rules.csv` | 14 条检查规则与结果 |
| 问题清单 | `data/audit/quality_issues.csv` | 7 项问题、规模、证据与处理依据 |
| 前后对照 | `data/audit/before_after.csv` | 6 个实际记录的处理前后变化 |
| 合并核查 | `data/audit/merge_stats.csv` | 5 组匹配的匹配数与未匹配原因 |
| 样本溯源 | `data/audit/sample_trace.csv` | 2025-06-15 从原始小时记录到整合样本的逐项对应 |
| EDA | `figures/stage2/`、`data/audit/eda_findings.csv` | 6 个问题、图表、发现及对设计的影响 |
| 候选数据集 | `data/candidates/`、`data/audit/candidate_comparison.csv` | C0—C5 六套方案与比较表 |
| 最终数据集 | `data/final/model_dataset.csv` | 1,421 行 × 55 列（47 特征 + 3 标签 + 3 辅助标签 + 日期/划分） |

### 10.1 最终数据集

- 样本：2023-01-08—2026-11-28，共 1,421 天，无缺失、无重复日期。
- 特征：47 个，只使用 t 日及以前可获得的观测、气象、日历与滞后项；`blh_max` 缺失的 183 天用 2023 年同月中位数插补（仅用缺测前历史），并保留 `blh_missing` 标记。
- 标签：`y_next_o3_mda8`、`y_next_pm25_mean`；分类标签 `y_next_o3_exceed`（>160）、`y_high90`（>143.2）、`y_pm25_high`（>43.3）。
- 划分：`split` 列按时间切分，train 1,089 天（2023-01-08—2025-12-31），test 332 天（2026-01-01—2026-11-28），不打乱、不交叉。
- 阈值只用训练集计算，测试集不参与标签阈值与任何特征统计。

读取示例：

```python
import pandas as pd
df = pd.read_csv("data/final/model_dataset.csv", parse_dates=["date"])
train = df[df.split == "train"]
test = df[df.split == "test"]
feature_cols = [c for c in df.columns if c not in ("date", "split") and not c.startswith("y_")]
X_train, y_train = train[feature_cols], train["y_next_o3_mda8"]
X_test, y_test = test[feature_cols], test["y_next_o3_mda8"]
```

字段说明见 `data/final/data_dictionary.csv`（55 行），划分记录见 `data/final/split_records.csv`，数据集体检结果见 `data/final/verification.json`（Ridge 冒烟测试：O₃ MAE 14.91 / R² 0.588，PM₂.₅ MAE 5.33 / R² 0.655）。

### 10.2 候选方案速览

| 方案 | 差异 | 样本数 | 用途 |
|---|---|---|---|
| C0 | 全部可得字段，含官方月报与未插补边界层 | 1,212 | 信息上界对照 |
| C1 | 核心特征，弃边界层与官方字段 | 1,421 | 最大覆盖对照 |
| C2 | C1 + 边界层插补与缺失标记 | 1,421 | **主数据集** |
| C3 | C2 + 90 分位高值标签 | 1,421 | 高值日分类 |
| C4 | C2 的 3—10 月样本 | 980 | 暖季 O₃ 诊断 |
| C5 | C2 的 11—2 月样本，主目标 PM₂.₅ | 441 | 冬季 PM₂.₅ 诊断 |

数据集报告见 `report/数据集报告_南宁空气质量次日预测.docx`。

## 11. 指南三：模型比较、调参与最终测试

本阶段沿用指南二确定的任务与数据集（`data/final/model_dataset.csv`，1,421 天 × 47 特征），在原有 train / test 划分内部再切出验证段，用于模型选择；test（2026-01-01—2026-11-28，332 天）只在最后评估一次。

- 三段划分：dev 2023-01-08—2024-12-31（724 天，训练）｜val 2025-01-01—2025-12-31（365 天，选择与调参）｜test 2026 年（332 天，最终测试）。
- 高值日阈值：O₃ MDA8 > 143.2 μg/m³（训练集 90 分位），PM₂.₅ 高值 > 43.3 μg/m³。
- 所有方案共用同一划分、同一特征、同一指标体系，结果表落在 `data/modeling/`，图在 `figures/stage3/`。

### 11.1 运行顺序（指南三）

```bash
python src/m3_step2_compare.py    # 参照方法（持续性/气候态/规则）+ 8 种模型的初始比较
python src/m3_step3_tuning.py     # 正则强度、树模型参数网格、分类阈值与类别权重
python src/m3_step4_data_plans.py # 8 个数据方案（特征子集、目标变换、样本范围、加权）
python src/m3_step5_cases.py      # 分组误差诊断与 6 个典型案例
python src/m3_step6_improve.py    # 5 种改进（高值加权、专家模型、模型组合）
python src/m3_step7_stability.py  # 稳定性：5 个验证批次 + 10 次训练重抽
python src/m3_step8_final.py      # 最终测试并保存模型到 models/stage3/
python src/m3_predict.py 2026-11-28  # 用保存的模型做单日预测
```

依赖：`scikit-learn` / `pandas` / `numpy` / `scipy` / `joblib` / `matplotlib`。本环境未安装 LightGBM 与 XGBoost，梯度提升用 `HistGradientBoostingRegressor` 代表。

### 11.2 关键结果（val 与 test）

| 环节 | 结论 | 数字 |
|---|---|---|
| 参照方法 | 持续性（明天=今天）已是不弱的基线 | val：O₃ MAE 16.79、PM₂.₅ 7.70；test：16.80 / 5.46 |
| 初始比较 | 线性模型在 O₃ 上占优，树模型在 PM₂.₅ 上占优 | val 最优：Lasso O₃ 15.37（R² 0.515）；HistGB PM₂.₅ 6.64（R² 0.628） |
| 高值日识别 | 逻辑回归明显强于树模型与"今天已超标"规则 | val F1 0.585 vs 规则 0.543、随机森林 0.264 |
| 参数调整 | 正则强度收益大，树模型参数收益小 | Ridge α=1→100：O₃ 16.47→15.32；Lasso α=1.0：15.14；HistGB H2：PM₂.₅ 6.46 |
| 数据方案 | 8 个方案无一能同时改善两个目标，保留基准 | A0 15.14 / 6.46；去掉边界层 15.10 但 PM₂.₅ 6.52；只训练暖季 15.68；18 个月 15.26 |
| 改进 | 高值加权 Lasso（k=1.0）以 1.9% 的整体代价换取高值段 12.9% 改善 | 整体 15.14→15.43，高值段 27.21→23.69，偏差 −26.45→−21.47，召回 0.400→0.500 |
| 稳定性 | 整体 MAE 差异在噪声内，高值段优势稳定 | 5 批 + 10 次重抽：整体 S1 略优（2.4%），高值段 S2 15 轮全胜 |
| 最终测试（2026） | O₃ 主模型 S2 优于持续性与等权基线 | MAE 14.74、RMSE 18.57、R² 0.586、偏差 −0.06、高值段 18.25 |
| 最终测试（2026） | PM₂.₅ 用 HistGB，与 Ridge 备选几乎打平 | HistGB 5.52 / R² 0.619；Ridge α=300 5.34 / R² 0.646（选择不稳定，两者都保存） |
| 高值日判定 | 阈值法略优于独立分类器，并集召回最高 | S2 阈值 F1 0.593 / 召回 0.500；逻辑回归 0.579 / 0.484；并集召回 0.531 |

### 11.3 模型文件

`models/stage3/`：

| 文件 | 内容 | 用途 |
|---|---|---|
| `o3_lasso_weighted.joblib` | StandardScaler + Lasso(α=1, 样本权重 1+1[y≥143.2]) | O₃ 主模型（高值预警） |
| `o3_lasso.joblib` | StandardScaler + Lasso(α=1) | O₃ 对照模型 |
| `pm25_histgb.joblib` | HistGradientBoostingRegressor(H2) | PM₂.₅ 主模型 |
| `pm25_ridge_alt.joblib` | StandardScaler + Ridge(α=300) | PM₂.₅ 备选 |
| `high_logit.joblib` | StandardScaler + LogisticRegression(C=0.5) | 高值日概率 |
| `model_card.json` | 特征顺序、超参数、测试指标、已知局限 | 复用说明 |

### 11.4 报告

建模实验报告：`report/建模实验报告_南宁空气质量次日预测.docx`（含表 1—14、图 1—13），生成脚本 `src/make_report_stage3.py`。
