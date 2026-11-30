# 南宁市 O₃ / PM₂.₅ 次日预测与高值日识别（机器学习项目实战）

本项目围绕“城市空气质量短期预测”这一公共服务问题，自行编写采集脚本，从 4 个公开数据源获取南宁市 2023-01 至 2026-11 的气象、污染物、节假日与官方公报数据，构建日尺度建模表，并比较持续性基线、气候态基线、Ridge、随机森林与梯度提升模型；辅助任务为“次日高 O₃ 潜势日识别”。

## 1. 环境

- Python 3.10+
- 依赖：`pip install -r requirements.txt`
- 采集脚本需要联网（Open-Meteo、timor.tech、南宁市生态环境局官网均为公开接口/页面）

## 2. 目录结构

```
nanning-aq-ml/
├── src/
│   ├── config.py               # 城市坐标、日期范围、路径配置
│   ├── collect_weather.py      # 数据源1：Open-Meteo 历史气象 API
│   ├── collect_air_quality.py  # 数据源2：Open-Meteo 空气质量 API（CAMS）
│   ├── collect_official.py     # 数据源3：南宁市生态环境局官网（月报/趋势预测）
│   ├── collect_holidays.py     # 数据源4：timor.tech 法定节假日 API
│   ├── build_dataset.py        # 小时→日聚合、多源对齐、特征构建
│   ├── eda.py                  # 数据探索与图表
│   └── train_eval.py           # 基线 + 模型比较 + 评估
├── data/raw/                   # 采集到的原始数据（csv）
├── data/processed/             # 建模表与指标结果
├── figures/                    # 探索与评估图表
├── report/开题报告.docx         # 开题报告
└── README.md
```

## 3. 运行顺序

```bash
pip install -r requirements.txt
python src/collect_weather.py        # -> data/raw/weather_hourly.csv        (34,296 行)
python src/collect_air_quality.py    # -> data/raw/air_quality_hourly.csv    (34,296 行)
python src/collect_holidays.py       # -> data/raw/holidays.csv              (145 条)
python src/collect_official.py       # -> data/raw/official_monthly.csv 等   (月报 50 篇、趋势预测 139 篇)
python src/build_dataset.py          # -> data/processed/daily_dataset.csv   (1,429 天)
python src/eda.py                    # -> figures/ 探索图
python src/train_eval.py             # -> data/processed/metrics_*.csv, figures/ 评估图
```

`collect_official.py` 逐页抓取官网列表页，含 0.6~0.8 秒请求间隔，全量运行约 3~5 分钟；其余脚本均可在 1 分钟内完成。

## 4. 数据源

| 编号 | 数据源 | 入口 | 采集方式 | 范围与数量 | 用途 |
|---|---|---|---|---|---|
| S1 | Open-Meteo 历史气象再分析 | `archive-api.open-meteo.com/v1/archive` | HTTP API（JSON） | 2023-01-01~2026-11-29，逐小时 34,296 行 | 气温、湿度、风、降水、辐射、边界层高度等特征 |
| S2 | Open-Meteo 空气质量（CAMS） | `air-quality-api.open-meteo.com/v1/air-quality` | HTTP API（JSON） | 同上，逐小时 34,296 行 | PM2.5/PM10/O₃/NO₂/SO₂/CO 浓度，构造标签 |
| S3 | 南宁市生态环境局 | `sthjj.nanning.gov.cn` | 网页抓取（列表页+详情页解析） | 市级月报 50 篇（2022-09~2026-10）、半月趋势预测 139 篇 | 官方口径核验、事件与外部基准 |
| S4 | timor.tech 节假日 | `timor.tech/api/holiday/year/{year}` | HTTP API（JSON） | 2023~2026 共 145 条 | 节假日、调休、补班日历特征 |

## 5. 建模设定

- 预测目标：t+1 日 O₃ 日最大 8 小时平均（MDA8）、t+1 日 PM2.5 日均浓度
- 输入：只用 t 日及以前可获得的观测（气象、污染物、滞后/滚动统计）＋ t+1 日日历（可提前获知）
- 切分：训练 2023-01-01~2025-12-31（908 天），测试 2026-01-01~2026-11-29（332 天），严格按时间，不打乱
- 对照：持续性（明天=今天）、气候态（训练集同月均值）
- 模型：Ridge、随机森林、HistGradientBoosting；分类任务另加带平衡权重的逻辑回归

## 6. 初步结果（测试集）

| 任务 | 模型 | MAE | RMSE | R² |
|---|---|---|---|---|
| 次日 O₃ MDA8 | 持续性 | 16.80 | 20.93 | 0.474 |
| 次日 O₃ MDA8 | Ridge | **14.98** | **18.64** | **0.583** |
| 次日 O₃ MDA8 | 随机森林 | 15.53 | 19.42 | 0.547 |
| 次日 PM2.5 | 持续性 | 5.46 | 7.50 | 0.568 |
| 次日 PM2.5 | Ridge | **5.12** | **6.56** | **0.669** |

高 O₃ 日识别（阈值取训练集 90 分位 144.6 μg/m³，测试集正例 18.4%）：逻辑回归 F1 0.582 / PR-AUC 0.655，优于持续性规则 F1 0.525。

## 7. 已知问题与后续工作

1. **标签口径**：S2 为 CAMS 格点同化产品，与国控站观测存在系统差异（官方 2026-10 的 O₃-8h 第 90 百分位为 142 μg/m³，格点同月 p90 为 167 μg/m³）。因此绝对阈值（160 μg/m³）不宜直接用作“超标”标签，本项目改用训练集分位数定义“高值日”。后续计划接入国控站逐日数据重标。
2. **官网预警栏目为动态加载页面**，本次未采集到预警通知，改用月报中的污染天数作为事件信息。
3. 气象使用再分析值而非当日预报值，属“完美气象”设定；业务化时需换成预报场并重新评估。
4. 超标/高值样本偏少，分类任务对阈值敏感，需进一步做重采样与代价敏感学习。

## 8. 代码仓库

本地已初始化 Git 并完成提交。推送到远程后，把仓库地址填入开题报告“材料提交”一节：

```bash
git remote add origin <你的仓库地址>
git branch -M main
git push -u origin main
```
