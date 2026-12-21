"""数据源 3：南宁市生态环境局官网（政府公开信息，HTML 页面采集）。

入口：
  - 环境质量月报: https://sthjj.nanning.gov.cn/xxgk/zfxxgkml/hjzlzk/hjzlyb/
  - 污染天气预警: https://sthjj.nanning.gov.cn/xxgk/bmwj/
  - 中长期空气质量趋势预测: https://sthjj.nanning.gov.cn/xxgk/zfxxgkml/hjzlzk/hjkqzlqsyc/

采集内容：
  1. 市级逐月环境空气质量公报（官方观测口径的 PM2.5/PM10/O3/SO2/NO2/CO、优良天数、综合指数）
  2. 污染天气预警的启动/解除通知（可作为污染过程的事件标签）
  3. 官方半月趋势预测（作为模型的外部对照基准）

输出：data/raw/official_monthly.csv、data/raw/official_alerts.csv、data/raw/official_forecast.csv
"""
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C

BASE = "https://sthjj.nanning.gov.cn"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
LIST_PAGES = {
    "monthly": "/xxgk/zfxxgkml/hjzlzk/hjzlyb/",
    "alerts": "/xxgk/bmwj/",
    "forecast": "/xxgk/zfxxgkml/hjzlzk/hjkqzlqsyc/",
}


def get(url: str, retry: int = 3) -> str:
    for i in range(retry):
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            if r.status_code == 200:
                r.encoding = "utf-8"
                return r.text
        except requests.RequestException:
            pass
        time.sleep(2 + i * 2)
    raise RuntimeError(f"抓取失败: {url}")


def clean_html(html: str) -> str:
    html = re.sub(r"<script.*?</script>", " ", html, flags=re.S | re.I)
    html = re.sub(r"<style.*?</style>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", html)
    text = text.replace("&nbsp;", " ").replace("\u3000", " ")
    return re.sub(r"\s+", " ", text)


def list_items(section: str, max_pages: int = 12) -> list[dict]:
    items, seen = [], set()
    for page in range(max_pages):
        path = LIST_PAGES[section]
        url = BASE + path if page == 0 else BASE + path + f"index_{page}.html"
        try:
            html = get(url)
        except RuntimeError:
            break
        links = re.findall(r'<a[^>]+href="(\./t\d+\.html)"[^>]*>\s*([^<]{2,90})\s*</a>', html)
        if not links:
            break
        new = 0
        for href, title in links:
            href = href.replace("./", path)
            if href in seen:
                continue
            seen.add(href)
            items.append({"url": BASE + href, "title": re.sub(r"\s+", " ", title).strip()})
            new += 1
        if new == 0:
            break
        time.sleep(0.6)
    return items


NUM = r"([0-9]+(?:\.[0-9]+)?)"


def parse_monthly(text: str, title: str) -> dict:
    text = re.sub(r"\s+", "", text)  # 官网正文含大量空格/全角空格，先去空白再匹配
    rec = {"title": title}
    m = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月", title)
    if m:
        rec["year"], rec["month"] = int(m.group(1)), int(m.group(2))
    m = re.search(r"发布时间：\s*(\d{4}-\d{2}-\d{2})", text)
    if m:
        rec["publish_date"] = m.group(1)

    patterns = {
        "days_excellent": r"空气质量为优" + NUM + r"天",
        "days_good": r"，良" + NUM + r"天",
        "days_light_pollution": r"轻度污染" + NUM + r"天",
        "days_moderate_pollution": r"中度污染" + NUM + r"天",
        "days_heavy_pollution": r"重度污染" + NUM + r"天",
        "good_rate_pct": r"优良天数比例为" + NUM + r"%",
        "pm25_ugm3": r"PM2\.5平均浓度为" + NUM,
        "pm10_ugm3": r"PM10平均浓度为" + NUM,
        "o3_8h_90th_ugm3": r"O3日最大8小时平均第90百分位平均浓度为" + NUM,
        "o3_mean_ugm3": r"O3平均浓度为" + NUM,
        "so2_ugm3": r"SO2平均浓度为" + NUM,
        "no2_ugm3": r"NO2平均浓度为" + NUM,
        "co_95th_mgm3": r"CO日均值第95百分位平均浓度为" + NUM,
        "co_mean_mgm3": r"CO平均浓度为" + NUM,
        "composite_index": r"综合指数为" + NUM,
    }
    for key, pat in patterns.items():
        m = re.search(pat, text)
        if m:
            rec[key] = float(m.group(1))
    return rec


