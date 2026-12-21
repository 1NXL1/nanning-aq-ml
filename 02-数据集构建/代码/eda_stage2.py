"""探索性数据分析（指南二）：围绕“次日 O3 / PM2.5 预测”提出 6 个问题。

输出：figures/stage2/fig_q1—fig_q6.png，data/audit/eda_findings.csv
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C

OUT = C.FIGURES / "stage2"
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC", "WenQuanYi Zen Hei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False
BLUE, ORANGE, GRAY = "#165DFF", "#FF7D00", "#86909C"

df = pd.read_csv(C.PROCESSED / "daily_dataset.csv", parse_dates=["date"])
df["season"] = df.date.dt.month.map({12: "冬季", 1: "冬季", 2: "冬季", 3: "春季", 4: "春季", 5: "春季",
                                    6: "夏季", 7: "夏季", 8: "夏季", 9: "秋季", 10: "秋季", 11: "秋季"})
df["year"] = df.date.dt.year
threshold = float(df.loc[df.date < "2026-01-01", "o3_mda8"].quantile(0.90))
findings = []


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


# ---------- Q1 目标分布与季节差异 ----------
season_order = ["春季", "夏季", "秋季", "冬季"]
fig, axes = plt.subplots(1, 2, figsize=(10, 4))
for ax, col, title, color in [(axes[0], "o3_mda8", "O3 MDA8（μg/m³）", BLUE),
                              (axes[1], "pm25_mean", "PM2.5 日均（μg/m³）", ORANGE)]:
    data = [df.loc[df.season == s, col].dropna() for s in season_order]
    parts = ax.violinplot(data, showmeans=True, showextrema=False, widths=0.75)
    for i, body in enumerate(parts["bodies"]):
        body.set_facecolor(color)
        body.set_alpha(0.55)
    ax.set_xticks(range(1, 5), season_order)
    ax.set_title(title, fontsize=11)
    ax.grid(axis="y", alpha=0.25)
    H, p = stats.kruskal(*data)
    ax.text(0.02, 0.96, f"Kruskal-Wallis H={H:.1f}, p={p:.1e}", transform=ax.transAxes, fontsize=8, va="top")
save(fig, "fig_q1_season")
means = df.groupby("season")[["o3_mda8", "pm25_mean"]].mean().reindex(season_order)
findings.append(dict(问题="Q1 目标变量的分布与季节差异如何？", 方法="分季节小提琴图 + Kruskal-Wallis 检验",
                     结果="；".join(f"{s} O3 {means.loc[s,'o3_mda8']:.1f}、PM2.5 {means.loc[s,'pm25_mean']:.1f}" for s in season_order),
                     发现="O3 春季最高、冬季最低；PM2.5 冬季显著高于夏季，两目标季节结构相反",
                     影响="支持设置暖季 O3 与冬季 PM2.5 两套季节子集候选数据集"))

# ---------- Q2 高值日频率与年际变化 ----------
yearly = df.groupby("year").agg(天数=("date", "size"),
                               超标160=("o3_mda8", lambda s: int((s > 160).sum())),
                               高值90分位=("o3_mda8", lambda s: int((s > threshold).sum())))
yearly["超标率"] = yearly["超标160"] / yearly["天数"] * 100
yearly["高值率"] = yearly["高值90分位"] / yearly["天数"] * 100
fig, ax = plt.subplots(figsize=(8, 4))
x = np.arange(len(yearly))
ax.bar(x - 0.2, yearly["超标160"], 0.4, label="> 160 μg/m³（国标阈值）", color=ORANGE)
ax.bar(x + 0.2, yearly["高值90分位"], 0.4, label=f"> {threshold:.1f} μg/m³（训练集 90 分位）", color=BLUE)
for i, (a, b) in enumerate(zip(yearly["超标160"], yearly["高值90分位"])):
    ax.text(i - 0.2, a + 1, str(int(a)), ha="center", fontsize=8)
    ax.text(i + 0.2, b + 1, str(int(b)), ha="center", fontsize=8)
ax.set_xticks(x, [f"{y}（{int(n)} 天）" for y, n in zip(yearly.index, yearly["天数"])])
ax.set_ylabel("天数")
ax.set_title("图 2  高 O3 日的年际分布：国标阈值与分位数阈值对比", fontsize=11)
ax.legend(frameon=False, fontsize=9)
ax.grid(axis="y", alpha=0.25)
save(fig, "fig_q2_highdays")
findings.append(dict(问题="Q2 高 O3 日有多频繁，年际是否稳定？", 方法="按年统计超标日与 90 分位高值日并绘图",
                     结果=f"全期 >160 共 {int((df.o3_mda8>160).sum())} 天（{ (df.o3_mda8>160).mean()*100:.1f}%），90 分位阈值 {threshold:.1f} 对应 {int((df.o3_mda8>threshold).sum())} 天（{(df.o3_mda8>threshold).mean()*100:.1f}%）",
                     发现="国标阈值样本极少且 2025 年集中，直接二分类会严重不平衡；90 分位标签每年都有足够正例",
                     影响="候选数据集 C3 改用训练集 90 分位定义高值日，保留 160 μg/m³ 作为对照标签"))

# ---------- Q3 气象驱动 ----------
cols = {"radiation_sum": "太阳辐射", "t_max": "最高气温", "blh_max": "边界层高度",
        "rh_mean": "相对湿度", "wind_speed_mean": "风速", "precip_sum": "降水量", "cloud_mean": "云量"}
cors = {v: df[[k, "o3_mda8"]].dropna().corr().iloc[0, 1] for k, v in cols.items()}
cors = dict(sorted(cors.items(), key=lambda kv: abs(kv[1]), reverse=True))
fig, axes = plt.subplots(1, 2, figsize=(10, 4), gridspec_kw={"width_ratios": [1, 1.25]})
axes[0].barh(list(cors)[::-1], list(cors.values())[::-1], color=[BLUE if v > 0 else ORANGE for v in list(cors.values())[::-1]])
axes[0].axvline(0, color="black", lw=0.8)
axes[0].set_title("与 O3 MDA8 的相关系数", fontsize=11)
axes[0].set_xlabel("Pearson r")
axes[0].grid(axis="x", alpha=0.25)
axes[0].set_xlim(-0.8, 0.75)
for i, v in enumerate(list(cors.values())[::-1]):
    axes[0].text(v + (0.015 if v >= 0 else -0.015), i, f"{v:.2f}", va="center",
                 ha="left" if v >= 0 else "right", fontsize=8)
sc = axes[1].scatter(df.radiation_sum, df.o3_mda8, c=df.t_max, cmap="YlOrRd", s=10, alpha=0.7)
axes[1].set_xlabel("太阳辐射（MJ/m²）")
axes[1].set_ylabel("O3 MDA8（μg/m³）")
axes[1].set_title("辐射—O3 关系（颜色=最高气温）", fontsize=11)
fig.colorbar(sc, ax=axes[1], label="°C")
save(fig, "fig_q3_meteo")
findings.append(dict(问题="Q3 哪些气象因子与 O3 关系最强？", 方法="Pearson 相关 + 辐射-温度散点",
                     结果="；".join(f"{k} r={v:+.2f}" for k, v in list(cors.items())[:5]),
                     发现="辐射、最高气温、边界层高度与 O3 正相关，湿度与风速负相关；辐射是最强单因子",
                     影响="核心特征保留辐射、气温、边界层与通风项，为边界层缺测的两种处理方案提供依据"))

# ---------- Q4 工作日 / 周末 / 节假日 ----------
def daytype(r):
    if r.is_day_off == 1:
        return "法定假日"
    return "周末" if r.dow >= 5 else "工作日"

df["day_type"] = df.apply(daytype, axis=1)
order = ["工作日", "周末", "法定假日"]
fig, axes = plt.subplots(1, 2, figsize=(10, 4))
for ax, col, title, color in [(axes[0], "o3_mda8", "O3 MDA8（μg/m³）", BLUE),
                              (axes[1], "pm25_mean", "PM2.5 日均（μg/m³）", ORANGE)]:
    data = [df.loc[df.day_type == t, col].dropna() for t in order]
    bp = ax.boxplot(data, tick_labels=[f"{t}\n(n={len(d)})" for t, d in zip(order, data)],
                    showfliers=False, patch_artist=True, widths=0.6)
    for patch in bp["boxes"]:
        patch.set_facecolor(color)
        patch.set_alpha(0.5)
    ax.set_title(title, fontsize=11)
    ax.grid(axis="y", alpha=0.25)
    H, p = stats.kruskal(*data)
    ax.text(0.02, 0.96, f"p={p:.3f}", transform=ax.transAxes, fontsize=8, va="top")
save(fig, "fig_q4_daytype")
g = df.groupby("day_type")[["o3_mda8", "pm25_mean"]].mean().reindex(order)
findings.append(dict(问题="Q4 工作日、周末与法定假日的污染水平是否不同？", 方法="分组箱线图 + Kruskal-Wallis 检验",
                     结果="；".join(f"{t} O3 {g.loc[t,'o3_mda8']:.1f}、PM2.5 {g.loc[t,'pm25_mean']:.1f}" for t in order),
                     发现="假日 O3 略高、PM2.5 略低，差异幅度约 2—3 μg/m³，弱于季节差异",
                     影响="日历特征保留但不作为主特征；不单独构造“仅假日样本”的候选集"))

# ---------- Q5 官方月报与 CAMS 口径 ----------
mon = pd.read_csv(C.AUDIT / "monthly_compare.csv")
fig, axes = plt.subplots(1, 2, figsize=(10, 4))
lim = [0, 60]
axes[0].plot(lim, lim, color=GRAY, ls="--", lw=1)
axes[0].scatter(mon.off_pm25, mon.cams_pm25, color=BLUE, s=26)
axes[0].set_xlabel("官方月报 PM2.5（μg/m³）")
axes[0].set_ylabel("CAMS 日均月聚合（μg/m³）")
axes[0].set_title(f"46 个月对比：r={mon.cams_pm25.corr(mon.off_pm25):.2f}", fontsize=11)
axes[0].grid(alpha=0.25)
axes[1].hist(mon.cams_pm25 - mon.off_pm25, bins=12, color=ORANGE, alpha=0.8)
axes[1].axvline(0, color="black", lw=0.8)
axes[1].set_xlabel("CAMS − 官方（μg/m³）")
axes[1].set_ylabel("月数")
axes[1].set_title(f"偏差均值 {(mon.cams_pm25-mon.off_pm25).mean():+.2f}，MAE {(mon.cams_pm25-mon.off_pm25).abs().mean():.2f}", fontsize=11)
axes[1].grid(axis="y", alpha=0.25)
save(fig, "fig_q5_official")
findings.append(dict(问题="Q5 官方月报与 CAMS 再分析的口径是否一致？", 方法="月均散点、偏差直方图",
                     结果=f"46 个月 r={mon.cams_pm25.corr(mon.off_pm25):.2f}，偏差均值 {(mon.cams_pm25-mon.off_pm25).mean():+.2f} μg/m³，MAE {(mon.cams_pm25-mon.off_pm25).abs().mean():.2f}",
                     发现="PM2.5 月均总体一致，但官方高值月更高（最高 57 对 43.8）；O3 官方给月均、标签是 MDA8，不可直接比较",
                     影响="官方字段适合做外部核验而非模型输入；候选 C0 保留、C1 起剔除，避免口径混用"))

# ---------- Q6 数据覆盖 ----------
cover = pd.read_csv(C.AUDIT / "monthly_coverage.csv")
cover["ym"] = pd.PeriodIndex(cover.ym, freq="M").to_timestamp()
fig, ax = plt.subplots(figsize=(9, 3.6))
ax.bar(cover.ym, cover.边界层缺测天, width=22, color=BLUE, label="边界层缺测天数")
ax.set_ylabel("每月缺测天数")
ax.set_title("边界层高度缺测的月度分布", fontsize=11)
ax.annotate("2024-01—2024-06\n连续 183 天整段缺测", xy=(pd.Timestamp("2024-03-15"), 30),
            xytext=(pd.Timestamp("2024-08-15"), 26), fontsize=9, color=ORANGE,
            arrowprops=dict(arrowstyle="->", color=ORANGE))
ax.set_ylim(0, 34)
ax.grid(axis="y", alpha=0.25)
save(fig, "fig_q6_coverage")
findings.append(dict(问题="Q6 关键特征的覆盖是否完整？", 方法="逐月统计边界层缺测天数并绘图",
                     结果="2024-01—2024-07 连续 183 天缺测，占全期 12.7%，其余月份完整",
                     发现="缺失不是随机点缺，而是整段系统性缺测，任何依赖该特征的模型都会在该期失效",
                     影响="形成 C1（弃用边界层）与 C2（缺测前历史同月插补+缺失标记）两种候选方案，用样本量和特征完整性权衡"))

pd.DataFrame(findings).to_csv(C.AUDIT / "eda_findings.csv", index=False, encoding="utf-8-sig")
print(pd.DataFrame(findings).to_string(max_colwidth=70))
print(f"\n[eda] 阈值 {threshold:.1f}；图 6 张 -> {OUT}")
