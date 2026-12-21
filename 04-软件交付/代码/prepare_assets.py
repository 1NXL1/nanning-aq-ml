"""把仓库中最新的模型与数据复制到 04-软件交付/代码/assets，供 PyInstaller 一起打包。

用法（在仓库根目录或 04-软件交付/代码 目录执行均可）：
    python prepare_assets.py

复制内容：
    models/stage3/*.joblib, model_card.json        -> assets/models/stage3/
    data/final/model_dataset.csv                   -> assets/data/final/
    data/raw/holidays.csv                          -> assets/data/raw/
    data/raw/official_forecast_daily.csv           -> assets/data/raw/
    data/cleaned/official_monthly.csv              -> assets/data/cleaned/
    data/processed/daily_aqi.csv                   -> assets/data/processed/
    data/modeling/step8_test_predictions.csv       -> assets/data/modeling/
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent           # 04-软件交付/代码
ROOT = HERE.parents[1]                           # 仓库根目录
ASSETS = HERE / "assets"

FILES = [
    ("models/stage3/o3_lasso_weighted.joblib", "models/stage3"),
    ("models/stage3/o3_lasso.joblib", "models/stage3"),
    ("models/stage3/pm25_histgb.joblib", "models/stage3"),
    ("models/stage3/pm25_ridge_alt.joblib", "models/stage3"),
    ("models/stage3/high_logit.joblib", "models/stage3"),
    ("models/stage3/model_card.json", "models/stage3"),
    ("data/final/model_dataset.csv", "data/final"),
    ("data/raw/holidays.csv", "data/raw"),
    ("data/raw/official_forecast_daily.csv", "data/raw"),
    ("data/cleaned/official_monthly.csv", "data/cleaned"),
    ("data/processed/daily_aqi.csv", "data/processed"),
    ("data/modeling/step8_test_predictions.csv", "data/modeling"),
]


def main() -> int:
    missing = []
    for rel, sub in FILES:
        src = ROOT / rel
        dst = ASSETS / sub / Path(rel).name
        if not src.exists():
            missing.append(rel)
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        print(f"[assets] {rel} -> {dst.relative_to(HERE)}  ({src.stat().st_size/1024:.0f} KB)")
    sample = ASSETS / "样例_批量输入.csv"
    if not sample.exists():
        print("[assets] 警告：缺少样例文件 样例_批量输入.csv")
    if missing:
        print("[assets] 缺少以下文件：", missing)
        return 1
    size = sum(p.stat().st_size for p in ASSETS.rglob("*") if p.is_file())
    print(f"[assets] 完成，assets 合计 {size/1024/1024:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