def parse_alert(text: str, title: str) -> dict:
    text = re.sub(r"\s+", "", text)
    rec = {"title": title}
    m = re.search(r"发布时间：\s*(\d{4}-\d{2}-\d{2})", text)
    if m:
        rec["publish_date"] = m.group(1)
    m = re.search(r"〔(\d{4})〕", title)
    if m:
        rec["year"] = int(m.group(1))
    m = re.search(r"第\s*(\d+)\s*号", title)
    if m:
        rec["serial_no"] = int(m.group(1))
    rec["action"] = "启动" if "启动" in title else ("解除" if "解除" in title else "其他")
    for level in ["黄色", "橙色", "红色", "蓝色"]:
        if level in title:
            rec["level"] = level
            break
    m = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", text)
    if m:
        rec["effective_date"] = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return rec


def parse_forecast(text: str, title: str) -> dict:
    text = re.sub(r"\s+", "", text)
    rec = {"title": title}
    m = re.search(r"（(\d{4})年(\d{1,2})月(\d{1,2})日-(?:(\d{1,2})月)?(\d{1,2})日）", title)
    if m:
        y = int(m.group(1)); m1 = int(m.group(2)); d1 = int(m.group(3))
        m2 = int(m.group(4)) if m.group(4) else m1
        d2 = int(m.group(5))
        rec["start_date"] = f"{y}-{m1:02d}-{d1:02d}"
        rec["end_date"] = f"{y + (1 if m2 < m1 else 0)}-{m2:02d}-{d2:02d}"
    m = re.search(r"发布时间：\s*(\d{4}-\d{2}-\d{2})", text)
    if m:
        rec["publish_date"] = m.group(1)
    for key, pat in {
        "aqi_range": r"AQI\s*(?:范围|在|预计为)?\s*(\d+[~\-—至]\d+)",
        "primary_pollutant": r"首要污染物(?:为|是)?\s*([Oo]₃?3?|PM2\.?5|PM10|臭氧)",
    }.items():
        m = re.search(pat, text)
        if m:
            rec[key] = m.group(1)
    return rec


def main():
    # 1) 市级逐月公报
    items = list_items("monthly", max_pages=14)
    city = [i for i in items if "南宁市生态环境质量信息" in i["title"]]
    print(f"[official] 月报列表 {len(items)} 条，其中市级 {len(city)} 条")
    rows = []
    for it in city:
        try:
            rec = parse_monthly(clean_html(get(it["url"])), it["title"])
            rec["url"] = it["url"]
            rows.append(rec)
        except RuntimeError as e:
            print("  skip", it["title"], e)
        time.sleep(0.8)
    monthly = pd.DataFrame(rows).sort_values(["year", "month"])
    monthly.to_csv(C.RAW / "official_monthly.csv", index=False, encoding="utf-8-sig")
    print(f"[official] 月报解析成功 {len(monthly)} 条, 覆盖 "
          f"{monthly['year'].min()}-{monthly['month'].min():02d} ~ "
          f"{monthly['year'].max()}-{monthly['month'].max():02d}")

    # 2) 污染天气预警
    items = list_items("alerts", max_pages=12)
    alerts_items = [i for i in items if "预警" in i["title"]]
    print(f"[official] 政策文件列表 {len(items)} 条，其中预警通知 {len(alerts_items)} 条")
    rows = []
    for it in alerts_items:
        try:
            rec = parse_alert(clean_html(get(it["url"])), it["title"])
            rec["url"] = it["url"]
            rows.append(rec)
        except RuntimeError:
            pass
        time.sleep(0.7)
    alerts = pd.DataFrame(rows)
    if len(alerts):
        alerts = alerts.sort_values("publish_date")
    alerts.to_csv(C.RAW / "official_alerts.csv", index=False, encoding="utf-8-sig")
    if len(alerts):
        print(f"[official] 预警记录 {len(alerts)} 条；启动 {(alerts['action']=='启动').sum()}，"
              f"解除 {(alerts['action']=='解除').sum()}")
    else:
        print("[official] 预警栏目为动态加载页面，本次未取到，改用月报中的污染天数作为事件标签")

    # 3) 官方半月趋势预测
    items = list_items("forecast", max_pages=10)
    rows = []
    for it in items:
        try:
            rec = parse_forecast(clean_html(get(it["url"])), it["title"])
            rec["url"] = it["url"]
            rows.append(rec)
        except RuntimeError:
            pass
        time.sleep(0.6)
    fc = pd.DataFrame(rows).sort_values("publish_date", ascending=False)
    fc.to_csv(C.RAW / "official_forecast.csv", index=False, encoding="utf-8-sig")
    print(f"[official] 趋势预测 {len(fc)} 条")


if __name__ == "__main__":
    main()
