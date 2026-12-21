"""项目全局配置：城市坐标、时间范围、路径。"""
from pathlib import Path

# 南宁市中心坐标（用于向公开 API 请求网格数据；Open-Meteo 实际返回最近网格点 ~22.8N,108.37E）
LAT = 22.817
LON = 108.366
CITY = "南宁市"
TIMEZONE = "Asia/Shanghai"

START_DATE = "2023-01-01"
END_DATE = "2026-11-29"

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
CLEANED = ROOT / "data" / "cleaned"
AUDIT = ROOT / "data" / "audit"
CANDIDATES = ROOT / "data" / "candidates"
FINAL = ROOT / "data" / "final"
FIGURES = ROOT / "figures"
for _p in (RAW, PROCESSED, CLEANED, AUDIT, CANDIDATES, FINAL, FIGURES):
    _p.mkdir(parents=True, exist_ok=True)
