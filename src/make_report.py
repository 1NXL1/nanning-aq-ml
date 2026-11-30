"""生成开题报告 DOCX（含图表与真实采集数据）。"""
import sys
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.oxml import parse_xml
from docx.shared import Cm, Pt, RGBColor

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import config as C

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report" / "开题报告_南宁空气质量次日预测.docx"


def set_font(run, name="宋体", size=12, bold=False, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    latin = "Times New Roman" if name == "宋体" else "Arial"
    run._element.rPr.rFonts.set(qn("w:ascii"), latin)
    run._element.rPr.rFonts.set(qn("w:hAnsi"), latin)
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    if color:
        run.font.color.rgb = RGBColor(*color)


def body(doc, text, indent=True, size=12, space_after=6, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.space_after = Pt(space_after)
    if indent:
        pf.first_line_indent = Pt(size * 2)
    run = p.add_run(text)
    set_font(run, "宋体", size)
    return p


def heading(doc, text, level=1):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(12 if level == 1 else 8)
    pf.space_after = Pt(6)
    pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
    run = p.add_run(text)
    set_font(run, "黑体", 16 if level == 1 else 13, bold=True)
    if level == 1:
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    return p


def bullet(doc, text, size=12):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Pt(24)
    pf.first_line_indent = Pt(-12)
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.space_after = Pt(3)
    run = p.add_run("· " + text)
    set_font(run, "宋体", size)


def table(doc, header, rows, widths=None, font_size=10, bold_rows=None):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(p.add_run(h), "黑体", font_size, bold=True)
    # 表头跨页重复
    trPr = t.rows[0]._tr.get_or_add_trPr()
    trPr.append(parse_xml(r'<w:tblHeader xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>'))
    bold_rows = bold_rows or []
    for idx, r in enumerate(rows):
        row = t.add_row()
        trPr = row._tr.get_or_add_trPr()
        trPr.append(parse_xml(r'<w:cantSplit xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>'))
        cells = row.cells
        for i, v in enumerate(r):
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i else WD_ALIGN_PARAGRAPH.LEFT
            set_font(p.add_run(str(v)), "宋体", font_size, bold=(idx in bold_rows))
    if widths:
        t.autofit = False
        t.allow_autofit = False
        for i, w in enumerate(widths):
            t.columns[i].width = Cm(w)
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    return t


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    set_font(p.add_run(text), "宋体", 10.5)


def figure(doc, path, width_cm, cap):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    caption(doc, cap)


doc = Document()
sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
sec.left_margin = sec.right_margin = Cm(2.6)
sec.top_margin, sec.bottom_margin = Cm(2.4), Cm(2.4)

# ===== 标题 =====
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(6)
set_font(p.add_run("《机器学习项目实战》开题报告"), "黑体", 20, bold=True)

p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(2)
set_font(p.add_run("南宁市 O₃ 与 PM₂.₅ 次日预测及高值日识别"), "黑体", 15, bold=True)

p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(14)
set_font(p.add_run("——基于四个公开数据源的机器学习方案"), "楷体", 12)

info = doc.add_table(rows=1, cols=4)
info.alignment = WD_TABLE_ALIGNMENT.CENTER
vals = [("姓名", "农雪莲"), ("学号", "2415070146"), ("专业", "计算机科学与技术"), ("日期", "2026-11-30")]
for i, (k, v) in enumerate(vals):
    c = info.rows[0].cells[i]
    c.text = ""
    set_font(c.paragraphs[0].add_run(f"{k}：{v}"), "宋体", 10.5)
    c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
info.style = "Table Grid"

# ===== 一、候选问题与选题理由 =====
heading(doc, "一、候选问题与选题理由", 1)
heading(doc, "1.1 候选问题一（最终选题）：城市臭氧污染的次日预测与高值日识别", 2)
body(doc, "要解决的问题：南宁市臭氧（O₃）污染集中在 3—10 月，日最大 8 小时平均（MDA8）在高温、强辐射、低云量、边界层抬升的日子里快速升高，而现有官方中长期预测只给半月趋势，缺少逐日的定量预报。本题目希望用公开数据回答两个问题：明天 O₃ 和 PM2.5 大概是多少；明天是否属于高 O₃ 潜势日，需要提前提示敏感人群减少户外运动。")
body(doc, "为什么值得做：空气质量预警属于典型的公共服务决策支持，结果可以直接用于环保部门的会商提示和公众出行建议；南宁地处华南，O₃ 生成受太阳辐射与边界层结构影响明显，用机器学习刻画这种非线性关系有明确的现实需求。")
body(doc, "初步数据情况：已跑通 Open-Meteo 气象与空气质量两个公开 API，2023-01-01 至 2026-11-29 各取到 34,296 条逐小时记录，无缺行；节假日接口取到 2023—2026 年共 145 条；南宁市生态环境局官网可正常抓取，已解析市级环境质量月报 50 篇（2022-09 至 2026-10）与半月趋势预测 139 篇。数据量与可获取性均满足建模需要。")

heading(doc, "1.2 候选问题二：南宁市餐饮门店的空间热度与选址评估", 2)
body(doc, "要解决的问题：用 POI 的空间集聚特征（路网密度、公交站点、居住与商业用地、学校与商场距离）解释并预测各格网的餐饮门店数量，为小店选址提供参考。")
body(doc, "为什么值得做：选题贴近本地生活服务，结果可视化后容易讲清楚。初步数据情况：OpenStreetMap Overpass 接口可以稳定取到南宁市餐饮、公交、路网与土地利用数据，但真正决定“热度”的评分、客流、外卖单量都不在开放数据里；若用 POI 密度自造标签，等于用特征解释特征，模型的解释力会被质疑。综合评价：数据可得但标签不可得，可行性中等偏低，故未选。")

heading(doc, "1.3 候选问题三：南宁 IT 岗位薪资预测", 2)
body(doc, "要解决的问题：以岗位名称、学历、经验、公司规模、区域等字段预测月薪区间，回答“在南宁做开发大概能拿多少”。初步数据情况：广西人才网首页可访问（HTTP 200），但实测职位检索路径返回 404，职位列表与薪资字段由前端异步加载，需要会话与验证码，短期内难以稳定、合规地批量采集；缺少可靠标签，题目无法落地。综合评价：价值高但数据不可行，故排除。")

heading(doc, "1.4 选定题目与理由", 2)
body(doc, "正式题目定为《南宁市 O₃ 与 PM₂.₅ 次日预测及高值日识别》。理由有三点：一是重要，空气质量的次日预报直接服务于公众健康提示与环保会商；二是具有挑战性，四个来源的时间粒度、时区、口径都不一致，官方月报的统计口径在 2025 与 2026 年之间还发生过变化，且高值日样本只占 4.8%，类别极不均衡，必须通过设计对照实验来判断模型是否真的有用；三是可学，能完整练到 API 采集、网页解析、时间序列切分、特征工程、模型比较与误差分析这一整条链路。")

# ===== 二、数据来源与采集结果 =====
heading(doc, "二、数据来源与采集结果", 1)
body(doc, "项目共使用 4 个相互独立的数据源，主数据全部由自写脚本从公开 API 与允许采集的政府网页获取，未使用现成下载数据集。采集脚本、原始数据与运行说明见代码仓库。")

table(doc,
      ["编号", "数据源与入口", "采集方式", "采集范围与数量", "用途"],
      [["S1", "Open-Meteo 气象再分析\narchive-api.open-meteo.com", "HTTP API\n(JSON)", "2023-01-01—2026-11-29\n逐小时 34,296 行 × 10 项", "气温、湿度、风、降水、辐射、边界层高度"],
       ["S2", "Open-Meteo 空气质量\nair-quality-api.open-meteo.com", "HTTP API\n(JSON)", "同时段逐小时 34,296 行 × 7 项", "PM2.5、PM10、O₃、NO₂、SO₂、CO，构造标签"],
       ["S3", "南宁市生态环境局\nsthjj.nanning.gov.cn", "网页抓取\n(翻页+正则解析)", "月报 50 篇（2022-09—2026-10）\n趋势预测 139 篇", "官方口径核验、事件与外部基准"],
       ["S4", "timor.tech 节假日 API", "HTTP API\n(JSON)", "2023—2026 年共 145 条", "节假日、调休、补班日历"]],
      widths=[1.0, 4.9, 2.6, 4.1, 2.9], font_size=8.5)

body(doc, "把 S1、S2 按小时对齐后聚合到日尺度，再与 S4 的日历、S3 的月度口径合并，得到 2023-01-01 至 2026-11-29 共 1,429 天的建模表。其中 O₃ 用日最大 8 小时滑动平均（MDA8）表示，PM2.5 用日均值表示。")

heading(doc, "2.1 采集过程中遇到的真实问题", 2)
bullet(doc, "官网“污染天气预警”栏目是前端动态加载，列表页 HTML 中拿不到条目链接，本次未采集到预警通知，改用月报中的“轻度污染天数”作为事件信息；这属于可接受的降级，不影响主任务。", 11)
bullet(doc, "节假日接口对高频请求会限流，脚本加入了 3 次重试与 0.5 秒间隔后才稳定取全 4 年数据；同时发现接口的 wage 字段含义与直觉相反（1 为补班、2 为调休、3 为法定节假日），按原理解析会把“初四”误标成“补班”，已在代码中修正。", 11)
bullet(doc, "气象数据的边界层高度缺失 12.7%（再分析产品在部分时次不输出该变量），其余要素完整；建模时树模型可直接处理缺失，线性模型先用中位数填补。", 11)
bullet(doc, "官方月报的统计口径在年份之间发生变化：2025 年及以前报“O₃ 平均浓度”“CO 平均浓度”，2026 年起改报“O₃ 日最大 8 小时第 90 百分位”“CO 日均值第 95 百分位”。代码对两套口径分别建列，避免把不同统计量混在一列。", 11)

heading(doc, "2.2 数据核验：格点产品与官方公报是否一致", 2)
body(doc, "以官方月报为参照，把 S2 的月均 PM2.5 与月报值逐月对照：46 个月可比，平均绝对误差 3.9 μg/m³，平均偏差 −1.2 μg/m³，相关系数 0.89，说明格点产品在月尺度上能反映本地污染水平。但高值端偏差明显：官方公布的 2026 年 10 月 O₃ 日最大 8 小时第 90 百分位为 142 μg/m³，格点同月第 90 百分位为 167 μg/m³，偏高约 25 μg/m³。")
body(doc, "这一发现直接改变了标签设计：若直接用国标 160 μg/m³ 判“超标”，格点数据会把大量“良”日误判为污染日（按此口径 2026 年有 25 天“超标”，而官方月报全年仅 1 天污染）。因此本项目把分类任务改述为“高 O₃ 潜势日识别”，阈值取训练集次日 MDA8 的 90 分位（144.6 μg/m³），并在报告中明确标注这一口径差异，后续接入国控站逐日数据后再做真正的超标预警。")

figure(doc, ROOT / "figures" / "fig_timeseries.png", 16, "图 1  南宁市逐日 O₃（MDA8）与 PM2.5 浓度，灰色区域为测试集（2026 年）")

# ===== 三、数据如何支撑任务 =====
heading(doc, "三、数据如何支撑任务", 1)
heading(doc, "3.1 一条实际采集的样本", 2)
body(doc, "取 2025-03-24 这一条记录（当天 O₃ 为全样本最高值），它代表“南宁城区一个典型的春季高温、强辐射、静稳天气日”：")

table(doc,
      ["字段", "取值", "来源", "在模型中的角色"],
      [["O₃ MDA8", "223.9 μg/m³", "S2 逐小时 O₃ 聚合", "当天状态（滞后特征）"],
       ["PM2.5 日均", "44.9 μg/m³", "S2", "当天状态（滞后特征）"],
       ["最高气温 / 最低气温", "30.4 ℃ / 16.0 ℃", "S1", "光化学反应速率的气温条件"],
       ["平均相对湿度", "68.6 %", "S1", "湿度对 O₃ 生成与沉降的影响"],
       ["平均风速 / 风向分量", "6.3 km/h；u=−1.40，v=5.41", "S1（由风速风向分解）", "扩散条件，南风分量为主"],
       ["日总太阳辐射", "21.3 MJ/m²", "S1 逐小时辐射累加", "光化学反应的能量输入"],
       ["边界层高度最大值", "1,370 m", "S1", "垂直扩散容量"],
       ["平均云量", "0.29", "S1", "云对辐射的削弱"],
       ["是否放假 / 星期", "否 / 星期一", "S4 + 日期", "排放活动的日历代理"],
       ["次日 O₃ MDA8（标签）", "174.4 μg/m³", "S2", "预测目标"]],
      widths=[3.6, 4.6, 3.6, 3.4], font_size=9)
caption(doc, "表 2  单条样本的字段构成与用途（数值来自 data/processed/daily_dataset.csv）")

body(doc, "这条样本说明：模型输入是“今天已经观测到的气象与污染物状态”，输出是“明天的 O₃ 浓度或是否属于高值日”。需要注意，正式业务中明天的气象只能用预报值，本项目用再分析值相当于“完美气象”设定，这是当前方案最主要的简化，已在局限中说明。")

heading(doc, "3.2 不同来源如何配合", 2)
body(doc, "S2 提供标签与污染物滞后信息，是“被解释的对象”；S1 提供驱动 O₃ 生成与扩散的气象条件，是“解释变量”；S4 把“周末、法定假日、调休补班”编码进特征，用来刻画人为排放的周内节律；S3 不进入训练，只做两件事——用官方月报检验格点产品的系统偏差，用官方半月趋势预测作为后续模型的外部对照。四个来源在“日期”这一主键上对齐，S3 只到月，因此按“年-月”合并，不参与逐日训练。")

figure(doc, ROOT / "figures" / "fig_corr.png", 11.5, "图 2  主要变量与 O₃、PM2.5 的相关系数（全样本）")

# ===== 四、机器学习实施方案 =====
heading(doc, "四、机器学习实施方案", 1)
heading(doc, "4.1 数据探索", 2)
body(doc, "先看分布与季节规律。全样本 O₃ MDA8 均值 108.3、标准差 29.0、最大 223.9 μg/m³；PM2.5 日均均值 23.8、最大 114.0 μg/m³。按国标 160 μg/m³ 计，O₃ 高值日 69 天，占 4.8%，且集中在 3—5 月与 7—10 月（8 月 12 天、7 月与 9 月各 11 天）；PM2.5 日均超过 75 μg/m³ 的只有 7 天，冬季偏高、夏季很低。这说明两个目标的难点不同：O₃ 是“少数高值日”的极不均衡问题，PM2.5 是“低浓度、强持续”的序列预测问题。")
body(doc, "相关性上，与 O₃ 同向最强的是日总太阳辐射（0.61）、边界层高度最大值（0.55）和最高气温（0.46），反向最强的是平均云量（−0.51），符合光化学生成与垂直扩散的物理机制；PM2.5 与风速、降水的关系更弱，说明本地 PM2.5 更多受区域传输与前期积累影响，单靠本地气象难以解释。")

heading(doc, "4.2 数据整理与整合", 2)
bullet(doc, "小时到日：O₃ 先做 8 小时滑动平均再取日最大（MDA8），要求窗口内 8 个时次齐全，避免残缺窗口把峰值抬高；PM2.5、PM10、NO₂ 取日均；CO 取日最大 8 小时均值。", 11)
bullet(doc, "时区统一：所有接口显式传 timezone=Asia/Shanghai，避免 UTC 与本地时错位导致“日界”偏移 8 小时。", 11)
bullet(doc, "缺失处理：边界层高度缺失 12.7%，树模型直接使用缺失；线性模型以训练集中位数填补，且填补参数只从训练集估计。", 11)
bullet(doc, "口径统一：官方月报的 O₃、CO 两套统计量分列存放；S3 按“年-月”与日表左连接，只在核验与分析中使用，不进入特征矩阵。", 11)
bullet(doc, "防泄漏：所有滞后与滚动统计都用 shift(1) 之后的数据；日历特征前移一天（明天的日历今天已知），气象与污染物只用当天及以前的值。", 11)

heading(doc, "4.3 特征构建", 2)
table(doc,
      ["特征组", "具体字段（共 52 维）", "构造方式", "预期作用"],
      [["气象", "最高/最低/平均气温、平均与最小湿度、露点、降水量、气压、云量、平均风速、风场 u/v 分量、日总太阳辐射、边界层高度最大值", "小时值聚合到日；风向分解为 u=−s·sinθ、v=−s·cosθ", "刻画光化学生成（辐射、气温）与扩散（风速、边界层）"],
       ["污染物状态", "当日 O3 的 MDA8 与均值、PM2.5、PM10、NO2、SO2、CO 最大 8 小时、AQI 最大值", "S2 日聚合", "提供当天污染水平与化学背景"],
       ["滞后与趋势", "三个目标各自的 lag1—lag3、近 3 天与近 7 天滚动均值、O3 一阶差分", "先 shift(1) 再滚动", "利用强持续性，避免使用未来信息"],
       ["日历", "星期、月份、年周期 sin/cos、周末、放假、补班、距节假日天数", "S4 合并 + 周期编码", "刻画排放的周内与节假日节律"]],
      widths=[2.2, 7.4, 3.4, 3.0], font_size=8.5)
heading(doc, "4.4 模型选择与比较", 2)
body(doc, "参照系选两个最简单的做法：持续性（明天等于今天）和气候态（训练集同月均值）。前者代表“不做模型”的底线，后者代表“只知道季节”的底线。若模型打不过持续性，就说明特征没有提供新信息。")
body(doc, "候选模型选三类：Ridge 回归作为线性模型，用来检验“气象—污染关系近似线性”的假设，系数可解释、方差小；随机森林用于捕捉阈值型非线性（如辐射超过某值后 O₃ 陡升）并给出特征重要性；HistGradientBoosting 对缺失值鲁棒、适合表格数据，作为集成模型的代表。分类任务另加带平衡权重的逻辑回归，用于对比“线性概率模型”和“树模型”在高值日识别上的差异。")
body(doc, "不选深度模型的理由：样本只有 1,429 天，且特征以表格型气象要素为主，LSTM/Transformer 在这个样本量下极易过拟合，也无法解释；把它留作后续扩充数据后的对照。")

heading(doc, "4.5 结果评估", 2)
body(doc, "划分方式为严格时间切分：2023-01-01 至 2025-12-31 训练（908 天），2026-01-01 至 2026-11-29 测试（332 天），不打乱、不交叉，模拟“用历史预测未来”。回归用 MAE、RMSE、R² 与偏差；分类用 Precision、Recall、F1 与 PR-AUC（正例仅占 18.4%，PR-AUC 比 ROC-AUC 更合适）。")

table(doc,
      ["目标", "模型", "MAE", "RMSE", "R²", "偏差"],
      [["次日 O₃ MDA8", "持续性（今天=明天）", "16.80", "20.93", "0.474", "−0.08"],
       ["次日 O₃ MDA8", "气候态（同月均值）", "22.61", "28.33", "0.035", "−8.04"],
       ["次日 O₃ MDA8", "Ridge 回归", "14.98", "18.64", "0.583", "−0.77"],
       ["次日 O₃ MDA8", "随机森林", "15.53", "19.42", "0.547", "−3.45"],
       ["次日 O₃ MDA8", "梯度提升（HistGB）", "15.95", "20.12", "0.514", "−3.48"],
       ["次日 PM2.5", "持续性", "5.46", "7.50", "0.568", "0.01"],
       ["次日 PM2.5", "Ridge 回归", "5.12", "6.56", "0.669", "1.08"],
       ["次日 PM2.5", "随机森林", "5.38", "6.79", "0.646", "1.05"]],
      widths=[3.6, 4.0, 2.0, 2.2, 1.8, 2.0], font_size=9, bold_rows=[2, 6])
caption(doc, "表 3  测试集（2026 年，332 天）回归结果；加粗为各目标最优模型")

body(doc, "结果有两个值得注意的现象。第一，Ridge 反而最好：O₃ 的 MAE 比持续性低 10.8%（16.80→14.98），R² 从 0.474 提到 0.583；PM2.5 的 MAE 低 6.3%，R² 从 0.568 提到 0.669。树模型的偏差明显偏负（−3.4 左右），说明它在高值段被压制、把峰值拉平了，这与样本中高值日稀少直接相关。第二，气候态几乎无效（R² 0.035），说明“只知道季节”远不够，逐日气象与污染物状态才是主要信息源。")
body(doc, "分类任务上，以训练集 90 分位 144.6 μg/m³ 为阈值，测试集正例 61 天（18.4%）。逻辑回归的 F1 为 0.582、PR-AUC 0.655、召回 0.754，优于持续性规则的 F1 0.525；HistGB 精度更高（0.583）但召回只有 0.459。若业务更怕漏报，逻辑回归更合适；若更怕误报，则用 HistGB 并把阈值降到 0.3（F1 0.560、召回 0.574）。")

figure(doc, ROOT / "figures" / "fig_pred_y_next_o3_mda8.png", 9.8, "图 3  O₃ 次日预测：Ridge 与持续性基线在测试集上的预测—观测对比")
figure(doc, ROOT / "figures" / "fig_importance.png", 9.8, "图 4  随机森林特征重要性（前 15）")

heading(doc, "4.6 与官方半月趋势预测的对照", 2)
body(doc, "2.2 节提到的 139 篇官方半月趋势预测此前只用于核验，这一节把它们的逐日信息真正用起来。这些文章的正文是“15 天逐日等级表”图片，本文用 OCR 按坐标把日期与等级配对，解析出 1,654 条“日期—官方等级”记录（2021-02-01 至 2026-11-30），其中 1,099 天能与本地实测 AQI 对齐，2026 年测试期有 241 天可三方对照。")
body(doc, "对照口径需要说明：官方给的是区间（如“优-良”“良-轻度污染”），本文统一取较差的一档；若改取较好的一档，完全命中率反而降到 47.5%、污染日一例未中——这说明官方表述整体偏乐观，1,099 天里只有 34 天提到“轻度污染”及以上，而实测有 59 个污染日。模型与官方都用同一套实测等级作为裁判。")

table(doc,
      ["预测来源", "对照天数", "等级完全命中率", "相邻档命中率", "污染日召回", "污染日精度", "污染日 F1"],
      [["官方半月预测（全期）", "1,099", "0.561", "0.986", "0.119", "0.206", "0.151"],
       ["官方半月预测（2026）", "241", "0.631", "0.983", "0.250", "0.385", "0.303"],
       ["本模型（2026，共同日期）", "240", "0.742", "1.000", "0.350", "0.636", "0.452"],
       ["本模型（2026，全部）", "332", "0.738", "1.000", "0.280", "0.636", "0.389"]],
      widths=[4.2, 2.0, 2.6, 2.4, 2.2, 2.2, 2.2], font_size=8.5, bold_rows=[2, 3])
caption(doc, "表 5  官方半月趋势预测与模型的等级判别对比（污染日指轻度污染及以上）")

figure(doc, ROOT / "figures" / "fig_grade_compare.png", 14.5, "图 5  2026 年测试期实测、官方预测与模型预测的等级分布（三方占比接近时说明判别更贴合）")

body(doc, "结论要谨慎地下。在同一批 240 天里，模型的完全命中率 0.742 高于官方的 0.631，污染日 F1 0.452 也高于 0.303；若不做任何模型、一律报“良”，命中率是 0.62，模型确实带来了增量信息。但不能据此宣称“模型强于官方”：官方是提前半个月发布的区间预报，天然留了余量，且不掌握当天实测浓度；模型用的是当天观测，信息条件更好。更合理的解读是两者互补——官方半月预测擅长给“这一段大致什么等级”的趋势判断，模型擅长逐日精细化与高值日提示。图 5 也显示官方把大量“优”压成了“良”，这是区间取保守档的直接结果，而非官方判断失误。")
body(doc, "这一步同时验证了数据链路：从官网抓图、OCR、日期配对到与实测 AQI 对齐，全部可在仓库里用脚本复现，也为后续“把官方预测作为一个特征或先验”留出了接口。")

heading(doc, "4.7 可交付软件与下一步", 2)
body(doc, "可交付软件已经落地，不再只是计划。仓库提供两个入口，共用同一套特征组装与模型文件：")
bullet(doc, "命令行：python src/predict.py 2026-11-28，输出下一日的 O₃、PM2.5、AQI 等级与高值日概率。实测运行结果——观测日 2026-11-28 → 预测日 2026-11-29：O₃ 111.9 μg/m³（实测 122.6）、PM2.5 20.2 μg/m³（实测 23.0）、AQI 60（良）、高值日概率 0.051。", 11)
bullet(doc, "网页：python src/app.py 启动后打开 http://127.0.0.1:8000，单页表单选择日期，返回三张结果卡（O₃、PM2.5、AQI 等级）与高值日概率，并给出实测值供核对。", 11)
bullet(doc, "两个入口都读取 models/ 下的三个模型文件（Ridge O₃、Ridge PM2.5、高值日逻辑回归），特征组装逻辑与训练脚本完全一致，避免“训练一套、推理另一套”。", 11)
body(doc, "当前 demo 是历史回放模式：用数据集中该观测日及以前的特征做预测，便于离线演示与复核；接入实时数据只需替换特征来源（把再分析气象换成当天预报场、把格点浓度换成国控站实测），推理与展示层无需改动。按优先级，下一步做四件事：")
bullet(doc, "接入国控站逐日数据，替换格点标签，解决口径偏差（最高优先级）；", 11)
bullet(doc, "把再分析气象换成当天可得的预报场，做真正的业务化评估；", 11)
bullet(doc, "补充区域传输与排放信息（周边城市 O₃、卫星火点、节假日出行强度），提升高值日召回；", 11)
bullet(doc, "用滚动窗口重训与阈值调优，把分类从“离线比较”推进到“逐日预警”。", 11)

# ===== 五、材料提交 =====
heading(doc, "五、材料提交", 1)
body(doc, "项目代码已用 Git 管理并托管于 GitHub，包含 5 个采集脚本、数据整合、EDA、模型比较脚本、原始与处理后的数据、图表以及 README（运行说明）。")
body(doc, "代码仓库：https://github.com/1NXL1/nanning-aq-ml", indent=False)
body(doc, "运行方式：安装 requirements.txt 后，按下列顺序执行脚本即可复现全部数字与图表。")
bullet(doc, "数据采集：collect_weather.py、collect_air_quality.py、collect_holidays.py、collect_official.py；官方预测逐日解析 collect_forecast_daily.py 需 OCR 服务，可选。", 11)
bullet(doc, "构建与评估：build_dataset.py、aqi.py、eda.py、train_eval.py、compare_official.py。", 11)
bullet(doc, "预测 demo：predict.py（命令行）、app.py（网页）。", 11)

doc.save(OUT)
print("saved:", OUT)
