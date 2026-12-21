# 02 数据集构建

在 01 阶段采集的原始数据基础上，完成**盘点 → 清洗 → 合并核查 → 探索性分析（EDA）→ 候选数据集比较 → 最终数据集定版**。

## 1. 代码与运行顺序

```bash
python 代码/clean_data.py            # -> ../data/cleaned/*.csv（清洗与缺测标记）
python 代码/build_dataset.py         # -> ../data/processed/daily_dataset.csv（1,429 天）
python ../common/aqi.py              # -> ../data/processed/daily_aqi.csv（HJ 633 换算 AQI 与等级）
python 代码/eda.py                   # -> ../figures/ 探索图
python 代码/audit_data.py            # -> ../data/audit/*.csv（盘点、14 条规则、7 项问题、合并统计）
python 代码/eda_stage2.py            # -> ../figures/stage2/fig_q1—q6.png（6 个分析问题）
python 代码/build_candidates.py      # -> ../data/candidates/C0—C5.csv（6 套候选数据集）
python 代码/finalize_dataset.py      # -> ../data/final/model_dataset.csv 等（1,421 行 × 55 列）
python 代码/check_final_dataset.py   # -> ../data/final/verification.json（缺失/重复/划分/Ridge 冒烟测试）
python 代码/make_dataset_report.py   # -> ../report/数据集报告_南宁空气质量次日预测.docx
```

## 2. 关键处理口径

- **小时→日聚合**：O₃ 取日最大 8 小时滑动平均（MDA8，要求窗口内 8 个整点齐全）；PM2.5/PM10 取日均；CO 取最大 8 小时滑动均值；辐射由 W/m² 累计换算 MJ/m²。
- **风向**：分解为 u/v 分量（u=-speed·sinθ，v=-speed·cosθ），并取日均。
- **日历特征**：星期、月份、年内正弦/余弦编码、是否周末、是否法定假日、是否补班、距最近假日天数。
- **边界层高度**：183 天缺测，用**缺测前历史**的 2023 年同月中位数插补，并保留 `blh_missing` 标记（不使用未来信息）。
- **标签**：所有目标做 `shift(-1)`，即用 t 日及以前的信息预测 t+1 日；`y_next_o3_exceed` 用 HJ 633 的 160 μg/m³，`y_high90` 用训练集 90 分位 143.2 μg/m³。
- **泄漏控制**：分位阈值只用训练集计算；测试集不参与任何特征统计与插补。

## 3. 数据质量与 EDA 结论

| 产出 | 路径 | 内容 |
|---|---|---|
| 数据源盘点 | `../data/audit/source_inventory.csv` | 7 个源表的记录数、覆盖范围、关键字段、用途与缺口 |
| 质量检查 | `../data/audit/quality_rules.csv` | 14 条检查规则与结果 |
| 问题清单 | `../data/audit/quality_issues.csv` | 7 项问题、规模、证据与处理依据 |
| 前后对照 | `../data/audit/before_after.csv` | 6 个实际记录的处理前后变化 |
| 合并核查 | `../data/audit/merge_stats.csv` | 5 组匹配的匹配数与未匹配原因 |
| 样本溯源 | `../data/audit/sample_trace.csv` | 2025-06-15 从原始小时记录到整合样本的逐项对应 |
| EDA | `../figures/stage2/`、`../data/audit/eda_findings.csv` | 6 个问题、图表、发现及对设计的影响 |

主要发现：O₃ 呈明显暖季单峰（3—9 月高、冬季低）；PM₂.₅ 冬季高、夏季低；高值 O₃ 日集中于晴朗、低湿、风速小、边界层高的日子；节假日与周末对 O₃ 有轻微影响；官方半月预测几乎不报污染日，且区间预报偏保守。

## 4. 候选数据集与最终定版

| 方案 | 差异 | 样本数 | 用途 |
|---|---|---|---|
| C0 | 全部可得字段，含官方月报与未插补边界层 | 1,212 | 信息上界对照 |
| C1 | 核心特征，弃边界层与官方字段 | 1,421 | 最大覆盖对照 |
| C2 | C1 + 边界层插补与缺失标记 | 1,421 | **主数据集** |
| C3 | C2 + 90 分位高值标签 | 1,421 | 高值日分类 |
| C4 | C2 的 3—10 月样本 | 980 | 暖季 O₃ 诊断 |
| C5 | C2 的 11—2 月样本，主目标 PM₂.₅ | 441 | 冬季 PM₂.₅ 诊断 |

最终数据集 `../data/final/model_dataset.csv`：

- 样本：2023-01-08—2026-11-28，共 **1,421 天**，无缺失、无重复日期；
- 特征：**47 个**（t 日及以前可获得的观测 + t+1 日日历）；
- 标签：`y_next_o3_mda8`、`y_next_pm25_mean`、`y_next_pm10_mean`、`y_next_o3_exceed`、`y_high90`、`y_pm25_high`；
- 划分：`split` 列按时间切分，train 1,089 天（2023-01-08—2025-12-31）、test 332 天（2026-01-01—2026-11-28）；
- 字段说明 `../data/final/data_dictionary.csv`（55 行），划分记录 `../data/final/split_records.csv`，体检结果 `../data/final/verification.json`（Ridge 冒烟测试：O₃ MAE 14.91 / R² 0.588，PM₂.₅ MAE 5.33 / R² 0.655）。

数据集报告：`../report/数据集报告_南宁空气质量次日预测.docx`。

## 5. 读取示例

```python
import pandas as pd
df = pd.read_csv("../data/final/model_dataset.csv", parse_dates=["date"])
train, test = df[df.split == "train"], df[df.split == "test"]
features = [c for c in df.columns if c not in ("date", "split") and not c.startswith("y_")]
X_train, y_train = train[features], train["y_next_o3_mda8"]
X_test, y_test = test[features], test["y_next_o3_mda8"]
```
