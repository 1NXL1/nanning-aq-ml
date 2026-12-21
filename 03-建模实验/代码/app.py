"""最小可运行 Web demo：输入观测日，页面展示次日 O₃ / PM2.5 / AQI / 高值日概率。

运行：
    pip install flask
    python src/app.py
    浏览器打开 http://127.0.0.1:8000
"""
import sys
from pathlib import Path

import pandas as pd
from flask import Flask, request

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C
from predict import predict

app = Flask(__name__)

PAGE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>南宁空气质量次日预测</title>
<style>
 body{{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;background:#f7f8fa;margin:0;color:#1f2329}}
 .wrap{{max-width:760px;margin:40px auto;background:#fff;border-radius:14px;padding:28px 32px;box-shadow:0 8px 28px rgba(0,0,0,.06)}}
 h1{{font-size:20px;margin:0 0 6px}} .sub{{color:#8a919f;font-size:13px;margin-bottom:24px}}
 form{{display:flex;gap:10px;margin-bottom:24px}} input{{padding:9px 12px;border:1px solid #dcdfe6;border-radius:8px;font-size:14px}}
 button{{padding:9px 18px;border:0;border-radius:8px;background:#165DFF;color:#fff;font-size:14px;cursor:pointer}}
 .grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}
 .card{{background:#f7f8fa;border-radius:10px;padding:16px}} .k{{color:#8a919f;font-size:12px}} .v{{font-size:24px;font-weight:600;margin-top:6px}}
 .unit{{font-size:12px;color:#8a919f;margin-left:2px}} .note{{margin-top:22px;font-size:12.5px;color:#8a919f;line-height:1.7}}
 .tag{{display:inline-block;padding:3px 10px;border-radius:20px;font-size:13px;background:#e8f0ff;color:#165DFF}}
</style></head><body><div class="wrap">
<h1>南宁市空气质量次日预测</h1>
<div class="sub">输入观测日，模型用当日及以前的观测预报次日（Demo 为历史回放模式）</div>
<form method="post"><input type="date" name="date" value="{date}"><button type="submit">预测</button></form>
<div class="grid">
 <div class="card"><div class="k">次日 O₃ MDA8</div><div class="v">{o3}<span class="unit">μg/m³</span></div></div>
 <div class="card"><div class="k">次日 PM2.5 日均</div><div class="v">{pm}<span class="unit">μg/m³</span></div></div>
 <div class="card"><div class="k">预测 AQI / 等级</div><div class="v">{aqi}<span class="unit">·</span> <span class="tag">{grade}</span></div></div>
</div>
<div class="note">高值日概率（≥训练集90分位 144.6 μg/m³）：<b>{prob}</b><br>
观测日 {tdate} → 预测日 {target}；实测 O₃ {ao3} / PM2.5 {apm}（用于核对，线上运行时可去掉）。<br>
数据来源：Open-Meteo 气象与空气质量 API、南宁市生态环境局月报、timor.tech 节假日。</div>
</div></body></html>"""


@app.route("/", methods=["GET", "POST"])
def index():
    date = request.form.get("date") or request.values.get("date")
    res = predict(date or None)
    return PAGE.format(
        date=res["观测日"], o3=res["预测_O3_MDA8"], pm=res["预测_PM25"],
        aqi=int(res["预测_AQI"]), grade=res["预测_等级"], prob=res["高值日概率"],
        tdate=res["观测日"], target=res["预测日"],
        ao3="—" if res["实测_O3_MDA8"] is None else res["实测_O3_MDA8"],
        apm="—" if res["实测_PM25"] is None else res["实测_PM25"],
    )


if __name__ == "__main__":
    print("启动: http://127.0.0.1:8000")
    app.run(host="0.0.0.0", port=8000, debug=False)
