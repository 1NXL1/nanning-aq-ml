"""最终数据集核验：字段完整性、无缺失、时间划分正确，并用 Ridge 做可用性冒烟测试。"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C

d = pd.read_csv(C.FINAL / "model_dataset.csv", parse_dates=["date"])
meta = json.loads((C.FINAL / "metadata.json").read_text(encoding="utf-8"))
feat = [c for c in d.columns if c not in ("date", "split", "y_next_o3_mda8", "y_next_pm25_mean",
                                          "y_next_pm10_mean", "y_next_o3_exceed", "y_high90", "y_pm25_high")]
checks = {
    "行数": len(d), "字段数": d.shape[1], "特征数": len(feat),
    "日期范围": f"{d.date.min().date()} — {d.date.max().date()}",
    "缺失值": int(d.isna().sum().sum()), "重复日期": int(d.date.duplicated().sum()),
    "训练集": int((d.split == "train").sum()), "测试集": int((d.split == "test").sum()),
    "训练集日期": f"{d[d.split=='train'].date.min().date()} — {d[d.split=='train'].date.max().date()}",
    "测试集日期": f"{d[d.split=='test'].date.min().date()} — {d[d.split=='test'].date.max().date()}",
    "特征最大日期": str(d.date.max().date()), "标签定义": meta["classification_labels"],
}
tr, te = d[d.split == "train"], d[d.split == "test"]
for target, key in [("y_next_o3_mda8", "o3"), ("y_next_pm25_mean", "pm25")]:
    model = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(tr[feat], tr[target])
    pred = model.predict(te[feat])
    checks[f"{key}_Ridge_MAE"] = round(float(mean_absolute_error(te[target], pred)), 2)
    checks[f"{key}_Ridge_R2"] = round(float(r2_score(te[target], pred)), 3)
(C.FINAL / "verification.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(checks, ensure_ascii=False, indent=2))
