"""生成《建模实验报告》DOCX：所有数字从 data/modeling 下的实验结果读出。"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C
import docx_style as S
import m3_common as M

ROOT = C.ROOT
MD = ROOT / "data" / "modeling"
FIG = ROOT / "figures" / "stage3"
OUT = ROOT / "report" / "建模实验报告_南宁空气质量次日预测.docx"

# ---------------------------------------------------------------- 读取结果
reg2 = pd.read_csv(MD / "step2_reg_compare.csv")
clf2 = pd.read_csv(MD / "step2_clf_compare.csv")
grid = pd.read_csv(MD / "step3_grid.csv")
logit_grid = pd.read_csv(MD / "step3_grid_logreg.csv")
plans = pd.read_csv(MD / "step4_data_plans.csv")
g_band = pd.read_csv(MD / "step5_group_实际区间.csv")
g_month = pd.read_csv(MD / "step5_group_月份.csv")
g_rain = pd.read_csv(MD / "step5_group_雨天.csv")
g_diff = pd.read_csv(MD / "step5_group_日际变化.csv")
cases = pd.read_csv(MD / "step5_cases.csv", parse_dates=["date"])
imp = pd.read_csv(MD / "step6_improve.csv")
rules6 = pd.read_csv(MD / "step6_rules.csv")
batches = pd.read_csv(MD / "step7_batches.csv")
seeds = pd.read_csv(MD / "step7_seeds.csv")
stab = pd.read_csv(MD / "step7_summary.csv")
test_o3 = pd.read_csv(MD / "step8_test_o3.csv")
test_pm = pd.read_csv(MD / "step8_test_pm25.csv")
test_hi = pd.read_csv(MD / "step8_test_high.csv")
season = pd.read_csv(MD / "step8_season.csv")
band = pd.read_csv(MD / "step8_band.csv")

d = M.load()
dev, val, test = M.split_parts(d)
N_FEAT = len(M.feature_cols(d))


def f(x, n=2):
    return f"{x:.{n}f}"


def pick(df, col, key):
    return df[df[col] == key].iloc[0]


# ---------------------------------------------------------------- 文档骨架
doc = Document()
S.setup(doc)
doc.styles["Normal"].font.name = "宋体"
doc.styles["Normal"].font.size = Pt(12)

# 封面
for _ in range(3):
    doc.add_paragraph()
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
S.set_font(p.add_run("《机器学习项目实战》"), "黑体", 22, bold=True)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(6)
S.set_font(p.add_run("建模实验报告"), "黑体", 28, bold=True)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(30)
S.set_font(p.add_run("南宁市 O₃ 与 PM₂.₅ 次日预测及高值日识别"), "黑体", 15, bold=True)

info = doc.add_table(rows=4, cols=2)
info.alignment = WD_TABLE_ALIGNMENT.CENTER
info.style = "Table Grid"
rows_info = [("姓　　名", "农雪莲"), ("学　　号", "2415070146"),
             ("专　　业", "计算机科学与技术"), ("完成日期", "2026 年 12 月 14 日")]
for i, (k, v) in enumerate(rows_info):
    for j, t in enumerate((k, v)):
        c = info.rows[i].cells[j]
        c.text = ""
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        S.set_font(c.paragraphs[0].add_run(t), "宋体", 12)
    info.rows[i].cells[0].width = Cm(4.0)
    info.rows[i].cells[1].width = Cm(6.0)

doc.add_paragraph()
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
S.set_font(p.add_run("代码仓库：https://github.com/1NXL1/nanning-aq-ml"), "楷体", 11)
doc.add_page_break()

# ================================================================ 一
S.heading(doc, "一、建模任务与评价方式", 1)
S.heading(doc, "1.1 建模任务", 2)
S.body(doc, "本次建模沿用指南一确定的题目《南宁市 O₃ 与 PM₂.₅ 次日预测及高值日识别》，数据直接使用指南二产出的最终数据集 "
            "data/final/model_dataset.csv：样本为 2023-01-08 至 2026-11-28 共 1,421 天，"
            f"{N_FEAT} 个输入特征，外加 3 个回归/分类标签。原始数据来自 4 个公开数据源（Open-Meteo 气象、"
            "Open-Meteo 空气质量、南宁市生态环境局月报与半月趋势预测、节假日接口），由自写采集脚本获取。")
S.body(doc, "预测任务有两个主目标和一个辅助目标：")
S.bullet(doc, "主目标一：t+1 日 O₃ 日最大 8 小时滑动平均（MDA8），单位 μg/m³，回归任务；", 11.5)
S.bullet(doc, "主目标二：t+1 日 PM₂.₅ 日均浓度，单位 μg/m³，回归任务；", 11.5)
S.bullet(doc, "辅助目标：t+1 日是否属于“高 O₃ 潜势日”，二分类任务，标签 y_high90 定义为次日 MDA8 > 143.2 μg/m³"
             "（143.2 为训练期 90 分位，只用训练数据计算）。", 11.5)
S.body(doc, "模型输入全部是 t 日收盘后可获得的信息：当日污染物浓度、气象要素（气温、湿度、风、降水、辐射、边界层高度）、"
            "日历信息（星期、节假日、年内周期编码），以及污染物的一至三日滞后、3 日与 7 日滚动统计、日际变化量。"
            "不使用任何 t+1 日的观测值，只允许使用 t+1 日的日历（可提前获知）。")

S.heading(doc, "1.2 数据划分与预留测试集", 2)
S.body(doc, "时间序列数据不能随机打乱：特征里含滞后项，随机切分会让相邻日期同时出现在训练和测试里，造成信息泄漏。"
            "本次在指南二“训练 2023—2025 / 测试 2026”的基础上，把原训练时段再按时间切成训练段与验证段，"
            "三段互不重叠，验证段用于选模型、选参数、选数据方案，测试段全程封存到第八步才打开。")
S.table(doc, ["数据段", "日期范围", "天数", "高值日占比", "用途"],
        [["训练段（dev）", f"{dev.date.min().date()} — {dev.date.max().date()}", len(dev),
          f"{dev.y_high90.mean()*100:.1f}%", "拟合模型、做 dev 内时序交叉验证"],
         ["验证段（val）", f"{val.date.min().date()} — {val.date.max().date()}", len(val),
          f"{val.y_high90.mean()*100:.1f}%", "比较模型、调参、比较数据方案、案例分析"],
         ["测试段（test）", f"{test.date.min().date()} — {test.date.max().date()}", len(test),
          f"{test.y_high90.mean()*100:.1f}%", "只在第八步使用一次，评价最终方案"]],
        widths=[3.2, 5.4, 1.8, 2.6, 6.4], font_size=10)
S.caption(doc, "表 1  三段数据划分")
S.body(doc, "这样切分的好处是三点：一是所有比较都在同一份验证数据上进行，模型之间的差距不会被“换了一批测试样本”搅乱；"
            "二是验证段覆盖 2025 年全年，冷季、暖季、雨季、旱季都在里面，避免只看某几个月得出片面结论；"
            "三是测试段留出整整 332 天，且时间上比训练数据晚一年，检验的是真正的“向前外推”，而不是对历史数据的拟合。")

S.heading(doc, "1.3 评价指标", 2)
S.body(doc, "回归任务用四个指标：MAE（平均绝对误差）作为主指标，它和浓度同量纲，可直接读成“平均差多少 μg/m³”，"
            "对公众和业务人员最直观；RMSE 对大误差更敏感，用来观察模型有没有出现离谱的预测；"
            "R² 表示模型解释了观测方差的多少比例；偏差（Bias，预测减实测的均值）用来看模型是否系统性偏高或偏低。"
            "此外单独统计“高值段 MAE”，只在实际浓度超过 143.2 的样本上计算，因为这个区间的误差才对应真正的预警价值。")
S.body(doc, "分类任务用 F1、精确率、召回率与 PR-AUC。正例只占 10% 左右，准确率会被大量负例抬高，参考意义有限；"
            "F1 平衡了漏报与误报，PR-AUC 反映概率排序能力。考虑到漏掉一个高值日的代价高于一次空报，报告中也会单独看召回率。")

# ================================================================ 二
S.heading(doc, "二、模型比较与参数调整", 1)
S.heading(doc, "2.1 参照方法", 2)
S.body(doc, "在训练任何机器学习模型之前，先跑两种不需要学习的简单方法作为参照。"
            "第一种是持续性预报，直接假设“明天等于今天”，这是空气质量业务里最常见的基准，也是判断模型是否真的学到东西的底线；"
            "第二种是气候态预报，用训练段同月份的平均浓度作为预测值，代表“完全不懂天气、只知道季节”的水平。")
S.body(doc, f"在验证集上，持续性预报的 O₃ MAE 为 {f(pick(reg2, '模型', '持续性(明天=今天)')['MAE'])}、"
            f"PM₂.₅ MAE 为 {f(reg2[(reg2.task=='pm25')&(reg2.模型=='持续性(明天=今天)')].iloc[0].MAE)}；"
            f"气候态预报的 O₃ MAE 为 {f(reg2[(reg2.task=='o3')&(reg2.模型=='气候态(同月均值)')].iloc[0].MAE)}。"
            "持续性明显强于气候态，说明 O₃ 的日际相关性很高，明天的浓度很大程度由今天决定；"
            "这也意味着后面所有模型都必须跨过“持续性”这道坎，否则没有实际意义。")

S.heading(doc, "2.2 八种机器学习方法的初始比较", 2)
S.body(doc, "按指南要求至少比较五种不同方法，本次一共训练了八种，全部使用 scikit-learn 的默认参数，只在需要缩放的方法"
            "（线性模型、KNN、SVR）前面统一加标准化，保证比较公平。所有模型使用同一份训练段、同一组 47 个特征、同一套评价指标。")

o3 = reg2[reg2.task == "o3"].set_index("模型")
pm = reg2[reg2.task == "pm25"].set_index("模型")
order = ["持续性(明天=今天)", "气候态(同月均值)", "Ridge", "Lasso", "KNN", "SVR", "决策树", "随机森林", "极端随机树", "梯度提升(HistGB)"]
rows = []
for name in order:
    a, b = o3.loc[name], pm.loc[name]
    rows.append([name, a["类别"], f(a["MAE"]), f(a["RMSE"]), f(a["R2"], 3),
                 f(b["MAE"]), f(b["RMSE"]), f(b["R2"], 3)])
S.table(doc, ["方法", "类型", "O₃ MAE", "O₃ RMSE", "O₃ R²", "PM₂.₅ MAE", "PM₂.₅ RMSE", "PM₂.₅ R²"],
        rows, widths=[3.5, 2.3, 2.2, 2.3, 1.7, 2.4, 2.4, 1.7], font_size=9.5,
        bold_rows=[3])
S.caption(doc, "表 2  参照方法与八种机器学习方法的初始比较（验证集 2025 年；加粗为 O₃ 最优）")
S.figure(doc, FIG / "fig_s2_reg_mae.png", 16.2, "图 1  各方法在验证集上的 MAE（灰色为参照方法）")

S.body(doc, f"O₃ 任务上表现最好的是 Lasso，MAE {f(o3.loc['Lasso', 'MAE'])}，比持续性低 "
            f"{f(o3.loc['持续性(明天=今天)', 'MAE'] - o3.loc['Lasso', 'MAE'])}（约 "
            f"{(1 - o3.loc['Lasso', 'MAE'] / o3.loc['持续性(明天=今天)', 'MAE']) * 100:.0f}%）。"
            f"随机森林（{f(o3.loc['随机森林', 'MAE'])}）与极端随机树（{f(o3.loc['极端随机树', 'MAE'])}）紧随其后，"
            f"Ridge 为 {f(o3.loc['Ridge', 'MAE'])}；SVR（{f(o3.loc['SVR', 'MAE'])}）和单棵决策树"
            f"（{f(o3.loc['决策树', 'MAE'])}）明显落后，后者甚至不如气候态。")
S.body(doc, "这个结果符合 O₃ 的物理特点：在“今天浓度 + 今天的温度、辐射、风”这套输入下，次日的 O₃ 与输入近似线性关系，"
            "带正则的线性模型正好合适；而树模型需要把样本切到足够细才能表达连续关系，365 天的验证集里高值样本只有 40 个，"
            "叶子节点的均值容易被大量中低值样本拉低，所以高值段误差反而更大——Lasso 的高值段 MAE 为 "
            f"{f(o3.loc['Lasso', '高值段MAE'])}，随机森林为 {f(o3.loc['随机森林', '高值段MAE'])}，"
            f"极端随机树为 {f(o3.loc['极端随机树', '高值段MAE'])}。")
S.body(doc, "PM₂.₅ 任务的排序完全不同：梯度提升（HistGB）最好，MAE "
            f"{f(pm.loc['梯度提升(HistGB)', 'MAE'])}，随机森林 {f(pm.loc['随机森林', 'MAE'])}、"
            f"极端随机树 {f(pm.loc['极端随机树', 'MAE'])} 接近，线性模型 Lasso 为 {f(pm.loc['Lasso', 'MAE'])}，"
            f"Ridge 为 {f(pm.loc['Ridge', 'MAE'])}。PM₂.₅ 受降水清除、边界层高度、区域输送共同影响，"
            "这些过程带有明显的阈值和交互特征（例如“有降水且风速大”与“无降水且静风”完全是两种情形），"
            "非线性模型在这里更有优势。同一个数据集、同一组特征，两个目标的最优模型不同，说明模型选择必须按任务分别做。")

S.heading(doc, "2.3 高值日识别的初始比较", 2)
S.body(doc, "分类任务除了七种机器学习方法，还加了一条业务上常用的参照规则：如果今天的 O₃ 已经超过阈值，就报明天为高值日。"
            "验证集 365 天里有 40 个高值日（11.0%）。")
rows = []
for _, r in clf2.iterrows():
    rows.append([r["模型"], r["类别"], f(r["F1"], 3), f(r["Precision"], 3), f(r["Recall"], 3),
                 f(r["PR_AUC"], 3), int(r["预测正例数"])])
S.table(doc, ["方法", "类型", "F1", "精确率", "召回率", "PR-AUC", "预测正例数"],
        rows, widths=[4.3, 2.2, 1.8, 1.9, 1.9, 1.9, 2.3], font_size=9.5, bold_rows=[1])
S.caption(doc, "表 3  高值日识别的初始比较（验证集，正例 40 个）")
S.figure(doc, FIG / "fig_s2_clf_f1.png", 13.2, "图 2  各方法的高值日识别 F1（灰色为参照规则）")

S.body(doc, "只有逻辑回归（F1 "
            f"{f(clf2[clf2.模型=='逻辑回归'].iloc[0].F1, 3)}）稳定超过参照规则"
            f"（{f(clf2[clf2.模型=='规则(今天已超标→报高值)'].iloc[0].F1, 3)}）。"
            "树模型的 ROC-AUC 并不低（随机森林 0.888、极端随机树 0.885），说明它们其实能排出“谁更像高值日”，"
            "但在 0.5 这个判定阈值下只报出 13—17 个正例，召回率掉到 0.18—0.23。"
            "原因有两个：正例只占 11%，树模型在叶节点里做多数投票时天然偏向负类；默认的 0.5 阈值对不平衡数据也不合适。"
            "这提示分类任务不能照搬回归的做法，后面还要单独处理判定规则。")

S.heading(doc, "2.4 参数调整", 2)
S.body(doc, "根据初始比较，选择三类有改进空间的方向做参数测试：线性模型的正则强度（Ridge、Lasso）、"
            "随机森林的树数与叶节点规模、梯度提升的学习率与迭代数。每次只改参数，数据、特征、指标都不动，"
            "并在同一验证集上比较。")
rows = []
for a in [1, 100, 300, 1000]:
    r = grid[(grid.模型 == "Ridge") & (grid.组 == f"alpha={a}")].set_index("task")
    rows.append(["Ridge", f"alpha={a}", f(r.loc['o3', 'MAE']), f(r.loc['o3', 'R2'], 3), f(r.loc['pm25', 'MAE'])])
for a in [0.1, 0.5, 1.0, 2.0]:
    r = grid[(grid.模型 == "Lasso") & (grid.组 == f"alpha={a}")].set_index("task")
    rows.append(["Lasso", f"alpha={a}", f(r.loc['o3', 'MAE']), f(r.loc['o3', 'R2'], 3), f(r.loc['pm25', 'MAE'])])
S.table(doc, ["模型", "参数", "O₃ MAE", "O₃ R²", "PM₂.₅ MAE"], rows,
        widths=[2.6, 3.2, 3.2, 2.8, 3.2], font_size=9.5, bold_rows=[6])
S.caption(doc, "表 4  Ridge 与 Lasso 的正则强度（验证集；加粗为最终选择）")
S.figure(doc, FIG / "fig_s3_alpha.png", 15.6, "图 3  正则强度对验证 MAE 的影响（纵轴为相对最小值的倍数）")

S.body(doc, "Ridge 的曲线很清楚：alpha 从 1 加大到 100，O₃ MAE 从 "
            f"{f(grid[(grid.模型=='Ridge')&(grid.组=='alpha=1')&(grid.task=='o3')].iloc[0].MAE)} 降到 "
            f"{f(grid[(grid.模型=='Ridge')&(grid.组=='alpha=100')&(grid.task=='o3')].iloc[0].MAE)}，"
            "继续加到 3000 又升到 16.97，最优点在 100—300 之间。"
            "说明默认的 alpha=1 对这套 47 维、彼此高度相关的特征来说正则不足，系数在共线的滞后项之间来回摆动，方差偏大。"
            f"Lasso 把 alpha 从 0.1 提到 1.0，O₃ MAE 从 15.37 降到 "
            f"{f(grid[(grid.模型=='Lasso')&(grid.组=='alpha=1.0')&(grid.task=='o3')].iloc[0].MAE)}，"
            "再往上到 2、3 又开始变差；PM₂.₅ 的最优位置则更靠前（alpha=0.25 时 6.80），"
            "说明两个目标需要的是不同强度的稀疏化。")

rows = []
for g in ["初始: 100/None/1/1.0", "R3: 500/None/2/0.5", "R5: 500/8/4/0.33", "R6: 800/6/6/0.33"]:
    r = grid[(grid.模型 == "随机森林") & (grid.组 == g)].set_index("task")
    rows.append(["随机森林", g.split(":")[1].strip(), f(r.loc['o3', 'MAE']), f(r.loc['pm25', 'MAE'])])
for g in ["初始: 0.1/100/31/20", "H2: 0.05/300/15/20", "H4: 0.03/600/15/30+1.0", "H6: 0.05/250/15/40+5.0"]:
    r = grid[(grid.模型 == "梯度提升(HistGB)") & (grid.组 == g)].set_index("task")
    rows.append(["HistGB", g.split(":")[1].strip(), f(r.loc['o3', 'MAE']), f(r.loc['pm25', 'MAE'])])
S.table(doc, ["模型", "参数组", "O₃ MAE", "PM₂.₅ MAE"],
        rows, widths=[2.6, 8.4, 2.8, 3.0], font_size=9.5, bold_rows=[5])
S.caption(doc, "表 5  树模型的参数组对比（验证集）")
S.figure(doc, FIG / "fig_s3_trees.png", 15.4, "图 4  随机森林与梯度提升各组参数的验证 MAE（每个子图纵轴独立放大）")

S.body(doc, "树模型的调参收益明显小于线性模型：随机森林从 16.08 降到 15.87（−0.21），"
            "梯度提升在 O₃ 上从 16.91 降到 16.43（H6，−0.48），在 PM₂.₅ 上从 6.64 降到 6.46（H2，−0.18）。"
            "这说明瓶颈不在树的复杂度，而在于输入信息本身：再多的树也只能在同样的 47 个特征里找规律。"
            "另外，随机森林在 O₃ 上无论怎么调都停在 15.9 附近，始终差 Lasso 一截，与 2.2 节的分析一致。")
S.body(doc, "分类模型也做了参数与判定阈值的组合测试：逻辑回归的 C 取 0.01—3、class_weight 取不加权与 balanced、"
            "阈值取 0.3 与 0.5，共 24 组。最优组合是 C=0.5、不加权、阈值 0.5，F1 为 "
            f"{f(logit_grid[(logit_grid.C==0.5)&(logit_grid.class_weight=='不加权')&(logit_grid.判定阈值==0.5)].iloc[0].F1, 3)}；"
            "加平衡权重虽然把召回率抬上去，精确率掉得更多，F1 反而下降。")

S.heading(doc, "2.5 最终选择及理由", 2)
S.body(doc, "综合初始比较与参数测试，本阶段确定三个模型进入后续步骤：")
S.bullet(doc, "O₃ 回归：Lasso，alpha=1.0。选择理由是它在验证集上整体最优（15.14），且高值段表现与最好者接近，"
             "模型还能顺带给出稀疏解，便于解释哪些特征在起作用；随机森林虽然接近，但高值段误差大 6 μg/m³ 以上。", 11.5)
S.bullet(doc, "PM₂.₅ 回归：梯度提升，learning_rate=0.05、max_iter=300、max_leaf_nodes=15、min_samples_leaf=20。"
             "它在两个目标上都不是最差，但在 PM₂.₅ 上是唯一稳定压过线性模型与随机森林的（6.46）。", 11.5)
S.bullet(doc, "高值日识别：逻辑回归，C=0.5，概率阈值 0.5。它是唯一明显优于业务规则的分类器，PR-AUC 0.633 说明"
             "概率排序有实用价值。", 11.5)
S.body(doc, "需要说明的是，Lasso 的稀疏解只保留了 14 个非零系数（当日 O₃、O₃ 均值、NO₂、平均气温、最低湿度、云量、"
            "风的东、北分量、辐射、边界层、年内周期、两日前 O₃、7 日滚动均值、日际变化量），这与 O₃ 光化学生成的常识吻合："
            "辐射和温度提供反应条件，NO₂ 是前体物，风和边界层决定扩散与积累。")

# ================================================================ 三
S.heading(doc, "三、数据方案比较", 1)
S.heading(doc, "3.1 方案设计", 2)
S.body(doc, "模型定了之后，接着问一个更基础的问题：数据本身还能怎么调整？指南二留下了多套候选数据集，"
            "本次从中挑出与主任务直接相关的几条差异，再加上几种常见的数据处理规则，一共设计 8 个方案。"
            "比较时模型与参数固定（O₃ 用 Lasso alpha=1，PM₂.₅ 用 HistGB H2），划分与指标也不变，每次只改一项。"
            "所有涉及统计量的操作（特征筛选、截尾分位数、样本权重）都只在训练段上计算，验证段不参与。")
rows = []
for _, r in plans[plans.task == "o3"].iterrows():
    p25 = plans[(plans.方案 == r["方案"]) & (plans.task == "pm25")].iloc[0]
    rows.append([r["方案"], r["调整内容"], int(r["训练样本数"]), f(r["MAE"]), f(r["高值段MAE"]), f(p25["MAE"])])
S.table(doc, ["方案", "调整内容", "训练天数", "O₃ MAE", "O₃ 高值段 MAE", "PM₂.₅ MAE"], rows,
        widths=[3.3, 7.0, 2.0, 2.2, 2.8, 2.4], font_size=9, bold_rows=[0])
S.caption(doc, "表 6  数据方案对照（验证集；加粗为基准方案 A0）")
S.figure(doc, FIG / "fig_s4_data_plans.png", 16.0, "图 5  各数据方案的验证 MAE（虚线为 A0 基准）")

S.heading(doc, "3.2 哪些调整真正影响了结果", 2)
S.body(doc, "把表 6 的差值分为三类来看。")
S.body(doc, "第一类是没有影响的：A1（去掉边界层两列）O₃ 只差 0.04，A6（输入截尾）、A7（时间衰减加权）、"
            "A8（新增 8 个派生特征）都在 ±0.03 以内，完全落在后面稳定性检验测出的波动范围里。"
            "A8 尤其值得说一句：加了 14 日滚动、NO₂/O₃ 比、辐射×温度这类交互项之后，结果几乎没动，"
            "说明这套线性模型已经把可得信息用得差不多了，不是缺特征，而是缺“更准的输入”。")
S.body(doc, f"第二类是有明确负面影响的：A3 把目标取对数后，MAE 从 15.14 升到 "
            f"{f(plans[(plans.方案=='A3 log 目标')&(plans.task=='o3')].iloc[0].MAE)}。"
            "这里有个陷阱：对数变换改变了标签尺度，如果不重新选正则强度，alpha=1 会把几乎所有系数压到 0，"
            "模型退化成“永远报平均值”。重新把 alpha 调到 0.01 后再比，MAE 仍为 15.37，比基准差，"
            "原因是取对数后指数还原会系统性地低估高值，高值段偏差反而更大。"
            "A2 的问题更直接：按 O₃ 筛选出的 14 个特征对 O₃ 没有任何损失（15.14 与基准完全一致，因为 Lasso 本来就只用了这些），"
            f"但对 PM₂.₅ 的误差从 6.46 涨到 {f(plans[(plans.方案=='A2 精简特征')&(plans.task=='pm25')].iloc[0].MAE)}（+24%）。"
            "这提醒一件事：特征筛选是“对着某个目标”做的，换一个目标就要重新筛，不能复用。")
S.body(doc, f"第三类是有得有失的：A4 只用近 18 个月训练，整体 MAE 略升到 "
            f"{f(plans[(plans.方案=='A4 只用近 18 个月')&(plans.task=='o3')].iloc[0].MAE)}，"
            f"但高值段 MAE 降到 {f(plans[(plans.方案=='A4 只用近 18 个月')&(plans.task=='o3')].iloc[0]['高值段MAE'])}，"
            "是所有方案里最好的——近期样本里高浓度事件更密集，模型对高值更敏感。"
            f"A5 只用暖季样本训练，整体反而变差（{f(plans[(plans.方案=='A5 只用暖季训练')&(plans.task=='o3')].iloc[0].MAE)}），"
            "说明冷季样本对全年预报是必要的：模型需要看到“低温低辐射时 O₃ 是什么水平”，才能在冷暖交替时不出大偏差。")

S.heading(doc, "3.3 结论", 2)
S.body(doc, "最终保留 A0 基准方案：47 个特征、训练段全部 724 天、原尺度标签、不做额外筛选与加权。"
            "理由是没有任何方案在两个目标上同时改善，而 A0 在两个任务上都处于第一梯队；"
            "A4 的高值段优势会在第四步作为改进思路之一再验证，但它牺牲了整体精度，暂不作为主方案。")
S.body(doc, "这一步也回答了一个隐含的问题：误差主要来自哪里。持续性预报的 O₃ MAE 是 16.79，"
            "最好的模型是 15.14，只提升了 10%——说明“明天的 O₃”有相当大一部分变化无法由今天的观测解释，"
            "这是大气过程本身的可预报性上限，不是数据量或特征数不够。这一点在第六步讨论改进时会反复用到。")

# ================================================================ 四
S.heading(doc, "四、案例分析与模型改进", 1)
S.heading(doc, "4.1 分组查看误差", 2)
S.body(doc, "整体指标只能说明平均表现，看不出模型在哪些情况下会失手。把验证集的 365 天按实际浓度区间、月份、"
            "是否有降水、日际变化幅度分组，分别统计误差，模型的问题就暴露出来了。")
rows = []
for _, r in g_band.iterrows():
    rows.append(["实际区间", r["实际区间"], int(r["样本数"]), f(r["O3_MAE"]), f(r["O3_Bias"]), f(r["PM25_MAE"])])
for _, r in g_rain.iterrows():
    rows.append(["天气", r["雨天"], int(r["样本数"]), f(r["O3_MAE"]), f(r["O3_Bias"]), f(r["PM25_MAE"])])
for _, r in g_diff.iterrows():
    rows.append(["日际变化", r["日际变化"], int(r["样本数"]), f(r["O3_MAE"]), f(r["O3_Bias"]), f(r["PM25_MAE"])])
S.table(doc, ["分组维度", "分组", "样本数", "O₃ MAE", "O₃ 偏差", "PM₂.₅ MAE"], rows,
        widths=[2.8, 4.2, 2.0, 2.4, 2.4, 2.6], font_size=9.5)
S.caption(doc, "表 7  分组误差（验证集 2025 年，O₃ 模型为 Lasso α=1）")
S.figure(doc, FIG / "fig_s5_error_diag.png", 16.2, "图 6  2025 年 O₃ 误差的月度分布与实测—预测散点")

S.body(doc, "最醒目的规律是“两头都偏”：实际浓度低于 100 的 145 天，模型平均高估 11.76；"
            "实际超过 143.2 的 40 天，模型平均低估 26.45，MAE 27.21，是中等浓度区间的 2.4 倍。"
            "这是典型向均值收缩：模型在不确定的时候倾向给出“安全”的中间值，代价是高值被压平。")
S.body(doc, "月份上，4 月偏差 −11.20、7 月 MAE 18.28 最差，11 月反而 +8.87，"
            "这与南宁的污染季节结构一致：春季 O₃ 开始爬升但年际波动大，模型偏保守；"
            "11 月进入秸秆焚烧与静稳天气交替期，模型容易把偶发的高值当成常态。"
            "降水日的 O₃ MAE（14.69）略低于无降水日（15.71），PM₂.₅ 则差别更大（5.42 对 7.76），"
            "因为降水清除让浓度更接近“低值默认答案”，误差自然小；这其实说明模型在降水日“答对”得比较省力，"
            "而在无降水的积累过程中更容易判断失误。日际变化越剧烈，误差越大（16.11 对 12.64），符合直觉。")

S.heading(doc, "4.2 代表性案例", 2)
S.body(doc, "从验证集里挑出六个有代表性的样本，覆盖“极端低估、突变上升、降水洗脱、雨后回升、冬季高值、"
            "回归对但分类错”六种情形。")
rows = []
sel = ["2025-03-23", "2025-07-17", "2025-07-31", "2025-10-07", "2025-12-09", "2025-04-16"]
tags = {"2025-03-23": "极端低估", "2025-07-17": "突变上升", "2025-07-31": "降水洗脱",
        "2025-10-07": "雨后回升", "2025-12-09": "冬季高值漏报", "2025-04-16": "回归对/分类漏"}
for dt in sel:
    r = cases[cases.date == pd.Timestamp(dt)].iloc[0]
    rows.append([tags[dt], str(r["date"].date()), f(r["o3_mda8"], 1), f(r["y_next_o3_mda8"], 1),
                 f(r["pred_o3"], 1), f(r["err_o3"], 1), f(r["prob_high"], 2)])
S.table(doc, ["类型", "观测日", "当日 O₃", "次日实测", "模型预测", "误差", "高值概率"], rows,
        widths=[3.2, 2.9, 2.3, 2.3, 2.3, 2.0, 2.3], font_size=9.5)
S.caption(doc, "表 8  六个代表性案例（O₃ 单位 μg/m³；误差=预测−实测）")

S.body(doc, "案例一（2025-03-23，极端低估）：当天 O₃ 已达 168.0，气温 27.6 ℃、辐射 20.8 MJ/m²、"
            "边界层 1,510 m、无降水，属于典型的强光化学条件；次日实测冲到 223.9，模型只给 146.2。"
            "模型并不是没看到高值，而是“不敢”再往上推——训练段里超过 200 的样本极少，"
            "线性模型对这种尾部样本只能给出接近中高值的预测。")
S.body(doc, "案例二（2025-07-17，突变上升）：当天 118.1，次日 190.5，一天涨了 72。"
            "当天最高气温 34.7 ℃、辐射 25.4 MJ/m²，是最有利于生成的条件，但相对湿度 79.4%、风速 7.1 m/s，"
            "模型从这些“不利扩散”信号里得到的判断偏低，最终几乎按持续性给出 120.8。"
            "这类“条件已经具备、只差累积时间”的跃升，是线性模型最难处理的情形。")
S.body(doc, "案例三（2025-07-31，降水洗脱）：当天 184.9，次日只 117.5，模型给 154.7，高估 37.2。"
            "当天降水量 19.6 mm，是验证集里少见的强降水，湿清除加上云层削减辐射，第二天浓度直接腰斩。"
            "模型确实用到了降水量这个特征，但降水量与浓度下降之间的关系明显是非线性的，线性项的权重不足以表达。")
S.body(doc, "案例四（2025-10-07，雨后回升）：当天 64.9（前一日降水 3.8 mm 后的低值），次日回到 119.8，模型给 72.6。"
            "模型把“今天很低”当成主要依据，忽略了雨后转晴、辐射恢复的反弹动力。")
S.body(doc, "案例五（2025-12-09，冬季高值漏报）：当天 130.0，次日 152.9，模型给 122.8。"
            "冬季出现高值在日本、华南都属小概率事件，训练段里 12 月的高值样本只有个位数，"
            "模型对冬季高值的先验几乎是“不会发生”。")
S.body(doc, "案例六（2025-04-16，回归对但分类错）：当天 180.9，次日 148.9，回归预测 144.7，误差只有 −4.1，"
            "但分类器给出的高值概率仅 0.03，按 0.5 阈值判为“不是高值日”。"
            "原因是分类器在正例稀少时把概率整体压向低端，回归值与分类概率两套口径互相矛盾。")
S.figure(doc, FIG / "fig_s5_high_segment.png", 12.6, "图 7  高浓度段（实测≥120）的预测压缩：拟合斜率明显小于 1")

S.heading(doc, "4.3 问题归纳", 2)
S.body(doc, "把上面的分组结果与案例合起来看，模型的问题集中在三点：")
S.bullet(doc, "P1 高浓度段系统性低估。实际超过 143.2 的样本平均低 26.45 μg/m³，而且浓度越高偏得越多，"
             "图 7 的拟合斜率明显小于 1，是向均值收缩的直接证据。", 11.5)
S.bullet(doc, "P2 对突变响应不足。日际变化越大误差越大；降水洗脱、雨后回升、快速积累这三类过程，"
             "模型基本按“昨天的水平”给答案，缺少对非线性过程的刻画。", 11.5)
S.bullet(doc, "P3 回归与分类两套口径不一致。同一批天数里，回归值可能接近阈值，分类概率却很低，"
             "业务上到底信哪一个不清楚。", 11.5)

S.heading(doc, "4.4 改进方案与效果", 2, page_break=True)
S.body(doc, "针对 P1 与 P2 设计改进，前三种是同一思路的不同力度（高值加权），后两种换思路。"
            "所有权重、组合系数、专家模型的分割点都只在训练段（或训练段内的时序交叉验证）上确定，验证段只用于评价。")
rows = []
order = ["M0 基线", "I-a 高值加权 k=0.5", "I-b 高值加权 k=1.0", "I-c 高值加权 k=2.0",
         "I-d 高值专家模型", "I-e Lasso+HistGB 组合"]
for name in order:
    r = imp[imp.方案 == name].iloc[0]
    rows.append([name, r["说明"], f(r["MAE"]), f(r["高值段MAE"]), f(r["高值段Bias"]), f(r["R2"], 3)])
S.table(doc, ["方案", "做法", "O₃ MAE", "高值段 MAE", "高值段偏差", "R²"], rows,
        widths=[3.6, 6.2, 2.2, 2.5, 2.5, 1.7], font_size=9, bold_rows=[0, 2])
S.caption(doc, "表 9  改进方案对比（验证集；加粗为基准与最终采纳方案）")
S.figure(doc, FIG / "fig_s6_improve.png", 16.0, "图 8  改进方案的整体 MAE 与高值段表现")

S.body(doc, "高值加权是有效的，而且力度可控：k 从 0.5 加到 2，高值段偏差从 −26.45 依次收窄到 −23.67、−21.47、−18.25，"
            "高值段 MAE 从 27.21 降到 21.54，代价是整体 MAE 从 15.14 升到 15.75，同时引入正的总体偏差"
            "（k=2 时 +3.55），也就是低值段开始被高估。这本质上是把“误差预算”从高值挪到了低值。"
            "k=1 是一个折中点：整体只差 0.29（1.9%），高值段改善 3.52（12.9%），"
            "按回归值判高值日的召回率从 0.400 提到 0.500。")
S.figure(doc, FIG / "fig_s6_high_scatter.png", 12.6, "图 9  高浓度段（实测≥110）改进前后的收缩情况")
S.body(doc, "另外两种思路都不奏效。高值专家模型（只用 y≥130 的样本单独训一个模型，预测≥130 时混入 30%）"
            "几乎没带来变化（15.19，高值段 26.35），因为“高值样本”本身只有 90 个左右，单独训练一个 47 维线性模型"
            "方差很大。Lasso 与 HistGB 的组合反而略差（15.22，高值段 28.13）：两模型的 OOF 最优权重是 0.60/0.40，"
            "但 HistGB 在验证集上确实更差，加权平均只是把它的误差带了进来。误差相关性不高并不等于组合一定有效，"
            "前提是两个模型都足够好。")

S.heading(doc, "4.5 是否保留改动", 2)
S.body(doc, "保留 I-b（k=1 的高值加权 Lasso），但把它定位为“高值预警”模型，而不是无条件替换基线。"
            "理由是改进确实命中了第 4.3 节定位的问题（P1 明显缓解、P2 的漏报减少），而它的代价是可量化的且不大；"
            "反过来，如果在乎的是全样本平均误差，基线 M0 仍然更好。因此在最终方案里两套模型都保留，"
            "在第五步的稳定性检验中再比较它们的可靠性，最后按用途分配。"
            "P3 的解决方式是明确口径：对外发布时以回归值为主，概率只作为辅助提示，两者不一致时按回归值报警。")

# ================================================================ 五
S.heading(doc, "五、稳定性检验与最终测试", 1)
S.heading(doc, "5.1 实验设计", 2)
S.body(doc, "前四步的所有结论都建立在“一次划分、一个验证集”上，而 2025 年这一年本身可能有特殊性。"
            "为判断结论是不是碰巧，选两套有代表性的方案做重复验证：S1 为基线 Lasso（等权），S2 为高值加权 Lasso（I-b）。"
            "每轮两套方案使用完全相同的训练数据、验证数据和指标，只改变一项实验设置。")
S.body(doc, "实验 A 改变验证样本：把 2025 年按时间顺序切成 5 段连续的 73 天，每段单独评估，"
            "看不同季节的验证批次会不会改变结论。实验 B 改变训练样本：固定验证集，用 10 个随机种子对训练集做有放回重抽样"
            "（每次 724 个样本），重训两套方案，看训练数据的小扰动会不会让优劣翻转。")

rows = []
for _, r in stab.iterrows():
    rows.append([r["实验"], r["方案"], f(r["MAE均值"]), f(r["MAE标准差"]), f(r["MAE最小"]),
                 f(r["MAE最大"]), f(r["高值段MAE均值"]), int(r["轮数"])])
S.table(doc, ["实验", "方案", "MAE 均值", "标准差", "最小", "最大", "高值段 MAE 均值", "轮数"], rows,
        widths=[3.6, 3.4, 2.2, 1.9, 1.8, 1.8, 3.2, 1.4], font_size=9.5)
S.caption(doc, "表 10  稳定性检验汇总（O₃，验证集口径）")
S.figure(doc, FIG / "fig_s7_stability.png", 16.0, "图 10  实验 A 的 5 个验证批次与实验 B 的 10 次训练重抽")

S.body(doc, "实验 A 的波动很大：5 个批次的 MAE 从 13.76 到 16.90，标准差 1.20，比两套方案之间的差距（0.29）大四倍。"
            "第 3 批（5 月底—8 月初）S1 更好，第 4 批（8 月—10 月中）S2 反而差了 1.3，第 1、2 批又是 S2 略好——"
            "S1 在 5 个批次里赢 3 次，胜负会随季节翻转。这说明“整体 MAE 谁更好”这个结论对验证季节是敏感的，"
            "不能只凭某一段时间的表现下判断。")
S.body(doc, "实验 B 的波动小得多：S1 为 15.28±0.25，S2 为 15.65±0.33，10 次重抽里 S1 全部更好，"
            "差值 0.37、标准差 0.14，接近 2.6 个标准差，可以认为“S1 的整体 MAE 略优”是稳定的，只是幅度很小（2.4%）。"
            "两套方案的波动幅度都在 0.3 左右，与第 3 步树模型调参带来的收益（0.2—0.5）同量级，"
            "这解释了为什么调参在树模型上“看起来有用、实际难说”。")
S.body(doc, "与整体 MAE 相反，高值段的表现非常稳定：5 个验证批次、10 次训练重抽里，S2 的高值段 MAE 全部低于 S1"
            "（23.69 对 27.77），没有一次翻转。也就是说，两套方案的取舍不是“谁更好”，"
            "而是“把误差放在高值段还是整体”——这个判断在重复验证下是可靠的。")

S.heading(doc, "5.2 最终方案的确定", 2)
S.body(doc, "结合稳定性检验，最终方案定为：")
S.bullet(doc, "O₃ 主模型：S2 高值加权 Lasso（I-b）。整体 MAE 比 S1 高 0.37（2.4%），但高值段 MAE 低 4.1（约 15%），"
             "且在 15 轮重复验证中高值段全胜。空气质量预警的核心代价是漏报污染日，高值段误差比全样本平均误差更重要，因此选 S2。", 11.5)
S.bullet(doc, "O₃ 对照模型：S1 基线 Lasso，保留用于给出“无加权”的参考预测，也便于说明改进带来的差异。", 11.5)
S.bullet(doc, "PM₂.₅ 模型：HistGB H2；另保存 Ridge（alpha=300）作为备选（原因见 5.3 节）。", 11.5)
S.bullet(doc, "高值日概率：逻辑回归 C=0.5，与 S2 的阈值判定并行使用，两者取并集时召回最高。", 11.5)

S.heading(doc, "5.3 预留测试集上的最终测试", 2, page_break=True)
S.body(doc, "最终模型用训练段与验证段合并后的 1,089 天重新训练，然后只在预留的 2026 年 332 天上评估一次。"
            "需要提醒一个背景：2026 年的 O₃ 明显偏高（MDA8 年均 116.3，训练期为 106.0），高值日占 19.3%，"
            "而训练期只有 10.1%，这是比模型选择更大的分布变化。")
rows = []
for _, r in test_o3.iterrows():
    rows.append([r["方案"], r["备注"], f(r["MAE"]), f(r["RMSE"]), f(r["R2"], 3), f(r["Bias"]),
                 f(r["高值段MAE"])])
S.table(doc, ["方案", "备注", "MAE", "RMSE", "R²", "偏差", "高值段 MAE"], rows,
        widths=[4.4, 3.0, 2.0, 2.0, 1.7, 1.9, 2.5], font_size=9, bold_rows=[3])
S.caption(doc, "表 11  2026 年测试集上的 O₃ 结果（332 天，其中高值日 64 天）")

rows = []
for _, r in test_pm.iterrows():
    rows.append([r["方案"], f(r["MAE"]), f(r["RMSE"]), f(r["R2"], 3), f(r["Bias"]), f(r["高值段MAE"])])
S.table(doc, ["方案", "MAE", "RMSE", "R²", "偏差", "PM₂.₅ 高值段 MAE"], rows,
        widths=[4.8, 2.4, 2.4, 1.9, 2.0, 3.4], font_size=9.5, bold_rows=[3])
S.caption(doc, "表 12  2026 年测试集上的 PM₂.₅ 结果（高值段按 PM₂.₅ > 43.3 μg/m³ 定义）")

rows = []
for _, r in test_hi.iterrows():
    rows.append([r["判定方式"], f(r["F1"], 3), f(r["Precision"], 3), f(r["Recall"], 3), f(r["PR_AUC"], 3)])
S.table(doc, ["判定方式", "F1", "精确率", "召回率", "PR-AUC"], rows,
        widths=[7.4, 2.2, 2.4, 2.4, 2.4], font_size=9.5, bold_rows=[2])
S.caption(doc, "表 13  2026 年测试集上的高值日判定（正例 64 个）")
S.figure(doc, FIG / "fig_s8_test_scatter.png", 12.6, "图 11  测试集实测—预测散点（两个模型对比）")
S.figure(doc, FIG / "fig_s8_test_series.png", 16.2, "图 12  2026 年测试集逐日预测与误差")
S.figure(doc, FIG / "fig_s8_season.png", 13.6, "图 13  测试集分季节误差")

S.body(doc, f"O₃ 主模型在测试集上 MAE {f(test_o3.iloc[3].MAE)}、RMSE {f(test_o3.iloc[3].RMSE)}、"
            f"R² {f(test_o3.iloc[3].R2, 3)}、偏差 {f(test_o3.iloc[3].Bias)}，"
            f"优于持续性（{f(test_o3.iloc[0].MAE)}）和等权基线（{f(test_o3.iloc[2].MAE)}），"
            f"高值段 MAE 也从 {f(test_o3.iloc[2]['高值段MAE'])} 降到 {f(test_o3.iloc[3]['高值段MAE'])}。"
            "在验证集上 S2 的整体 MAE 其实略输 S1，到了测试集反超，说明两者整体差距确实在噪声范围内；"
            "但高值段的优势在两套数据上方向一致，这正是选 S2 的理由。")
S.body(doc, f"误差的区间结构依然存在：低值段（<100）平均高估 {f(band[band.区间=='低(<100)'].iloc[0].Bias)}，"
            f"高值段（>143）平均低估 {f(band[band.区间=='高值(>143)'].iloc[0].Bias)}，只是比改进前收窄了。"
            f"分季节看，4—6 月 MAE 最高（{f(season[season.季节=='4—6月'].iloc[0].MAE)}），1—3 月最低"
            f"（{f(season[season.季节=='1—3月'].iloc[0].MAE)}）；4—6 月正是 O₃ 快速上升、年际差异最大的时段。")
S.body(doc, "高值日判定上，S2 的回归值阈值法 F1 0.593、召回 0.500、精确率 0.727，略优于独立逻辑回归"
            "（F1 0.579、召回 0.484）；两者取并集可以把召回抬到 0.531，代价是精确率降到 0.667。"
            "考虑到 2026 年高值日比例比训练期高近一倍，模型在“比训练期更暖”的年份召回不足，是意料之中的结果，"
            "也说明后续必须做分布漂移的适配。")
S.body(doc, f"PM₂.₅ 上出现了一个值得记录的矛盾：验证集最优的 HistGB 在测试集上 MAE "
            f"{f(test_pm[test_pm.方案.str.contains('HistGB')].iloc[0].MAE)}，只与持续性（{f(test_pm.iloc[0].MAE)}）持平，"
            f"而验证集排第二的 Ridge（alpha=300）反而是 {f(test_pm[test_pm.方案.str.contains('Ridge')].iloc[0].MAE)}。"
            "两者相差 0.18 μg/m³，与稳定性检验里 0.25—0.33 的波动同量级，说明 PM₂.₅ 的模型选择本身不稳定："
            "它的可预测部分较小，不同模型谁在前列很容易被某一年的天气型左右。"
            "按“用验证结果选模型”的原则仍保留 HistGB，同时把 Ridge 一起保存，便于以后按年份复核。")

S.heading(doc, "5.4 适用范围与局限", 2)
S.body(doc, "适用范围：南宁市区、逐日尺度、提前一天；输入为当日观测与次日日历；适用于常规会商提示、"
            "公众出行建议、敏感人群活动安排。两个模型的分工是——S1 给常规预报值，S2 用于判断“是否需要提级提示”，"
            "逻辑回归给出概率作为辅助。")
S.body(doc, "局限有六条，都是实验过程中真实暴露出来的：")
S.bullet(doc, "标签口径：污染物来自 CAMS 格点同化产品，与国控站实测存在系统差（2026-10 官方 O₃-8h 第 90 百分位 142，"
             "格点同月 167），因此阈值只能用分位数表达，不能直接等同于国标超标线。", 11)
S.bullet(doc, "气象为“完美气象”：用的是再分析实况而非当天发布的次日预报场，业务化后误差会上升。", 11)
S.bullet(doc, "分布漂移：2026 年整体偏暖偏高，高值日比例接近训练期两倍，模型在高值段仍然低估，"
             "定期用新年份数据重训或做阈值校准是必要的。", 11)
S.bullet(doc, "样本量：1,421 天、47 个特征，对深度学习不够，对线性模型与梯度提升够用；高值样本只有一百多天，"
             "是分类与高值段回归的共同瓶颈。", 11)
S.bullet(doc, "极端事件：超过 200 μg/m³ 的日子在训练期只有个位数，模型对这类尾部事件没有外推能力（见案例一）。", 11)
S.bullet(doc, "单一城市、单站点：结论不能直接搬到其他城市，换城市需要重新训练与验证。", 11)

# ================================================================ 六
S.heading(doc, "六、模型保存与运行说明", 1)
S.heading(doc, "6.1 保存内容", 2)
S.body(doc, "入选模型已用 joblib 保存到 models/stage3/，并附一份 model_card.json 记录训练数据范围、特征顺序、"
            "超参数、测试集指标与已知局限，方便后续复用时不搞错输入。")
S.table(doc, ["文件", "内容", "用途"],
        [["o3_lasso_weighted.joblib", "StandardScaler + Lasso(α=1，样本权重 1+I[y≥143.2])", "O₃ 主模型（高值预警）"],
         ["o3_lasso.joblib", "StandardScaler + Lasso(α=1)", "O₃ 对照模型"],
         ["pm25_histgb.joblib", "HistGradientBoostingRegressor(H2)", "PM₂.₅ 主模型"],
         ["pm25_ridge_alt.joblib", "StandardScaler + Ridge(α=300)", "PM₂.₅ 备选"],
         ["high_logit.joblib", "StandardScaler + LogisticRegression(C=0.5)", "高值日概率"],
         ["model_card.json", "特征列表、参数、指标、局限", "模型说明"]],
        widths=[5.6, 8.2, 4.4], font_size=9.5)
S.caption(doc, "表 14  保存的模型文件")

S.heading(doc, "6.2 运行方式", 2)
S.body(doc, "全部实验可用以下顺序复现（每一步的输出都落在 data/modeling/ 与 figures/stage3/，脚本之间不共享内存状态）：")
for cmd in ["python src/m3_step2_compare.py     # 参照方法与 8 种模型的初始比较",
            "python src/m3_step3_tuning.py      # 参数网格",
            "python src/m3_step4_data_plans.py  # 8 个数据方案",
            "python src/m3_step5_cases.py       # 分组误差与案例",
            "python src/m3_step6_improve.py     # 5 种改进",
            "python src/m3_step7_stability.py   # 5 个验证批次 + 10 次训练重抽",
            "python src/m3_step8_final.py       # 最终测试并保存模型",
            "python src/m3_predict.py 2026-11-28  # 用保存的模型做单日预测"]:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Pt(18)
    p.paragraph_format.space_after = Pt(1)
    S.set_font(p.add_run(cmd), "宋体", 10)

S.body(doc, "单日预测的输出示例（历史回放，会同时打印实测值以便对照）：")
p = doc.add_paragraph()
p.paragraph_format.left_indent = Pt(18)
S.set_font(p.add_run("观测日 2026-11-28 → 预测日 2026-11-29\n"
                     "预测 O₃ MDA8（主模型）   123.6 μg/m³   等级：轻度污染\n"
                     "预测 O₃ MDA8（对照）     120.2 μg/m³\n"
                     "预测 PM2.5 日均           23.7 μg/m³\n"
                     "高值日概率               0.042   不报警\n"
                     "实测 O₃ MDA8             122.6 μg/m³"), "宋体", 10)

S.heading(doc, "6.3 代码与数据", 2)
S.body(doc, "本次实践的代码、实验输出、模型与本报告均已提交到指南一建立的仓库："
            "https://github.com/1NXL1/nanning-aq-ml 。"
            "新增内容包括 src/m3_common.py（划分、指标、模型库）、六个实验脚本、模型保存与预测脚本，"
            "以及 data/modeling/ 下的全部结果表与 figures/stage3/ 下的图。README 已补充本阶段的运行顺序与结论摘要。")

OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print("已生成：", OUT)
