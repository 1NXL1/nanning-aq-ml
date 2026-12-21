"""生成指南二数据集报告（DOCX）。

读取 data/audit、data/final 下的统计结果，按“数据质量与整合、探索性数据分析、
候选方案比较、最终数据集说明”四部分组织，图表与表格均由真实结果生成。
"""
import json
import sys
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.opc.constants import RELATIONSHIP_TYPE as RT

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common"))
import config as C

AUD = pd.read_csv(C.AUDIT / "candidate_comparison.csv")
OFF = pd.read_csv(C.AUDIT / "monthly_compare.csv")
EDA = pd.read_csv(C.AUDIT / "eda_findings.csv")
DICT = pd.read_csv(C.FINAL / "data_dictionary.csv")
SPLIT = pd.read_csv(C.FINAL / "split_records.csv")
VER = json.loads((C.FINAL / "verification.json").read_text(encoding="utf-8"))
TH = json.loads((C.AUDIT / "candidate_meta.json").read_text(encoding="utf-8"))

REPORT = C.ROOT / "report" / "数据集报告_南宁空气质量次日预测.docx"
FIG = C.FIGURES / "stage2"

doc = Document()

# ---------------- 全局样式 ----------------
sec = doc.sections[0]
for s in [sec]:
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.top_margin = s.bottom_margin = s.left_margin = s.right_margin = Cm(2.5)

def set_font(run, name="宋体", size=12, bold=False, color=(0, 0, 0)):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(*color)
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:ascii"), "Times New Roman")
    rFonts.set(qn("w:hAnsi"), "Times New Roman")
    rFonts.set(qn("w:eastAsia"), name)

REPO_URL = "https://github.com/1NXL1/nanning-aq-ml"

def add_hyperlink(paragraph, url, text, size=12, name="宋体"):
    """在段落末尾追加一个可点击的外部超链接。"""
    r_id = paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rFonts = OxmlElement("w:rFonts")
    rFonts.set(qn("w:ascii"), "Times New Roman")
    rFonts.set(qn("w:hAnsi"), "Times New Roman")
    rFonts.set(qn("w:eastAsia"), name)
    rPr.append(rFonts)
    sz = OxmlElement("w:sz"); sz.set(qn("w:val"), str(int(size * 2))); rPr.append(sz)
    color = OxmlElement("w:color"); color.set(qn("w:val"), "1F4E79"); rPr.append(color)
    u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); rPr.append(u)
    run.append(rPr)
    t = OxmlElement("w:t"); t.set(qn("xml:space"), "preserve"); t.text = text
    run.append(t)
    h.append(run)
    paragraph._p.append(h)

normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(12)
normal.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
normal.paragraph_format.line_spacing = 1.5
normal.paragraph_format.space_before = Pt(0)
normal.paragraph_format.space_after = Pt(0)

for name, size in [("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 12)]:
    st = doc.styles[name]
    st.font.name = "Times New Roman"
    st.font.size = Pt(size)
    st.font.bold = True
    st.font.color.rgb = RGBColor(0, 0, 0)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
    st.paragraph_format.line_spacing = 1.5
    st.paragraph_format.space_before = Pt(12 if name == "Heading 1" else 10)
    st.paragraph_format.space_after = Pt(6 if name == "Heading 1" else 4)
    st.paragraph_format.keep_with_next = True
    st.paragraph_format.first_line_indent = Cm(0)

def para(text, indent=True, size=12, align="justify", space_after=0, bold=False, name="宋体"):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.first_line_indent = Cm(0.85) if indent else Cm(0)
    p.alignment = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY, "center": WD_ALIGN_PARAGRAPH.CENTER,
                   "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
    r = p.add_run(text)
    set_font(r, name=name, size=size, bold=bold)
    return p

def heading(text, level=1, page_break=False):
    p = doc.add_paragraph(style=f"Heading {level}")
    if page_break:
        p.paragraph_format.page_break_before = True
    r = p.add_run(text)
    set_font(r, name="黑体", size={1: 16, 2: 14, 3: 12}[level], bold=True)
    return p

def caption(text, above=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf.first_line_indent = Cm(0)
    pf.line_spacing = 1.0
    pf.space_before = Pt(4 if above else 4)
    pf.space_after = Pt(4 if above else 6)
    r = p.add_run(text)
    set_font(r, name="宋体", size=10.5)
    return p

def note(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Cm(0)
    pf.line_spacing = 1.0
    pf.space_before = Pt(3)
    pf.space_after = Pt(6)
    r = p.add_run(text)
    set_font(r, name="宋体", size=9)
    return p

def set_cell_margins(cell, top=40, bottom=40, left=80, right=80):
    tcPr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for tag, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        el = OxmlElement(f"w:{tag}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tcPr.append(mar)

def set_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for tag, sz in [("top", 12), ("bottom", 12), ("insideH", 4), ("left", 0), ("right", 0), ("insideV", 0)]:
        el = OxmlElement(f"w:{tag}")
        el.set(qn("w:val"), "none" if sz == 0 else "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tblPr.append(borders)

def shade(cell, color="F2F2F2"):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)

def table(headers, rows, widths, aligns=None, font_size=9):
    t = doc.add_table(rows=1, cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    tblPr = t._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)
    set_table_borders(t)
    hdr = t.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    trPr.append(OxmlElement("w:cantSplit"))
    for i, h in enumerate(headers):
        c = hdr.cells[i]
        c.width = Cm(widths[i])
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(c)
        shade(c)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h)
        set_font(r, name="宋体", size=font_size, bold=True)
    for row in rows:
        tr = t.add_row()
        tr._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for i, val in enumerate(row):
            c = tr.cells[i]
            c.width = Cm(widths[i])
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_margins(c)
            p = c.paragraphs[0]
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
            p.alignment = {"l": WD_ALIGN_PARAGRAPH.LEFT, "c": WD_ALIGN_PARAGRAPH.CENTER,
                           "r": WD_ALIGN_PARAGRAPH.RIGHT}[aligns[i] if aligns else ("c" if i == 0 else "l")]
            r = p.add_run(str(val))
            set_font(r, name="宋体", size=font_size)
    return t

def figure(path, title, width=15.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(path), width=Cm(width))
    caption(title)

def add_page_number(section):
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run(); el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), "begin"); r1._r.append(el)
    r2 = p.add_run(); instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = " PAGE "; r2._r.append(instr)
    r3 = p.add_run(); el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), "separate"); r3._r.append(el)
    r4 = p.add_run("1")
    r5 = p.add_run(); el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), "end"); r5._r.append(el)
    for rr in (r1, r2, r3, r4, r5):
        set_font(rr, size=10.5)
    sectPr = section._sectPr
    pg = OxmlElement("w:pgNumType")
    pg.set(qn("w:start"), "1")
    sectPr.append(pg)

def add_toc():
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(12)
    r = p.add_run("目  录")
    set_font(r, name="黑体", size=16, bold=True)
    p2 = doc.add_paragraph()
    p2.paragraph_format.first_line_indent = Cm(0)
    r1 = p2.add_run(); fld = OxmlElement("w:fldChar"); fld.set(qn("w:fldCharType"), "begin"); r1._r.append(fld)
    r2 = p2.add_run(); instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-2" \\h \\z \\u '; r2._r.append(instr)
    r3 = p2.add_run(); sep = OxmlElement("w:fldChar"); sep.set(qn("w:fldCharType"), "separate"); r3._r.append(sep)
    r4 = p2.add_run("打开文档后按 F9 更新目录")
    r5 = p2.add_run(); end = OxmlElement("w:fldChar"); end.set(qn("w:fldCharType"), "end"); r5._r.append(end)
    for rr in (r1, r2, r3, r4, r5):
        set_font(rr, size=12)

# 自动更新域
settings = doc.settings.element
upd = OxmlElement("w:updateFields"); upd.set(qn("w:val"), "true"); settings.append(upd)

# ---------------- 封面 ----------------
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(110)
r = p.add_run("《机器学习实战》课程实验报告")
set_font(r, name="楷体", size=14)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(30)
r = p.add_run("南宁市次日空气质量预测的数据集构建")
set_font(r, name="黑体", size=18, bold=True)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(10)
r = p.add_run("——数据质量检查、多源整合与候选数据集比较")
set_font(r, name="楷体", size=12)

for label, value, before in [("姓    名", "农雪莲", 100), ("学    号", "2415070146", 8),
                             ("学    校", "南宁师范大学（武鸣校区）", 8),
                             ("专    业", "计算机科学与技术", 8),
                             ("日    期", "2026 年 12 月 7 日", 70)]:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(before if label == "姓    名" else 8)
    r = p.add_run(f"{label}：{value}")
    set_font(r, name="宋体", size=12)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(12)
r = p.add_run(f"代码仓库：{REPO_URL}")
set_font(r, name="宋体", size=12, bold=True)

# ---------------- 目录 ----------------
doc.add_section(WD_SECTION.NEW_PAGE)
add_toc()

# ---------------- 正文 ----------------
doc.add_section(WD_SECTION.NEW_PAGE)
body_sec = doc.sections[-1]
add_page_number(body_sec)

# 摘要
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(0)
p.paragraph_format.space_after = Pt(12)
r = p.add_run("摘  要")
set_font(r, name="黑体", size=16, bold=True)

para("面向南宁市次日 O₃ 与 PM₂.₅ 预测任务，本文在指南一已采集的公开数据基础上，完成数据盘点、质量检查、多源整合、探索性分析与候选数据集比较。原始数据包括 Open-Meteo 气象与 CAMS 空气质量各 34,296 条逐小时记录、南宁市生态环境局 50 篇月报与 139 期趋势预测、145 条节假日记录。审计发现边界层高度连续 4,368 小时（跨 183 个日历日）缺测、4 条 PM10 低于 PM2.5、2 个月官方等级天数超过当月天数等 7 项问题，分别采用缺测前历史同月中位数插补并保留标记、物理上限修正、异常月份剔除核验等方式处理。整合后的日尺度表覆盖 1,429 天，匹配过程未产生重复样本。围绕任务提出 6 个分析问题，发现 O₃ 与 PM₂.₅ 季节结构相反、国标超标标签仅占 4.8%、边界层是仅次于辐射的 O₃ 驱动、官方月报与 CAMS 的 PM₂.₅ 月均基本一致但 O₃ 口径不可直接比较。据此构建 C0—C5 六套候选数据集，最终选用全季样本、47 个核心特征的 C2 方案，并保留 90 分位标签与暖季、冬季子集用于分类和专项分析。最终数据集共 1,421 行、55 列，训练集 1,089 天、测试集 332 天，无缺失与重复；Ridge 冒烟测试的 O₃ MAE 为 14.91 μg/m³、R² 为 0.588，PM₂.₅ MAE 为 5.33 μg/m³、R² 为 0.655，可作为后续建模的稳定输入。")

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(10)
p.paragraph_format.first_line_indent = Cm(0)
r = p.add_run("关键词：")
set_font(r, name="黑体", size=12)
r = p.add_run("空气质量预测；数据质量；多源数据整合；探索性数据分析；候选数据集")
set_font(r, name="宋体", size=12)

# ============ 1 ============
heading("1  数据质量与整合", 1)
heading("1.1  数据源盘点与任务需求核对", 2)
para("指南一确定的题目是“南宁市 O₃/PM₂.₅ 次日预测与高值日识别”：用 t 日及以前可获得的观测、气象与日历信息，预测 t+1 日 O₃ 日最大 8 小时平均（MDA8）和 PM₂.₅ 日均，并以 MAE、RMSE、R² 评价回归效果，辅助识别次日高 O₃ 日。按这一任务，数据需同时提供逐日标签、小时尺度驱动、日历信息和外部核验口径。表 1 汇总了实际取得的 7 个源表或子表。")
caption("表 1  各数据源的记录数量、覆盖范围、关键字段与用途", above=True)
inv = pd.read_csv(C.AUDIT / "source_inventory.csv")
rows = []
short = {
    "S1": ("S1 Open-Meteo 气象\nweather_hourly.csv", "34,296", "2023-01-01—2026-11-29\n逐小时",
           "气温、湿度、露点、降水、气压、云量、风速风向、辐射、边界层高度", "气象驱动特征；边界层缺测 4,368 小时"),
    "S2": ("S2 Open-Meteo 空气质量\nair_quality_hourly.csv", "34,296", "2023-01-01—2026-11-29\n逐小时",
           "PM2.5、PM10、O₃、NO₂、SO₂、CO、US AQI", "构造标签与滞后特征；无缺测"),
    "S3a": ("S3a 市生态环境局月报\nofficial_monthly.csv", "50", "2022-09—2026-10\n逐月",
            "优良/轻度污染天数、PM2.5/PM10/O₃ 月均、综合指数", "外部核验；2026-11 未发布"),
    "S3b": ("S3b 半月趋势预测\nofficial_forecast.csv", "139", "2021-01—2026-11\n逐期",
            "预测时段起止、发布日期、原文链接", "定位官方预报；5 期日期解析失败"),
    "S3c": ("S3c 官方逐日等级\nofficial_forecast_daily.csv", "1,654", "2021-02—2026-11-30\n逐日",
            "日期、官方等级、等级原文、发布期次", "评估对照；窗口内覆盖 1,099/1,429 天"),
    "S4": ("S4 timor.tech 节假日\nholidays.csv", "145", "2023-01-01—2026-10-10\n逐日",
           "节日名称、类型（法定/调休/补班）、是否放假", "日历特征；10-10 后无记录"),
    "S5": ("S5 市生态环境局预警\nofficial_alerts.csv", "0", "未取得\n事件",
           "无", "原计划污染过程标记，页面无结构化列表，未采用"),
}
for _, r in inv.iterrows():
    k = r["编号"]
    if k in short:
        rows.append((k, short[k][0], short[k][1], short[k][2], short[k][3], short[k][4]))
table(["编号", "数据源与文件", "记录数", "覆盖范围", "关键字段", "用途与缺口"], rows,
      [1.1, 4.0, 1.3, 3.5, 3.6, 2.5], ["c", "l", "r", "c", "l", "l"], font_size=8.5)
note("注：记录数为实际写入 CSV 的行数；S1、S2 的逐小时记录各覆盖 1,429 天、每天 24 小时。")

para("对照开题报告，核心输入和评价依据都能取得，但需要作四点调整。第一，S2 是 CAMS 格点再分析，不是国控站观测，绝对浓度在高值端与官方口径存在偏差，因此标签保留连续浓度，不以“是否超标”作为唯一目标。第二，S3a 只有月均和月内天数，无法监督逐日 O₃ MDA8，只能作外部核验。第三，S3c 只有“优/良/轻度污染”等等级，粒度粗且覆盖 76.9% 的日期，只用于评估对照。第四，S5 为空文件，原计划的预警特征取消；S4 在 2026-10-10 后无记录，窗口末 50 天按“非假日、非补班”处理。")
para("此外，S1 的边界层高度缺测 4,368 小时（12.74%），S3a 的 O₃ 8 小时第 90 百分位和 CO 95 百分位几乎全缺，这些字段不能直接进入模型。上述调整均在后续质量检查和候选数据集设计中落实，而不是在建模阶段临时绕过。")

heading("1.2  质量检查规则与结果", 2)
para("质量检查按唯一性、连续性、完整性、取值范围、内部一致性、格式与单位、逻辑自洽、覆盖对齐和标签可得性九类展开，共 14 条规则。表 2 给出每条规则的判据、结果与处理方式。")
caption("表 2  数据质量检查规则与结果", above=True)
rules = pd.read_csv(C.AUDIT / "quality_rules.csv")
rows = [(r["编号"], r["检查项"], r["规则"], r["结果"], f"{int(r['问题数']):,}", r["处理"]) for _, r in rules.iterrows()]
table(["编号", "检查项", "规则与判据", "结果", "问题数", "处理方式"], rows,
      [1.0, 3.0, 5.3, 2.2, 1.1, 3.4], ["c", "l", "l", "c", "r", "l"], font_size=8.5)
note("注：问题数按“记录条数/月数/天数”计；R4 含边界层缺测 4,368 小时与官方两个分位字段各 49 个月缺失。")
para("14 条规则中，记录唯一性、小时与日覆盖连续性、物理取值范围、优良率自洽、合并重复和标签可得性等 9 条通过；R4、R7、R11 属于部分通过，分别涉及边界层与官方分位字段缺失、CO 与 O₃ 的单位/统计口径差异、节假日与月报的覆盖缺口；R6 和 R8 两条不通过，已按规则修正；R13 用 IQR 识别出 57 个极端值，逐一核对为真实污染过程，全部保留。R14 显示 46 个重叠月份的 PM₂.₅ 月均偏差为 −1.25 μg/m³、MAE 为 3.86 μg/m³、相关系数 0.89，说明官方月报可用于外部核验，但不适合作为逐日模型输入。")

heading("1.3  问题处理与前后对照", 2)
para("从表 3 中选取 6 条实际记录，展示处理前后的取值变化。处理原则是：能用物理约束或明确规则修正的，修正并保留标记；无法从原文确定的，保持缺失；整段缺测的强驱动，插补后必须留下标记，避免模型把“插补值”当作真实观测。")
caption("表 3  质量问题处理前后的实际记录对照", above=True)
ba = pd.read_csv(C.AUDIT / "before_after.csv")
rows = [(r["对象"], r["字段"], r["处理前"], r["处理后"], r["说明"]) for _, r in ba.iterrows()]
table(["对象", "字段", "处理前", "处理后", "说明"], rows, [3.3, 3.2, 4.6, 3.4, 3.0],
      ["l", "l", "l", "l", "l"], font_size=8.5)
para("第一项是 PM10 与 PM2.5 的物理矛盾。2023-12-15 08:00—11:00 的 4 条小时记录中，PM10 为 13.4—15.7 μg/m³，反而低于 PM2.5 的 15.1—20.5 μg/m³。由于 PM10 在物理上包含 PM2.5，按上限修正为两者较大值，并写入 pm10_adjusted 标记，全天 PM10 日均仅受这 4 小时影响。")
para("第二项是边界层高度的整段缺测。2024-01-01 08:00 至 2024-07-01 07:00 连续 4,368 小时为空，跨 183 个日历日（其中 181 天整日缺测），占全期 12.74%。这不是随机点缺，不能用前后值简单填补。处理时用缺测发生前的历史同月中位数插补：以 2024-01-05 为例，2023 年 1 月中位数为 925 m（仅用缺测前历史），插补后保留 blh_missing=1；是否使用该特征、如何使用，留到候选数据集阶段比较。")
para("第三项是官方月报的逻辑错误。2022-11 和 2022-12 的“优+良+轻度污染”分别为 42 天和 43 天，超过当月 30 天和 31 天，优良率却写成 100%，属于网页抽取时把累计天数当作当月天数。两个月都在 2023 年后的建模窗口之外，标记 grade_consistent=False 后不参与月度核验。第四项是轻度污染天数缺失：50 个月中有 33 个月为空，仅在“优+良”已占满全月时补 0（如 2023-02 的 28 天），其余保持缺失，不推断污染等级。")
para("其余问题不改变建模样本：官方逐日等级缺 330 天，只在有预测的日期对照，不做插值；节假日缺窗口末 50 天，按无假日处理；趋势预测的 5 期日期解析失败、4 期起始日期重复，该表只用于定位原文，重复期次按发布日期保留最新。需要说明的是，CO 在 CAMS 中为 μg/m³，官方月报为 mg/m³，比较时需乘 1,000；O₃ 官方给的是月均，标签是 MDA8，两者不可直接比较，这也是后续不把官方 O₃ 字段纳入特征的原因。")

heading("1.4  多源数据整合与核查", 2)
para("整合分三层进行。小时层把 S1 与 S2 按 time 并列，得到同一小时的“气象—污染物”记录；日层把污染物按日聚合为 O₃ MDA8、PM₂.₅/PM₁₀ 日均等，把气象聚合为日最高/最低气温、辐射累计、边界层最大高度等，再按 date 与 S4 日历连接；月层把 S3a 按 year-month 左连接到日表，作为外部字段；S3c 另按 date 连接，只用于评估，不进入特征。")
caption("表 4  多源合并的匹配键、匹配数量与重复检查", above=True)
ms = pd.read_csv(C.AUDIT / "merge_stats.csv")
rows = [(r["对象"], r["匹配键"], f"{int(r['左记录']):,}", f"{int(r['右记录']):,}", f"{int(r['匹配数']):,}",
         r["未匹配"], str(int(r["合并后重复"])), r["说明"]) for _, r in ms.iterrows()]
table(["合并对象", "匹配键", "左记录", "右记录", "匹配数", "未匹配", "重复", "说明"], rows,
      [3.2, 2.0, 1.2, 1.2, 1.2, 3.4, 0.8, 3.0], ["l", "c", "r", "r", "r", "l", "c", "l"], font_size=8)
para("小时层 34,296 对 34,296 全部匹配，任一侧都没有多余时间戳；日层 1,429 天全部有气象和空气质量记录；官方月报在窗口内 46 个月全部匹配，覆盖 1,400 天，2026-11 的 29 天因月报未发布而留空；官方逐日等级匹配 1,099 天，占 76.9%，其余 330 天没有对应预测。所有连接完成后按 date 检查，最终表 1,429 行、每天 1 行，重复样本为 0。")
para("未匹配记录并非连接键错误。2022-09—12 的 4 期月报早于建模窗口，不进入合并；2026-11 月报尚未发布，相关日期保留空值；官方预测中 2021—2022 年的记录早于窗口，窗口内另有 330 天因页面缺失或图片解析失败没有等级。对这些记录只做“保留缺口、限定使用范围”的处理，不用相邻日期或模型预测值填补。")
para("以表 5 中的 2025-06-15 为例，把整合后的样本逐项还原到原始记录。该日 24 条气象记录的最高气温 32.6 °C、最低 24.8 °C、辐射累计 5,620 W·h/m²（20.23 MJ/m²）、边界层最大 1,075 m；24 条空气质量记录的 O₃ 小时峰值 182 μg/m³，按 8 小时滑动平均取日最大后为 158.5 μg/m³；官方 2025-06 月报 PM₂.₅ 为 12 μg/m³；节假日表无该日记录，按普通周日处理（dow=6）；次日 O₃ MDA8 为 87.5 μg/m³，作为标签回填。")
caption("表 5  整合样本溯源：2025-06-15 的原始记录与最终取值", above=True)
tr = pd.read_csv(C.AUDIT / "sample_trace.csv")
rows = [(r["层级"], r["字段"], r["原始取值"], r["整合后"]) for _, r in tr.iterrows()]
table(["数据层级", "字段", "原始记录或聚合值", "整合后取值"], rows, [4.3, 3.5, 4.7, 3.5],
      ["l", "l", "l", "l"], font_size=8.5)
para("这条样本说明三件事：小时到日的聚合是可复算的（MDA8 由 24 个 O₃ 小时值按 8 小时窗口计算，不是简单取小时峰值）；多源字段按日期对齐后没有错位（气象、空气、月报、日历均落在同一天）；标签确实来自次日实测，而不是当天信息。")

# ============ 2 ============
heading("2  探索性数据分析", 1)
para("探索性分析使用整合后的 1,429 天日表。围绕已选定的预测任务，提出 6 个问题，分别覆盖样本分布、分组差异、变量关系、时间变化、外部口径和数据覆盖。每个问题先说明方法与样本，再用图表或统计量回答，最后给出对候选数据集设计的影响。")
para("需要说明的是，2.1—2.6 的描述统计使用全部 1,429 天，包含尚无次日标签的末日和滞后特征尚未形成的首 7 天；候选数据集的行过滤只影响 8 天（首 7 天滞后特征未形成、末日无次日标签），不改变下列结论的方向和量级。")

heading("2.1  目标变量的分布与季节差异", 2)
para("第一个问题问的是：O₃ 与 PM₂.₅ 的分布形态和季节结构是否一致。按气象季节分组（3—5 月为春、6—8 月为夏、9—11 月为秋、12—2 月为冬），对两组目标分别作小提琴图，并用 Kruskal-Wallis 检验比较组间位置差异。")
figure(FIG / "fig_q1_season.png", "图 1  O₃ MDA8 与 PM₂.₅ 日均的分季节分布")
para("O₃ 的季节均值为春季 114.8、夏季 111.1、秋季 111.1、冬季 94.9 μg/m³，春季最高、冬季最低（H=77.5，p=1.1×10⁻¹⁶）；PM₂.₅ 为春季 26.3、夏季 15.5、秋季 21.2、冬季 33.1 μg/m³，冬季约为夏季的 2.1 倍（H=313.5，p=1.2×10⁻⁶⁷）。两个目标的季节结构相反：O₃ 在春夏秋都维持较高水平，冬季明显回落；PM₂.₅ 则在冬季形成尖峰，夏季处于低位。")
para("这一发现直接影响样本设计：用同一套全季样本同时回归两个目标，会让冬季 PM₂.₅ 的高值过程被大量低值样本稀释，也会让 O₃ 的冬季低值拉低暖季误差的解释力。因此候选方案中保留全季主表，同时设置暖季 O₃ 与冬季 PM₂.₅ 两套季节子集，用于专项诊断。")

heading("2.2  高值日的频率与年际变化", 2)
para("第二个问题问的是：如果要做高值日识别，正例是否足够、阈值是否稳定。分别统计“>160 μg/m³（国标 O₃ 日最大 8 小时平均二级限值）”和“>训练集 90 分位”两种标签的逐年天数。")
figure(FIG / "fig_q2_highdays.png", "图 2  高 O₃ 日的年际分布：国标阈值与分位数阈值对比")
para("全期超过 160 μg/m³ 的只有 69 天，占 4.8%；按训练集 90 分位 143.2 μg/m³ 则有 174 天，占 12.2%。分年度看，国标超标日为 2023 年 8 天、2024 年 16 天、2025 年 20 天、2026 年 25 天（2026 年只统计到 11 月 28 日，共 332 个有标签日）；分位数高值日为 38、31、41、64 天。国标标签的正例在 2023 年只有 8 天，且随年份波动明显，直接做二分类会严重不平衡，模型也容易退化为“全部预测为不超标”。")
para("因此候选数据集 C3 保留 C2 的样本和特征，只把分类标签改为训练集 90 分位，使训练集正例稳定在 10% 左右；同时保留 >160 的标签作为业务口径对照，报告指标时两者并列，避免用分位标签的结果替代“超标识别”的结论。")

heading("2.3  气象因子与 O₃ 的关系", 2)
para("第三个问题问的是：在可提前获得的日尺度气象量中，哪些因子与 O₃ 关系最强，边界层高度是否值得保留。对 O₃ MDA8 与辐射、气温、边界层、湿度、风速、降水、云量计算 Pearson 相关系数，并作辐射—O₃ 散点（颜色表示最高气温）。")
figure(FIG / "fig_q3_meteo.png", "图 3  气象因子与 O₃ MDA8 的相关系数及辐射—O₃ 关系")
para("太阳辐射与 O₃ 的相关系数为 +0.61，边界层高度 +0.55，云量 −0.51，最高气温 +0.46，风速 −0.25，相对湿度 −0.23，降水 −0.16。辐射是最强的单因子，边界层高度紧随其后；云量和湿度通过削弱辐射、抑制边界层发展起负向作用，风速增大则有利于污染物扩散。散点显示，辐射低于 10 MJ/m² 时 O₃ 多在 100 μg/m³ 以下，辐射超过 18 MJ/m² 后高值点明显增多。")
para("边界层高度的重要性说明：它不能因为 2024 年上半年缺测就被简单删除。候选方案因此分成 C1（弃用边界层，保住全部 1,421 天）和 C2（缺测前历史同月插补并保留缺失标记），用样本量与特征完整性两种取向做对照，而不是事先替数据做决定。")

heading("2.4  工作日、周末与法定假日的差异", 2)
para("第四个问题问的是：日期类型是否带来可建模的差异。把日期分为工作日（946 天）、周末（364 天）和法定假日（119 天），比较两组目标的分布，并作 Kruskal-Wallis 检验。")
figure(FIG / "fig_q4_daytype.png", "图 4  工作日、周末与法定假日的 O₃ 与 PM₂.₅ 分布")
para("O₃ 在三类日期的均值分别为 107.6、109.1、111.0 μg/m³，PM₂.₅ 为 23.7、24.0、23.3 μg/m³。差异幅度只有 2—3 μg/m³，检验结果分别为 p=0.390 和 p=0.916，均不显著。也就是说，节假日对污染水平的影响远小于季节差异，日历特征可以作为辅助，但不能承担主要解释力。")
para("这一负结果避免了过度设计：候选数据集中保留 is_day_off、is_makeup_workday、dow 等日历字段，但不单独构造“仅假日样本”或“假日加权”方案；后续建模时也应把日历特征放在 ablations 中检验，而不是默认其有效。")

heading("2.5  官方月报与 CAMS 的口径一致性", 2)
para("第五个问题问的是：官方月报能否直接作为模型输入或监督信号。把 46 个重叠月份的官方 PM₂.₅ 月均与 CAMS 日均的月聚合对比，作散点与偏差直方图。")
figure(FIG / "fig_q5_official.png", "图 5  官方月报与 CAMS 的 PM₂.₅ 月均对比及偏差分布")
para("46 个月的相关系数为 0.89，偏差均值为 −1.25 μg/m³，MAE 为 3.86 μg/m³，整体一致性较好；但官方高值月更高，最高一个月官方为 57 μg/m³，而 CAMS 为 43.8 μg/m³，说明格点产品在冬季高值端偏低估。官方月报是整数、按月发布，时间粒度也不足以监督逐日变化。O₃ 的口径问题更明显：官方给的是月均，标签是日最大 8 小时平均，二者不是同一个统计量，不能直接比较。")
para("因此候选方案把官方字段单独放在 C0（信息上界对照），从 C1 起全部剔除；月报只保留在报告的外部核验部分。这样既避免把“月均”混入“逐日”特征，也避免模型学到发布时点带来的信息泄露。")

heading("2.6  关键特征的覆盖完整性", 2)
para("第六个问题问的是：边界层高度的缺失是随机点缺还是系统性缺测，能否直接删除样本。按月统计缺测天数并绘制柱状图。")
figure(FIG / "fig_q6_coverage.png", "图 6  边界层高度缺测的月度分布")
para("缺测集中在 2024-01-01 08:00 至 2024-07-01 07:00，连续 4,368 小时，跨 183 个日历日（其中 181 天整日缺测），占全期的 12.74%，其余月份完整。这种整段缺测与传感器故障或产品版本切换有关，不是随机缺失；如果直接按完整行删除，会整段丢掉 2024 年上半年，而这段时间恰好包含春季 O₃ 上升过程。")
para("覆盖分析还发现两处边界：官方月报缺 2026-11 的 29 天，节假日表缺窗口末 50 天。前者使 2026 年 11 月的官方字段为空，后者使 11 月只能按“无假日”处理。这两处都不影响核心特征，但在报告和字段说明中必须写明，避免后续使用者误判为数据错误。")

heading("2.7  对候选数据集设计的启示", 2)
para("六项发现中，有四项直接改变了候选方案的设计。第一，官方月报与 CAMS 的口径不一致且粒度过粗，促使 C0 与 C1 分成“保留全部字段”和“只保留可对齐的观测特征”两条路线。第二，边界层是仅次于辐射的 O₃ 驱动，但存在 181 天整日缺测，促使 C1 与 C2 分别在“弃用”和“插补+标记”之间做权衡。第三，国标超标标签只占 4.8%，促使 C3 增加 90 分位标签，专门服务于高值日分类。第四，O₃ 与 PM₂.₅ 季节结构相反，促使 C4、C5 分别构建暖季和冬季子集，回答“暖季 O₃ 峰值”和“冬季 PM₂.₅ 过程”两个具体问题。日期类型的差异不显著，因此没有为日历单独设计候选集。")

# ============ 3 ============
heading("3  候选数据集比较", 1)
heading("3.1  设计原则与六套方案", 2)
para("六套方案围绕同一任务，保持三项不变：预测对象仍是 t+1 日 O₃ MDA8 与 PM₂.₅ 日均；特征只使用 t 日及以前可获得的观测、气象、日历与滞后项；时间划分仍按日期先后切分。变化集中在四个维度：字段口径（是否纳入官方月报与 US AQI）、边界层处理（弃用、原始完整行、插补+标记）、标签定义（160 国标、90 分位）和样本季节（全季、暖季、冬季）。")
para("C0 是“信息最全”的上界方案，保留官方月报、US AQI 与原始边界层，共 56 个特征，但要求每行完整，因而同时受边界层缺测和 2026-11 月报缺失约束。C1 是“最大覆盖”方案，剔除官方字段和边界层，保留 45 个核心特征。C2 在 C1 基础上加入边界层缺测前历史同月插补值与缺失标记，共 47 个特征。C3 沿用 C2 的样本与特征，只把高值标签改为训练集 90 分位。C4、C5 分别取 3—10 月和 11—2 月子样本，前者主目标为 O₃，后者主目标为 PM₂.₅。")
caption("表 6  六套候选数据集的调整内容、样本数量与目标分布", above=True)
rows = []
for _, r in AUD.iterrows():
    rows.append((r["方案"].split("_")[0], r["调整内容"], r["设计依据"], f"{int(r['样本数']):,}",
                 f"{r['起始'][5:]}—{r['结束'][5:]}", str(int(r["特征数"])),
                 f"{r['O3均值']:.1f}（{r['O3高值率']:.1f}%）", f"{r['PM25均值']:.1f}（{r['PM25高值率']:.1f}%）",
                 f"{r['分类正例率']:.1f}%"))
table(["方案", "调整内容", "设计依据", "样本数", "覆盖范围", "特征数", "O₃ 均值（高值率）", "PM₂.₅ 均值（高值率）", "分类正例率"],
      rows, [0.9, 3.7, 2.7, 1.0, 2.4, 0.9, 1.5, 1.5, 1.4],
      ["c", "l", "l", "r", "c", "c", "c", "c", "c"], font_size=8)
note("注：O₃ 高值率为 >143.2 μg/m³ 的天数占比，PM₂.₅ 高值率为 >43.3 μg/m³ 的天数占比；分类正例率按各方案实际标签统计（C0—C2、C4 为国标 >160，C3 为 90 分位，C5 为 PM₂.₅ 90 分位）。")

heading("3.2  方案差异与取舍", 2)
para("C0 的样本从 C2 的 1,421 天降到 1,212 天，减少 209 天（14.7%），主要是边界层缺测的 181 天（有标签样本内）和 2026-11 月报缺失的 28 天。它虽然“字段最全”，但官方月报是月尺度整数，不能提供逐日增量信息，US AQI 又是另一套标准，反而增加口径噪声；用 209 天样本换取这些字段并不划算。C1 与 C2 的样本相同，差别在边界层：C1 弃用后少了一个与 O₃ 相关 0.55 的驱动，C2 用缺测前历史同月中位数插补并保留 blh_missing，既没有丢样本，又让模型知道哪些值是插补的，因此 C2 优于 C1。")
para("C3 与 C2 的样本和特征完全相同，唯一变化是标签：国标超标正例率 4.9%，90 分位正例率 12.2%，后者在四个年度都有足够正例，适合训练分类器；前者保留为业务口径对照。C4 的 980 天样本把 O₃ 均值从 108.4 提高到 114.0，高值率从 12.2% 提高到 16.1%，同时 PM₂.₅ 均值降到 20.7；它适合回答“暖季 O₃ 峰值是否可提前一天识别”，但不能替代全季模型。C5 的 441 天样本把 PM₂.₅ 均值从 23.6 提高到 30.1，高值率从 8.7% 提高到 20.4%，O₃ 均值降到 95.8；它适合冬季污染过程诊断，样本量最小，不适合单独承担全年评估。")
para("从目标分布看，六套方案的 O₃ 均值在 95.8—114.0 之间，PM₂.₅ 均值在 20.7—30.1 之间，差异均来自样本季节而非处理错误；C0 的 O₃ 均值略高（110.5），是因为它丢掉了 2026 年 11 月这段 O₃ 较低的时段。C4 的 O₃ 高值率最高、C5 的 O₃ 高值率最低，与季节结构一致，说明候选方案确实在改变“模型看到的是什么季节、什么浓度段”，而不只是换文件名。")

heading("3.3  最终选择与保留方案", 2)
para("后续建模主数据集选用 C2_core_blh。理由有四条：第一，它保留了全部 1,421 天可用样本，时间覆盖 2023-01-08—2026-11-28，测试段覆盖 2026 年 1—11 月；第二，47 个特征全部来自 t 日及以前可获得的观测、气象、日历与滞后项，不含官方月报等月尺度外部字段，避免口径混用；第三，边界层以缺测前历史同月中位数插补并保留缺失标记，既保留强驱动，又不掩盖 2024 年上半年的缺测；第四，它的两个回归目标、三个分类标签可以共用一张表，后续做回归、分类和季节诊断时不必重复对齐。")
para("C3 作为高值日分类的配套数据集保留，回答“次日是否出现 O₃ 高值日”；C4 保留用于暖季 O₃ 诊断，回答“春夏秋的高值过程能否提前识别”；C5 保留用于冬季 PM₂.₅ 过程诊断，回答“冬季污染日与清洁日的差异”。C0 只作为信息上界对照，C1 作为“弃用边界层”的消融对照，两者不进入主建模流程。这样既确定了一套主数据，也保留了能回答不同问题的辅助数据，避免用一套数据包打所有问题。")

# ============ 4 ============
heading("4  最终数据集说明", 1)
heading("4.1  保存形式与文件内容", 2)
size_mb = (C.FINAL / "model_dataset.csv").stat().st_size / 1024 / 1024
para(f"最终数据集以 CSV（UTF-8 with BOM）保存，主文件为 data/final/model_dataset.csv，共 1,421 行、55 列，约 {size_mb:.1f} MB。选择 CSV 而不是数据库或二进制格式，原因有三：数据量只有千行级，CSV 足够；字段混合了日期、浮点、整数和字符串，CSV 可直接被 pandas、R、Excel 读取；纯文本便于版本管理和人工抽查，不需要额外依赖。需要类型约束或压缩时，可在后续建模脚本中一次性转换，原始交付仍保留可读文本。")
para("随主文件提供三份配套材料：data/final/data_dictionary.csv 记录 55 个字段的类型、单位、角色和含义；data/final/split_records.csv 记录训练集与测试集的起止日期、样本数和目标分布；data/final/metadata.json 记录数据源候选、日期范围、标签阈值、划分规则和防泄露说明。三者与主文件同目录，文件名固定，便于报告、代码和仓库互相引用。")

heading("4.2  文件内容与字段用途", 2)
para("55 列可分为七组：1 个日期标识、47 个特征、6 个标签、1 个划分列。特征组又分为污染物观测（7 个）、气象（15 个，含边界层插补值与缺失标记）、日历（9 个）、滞后与滚动统计（16 个）。标签组包括 3 个回归目标（次日 O₃ MDA8、PM₂.₅ 日均、PM₁₀ 日均）和 3 个分类标签（国标超标、O₃ 90 分位高值、PM₂.₅ 90 分位高值）。表 7 按组汇总，完整字段说明见附录 A。")
caption("表 7  最终数据集的字段分组与用途", above=True)
groups = [
    ("日期标识", "1", "date", "—", "样本日期，按日唯一"),
    ("污染物观测", "7", "o3_mda8、pm25_mean、pm10_mean 等", "μg/m³", "t 日污染物水平，作为当期状态与滞后基础"),
    ("气象", "15", "t_max、rh_mean、radiation_sum、blh_max_imputed 等", "°C、%、MJ/m²、m 等", "辐射、温度、湿度、风、边界层等驱动"),
    ("日历", "9", "dow、month、doy_sin、is_day_off 等", "0/1、1—12 等", "星期、月份、假日与补班信息"),
    ("滞后与滚动", "16", "o3_mda8_lag1—3、pm25_mean_roll7 等", "μg/m³", "前 1—7 日污染水平与变化趋势"),
    ("标签", "6", "y_next_o3_mda8、y_high90、y_pm25_high 等", "μg/m³、0/1", "t+1 日回归目标与三个分类标签"),
    ("划分", "1", "split", "train/test", "按时间切分的训练/测试标识"),
]
table(["组别", "字段数", "代表字段", "单位或取值", "用途"], groups, [2.6, 1.3, 6.2, 2.6, 3.3],
      ["l", "c", "l", "l", "l"], font_size=8.5)
para("需要特别说明四个字段。blh_max_imputed 是边界层高度的建模版本，原始缺测处用 2023 年同月中位数填充；blh_missing 取 1 表示该日原始值缺测，模型可据此区分真实观测与插补值。days_to_day_off 是距最近法定假日的带符号天数，负值表示假日尚未到来，使用时不要取绝对值。co_max8h 的单位是 μg/m³，若与官方月报的 mg/m³ 比较需乘 1,000。")

heading("4.3  数据划分与各组样本数量", 2)
para("划分沿用指南一的时间外推口径，按日期先后切分，不打乱、不交叉：训练集为 2023-01-08—2025-12-31，共 1,089 天；测试集为 2026-01-01—2026-11-28，共 332 天。首 7 天因滞后与滚动特征需要前 7 日历史而剔除，末日因没有次日标签而剔除。90 分位标签阈值只用训练集计算，测试集不参与任何阈值、标准化或特征统计，避免信息泄露。")
caption("表 8  最终数据集的划分记录与目标分布", above=True)
rows = []
for _, r in SPLIT.iterrows():
    rows.append((r["划分"], f"{r['起始']}—{r['结束']}", f"{int(r['样本数']):,}", r["占比"],
                 f"{r['O3均值']:.1f}", r["O3高值日率"], f"{r['PM25均值']:.1f}", r["PM25高值日率"]))
table(["划分", "起止日期", "样本数", "占比", "O₃ 均值", "O₃ 高值率", "PM₂.₅ 均值", "PM₂.₅ 高值率"],
      rows, [1.4, 5.0, 1.4, 1.3, 1.7, 1.8, 1.8, 1.6], ["c", "c", "r", "r", "r", "r", "r", "r"], font_size=8.5)
para("测试年的分布与训练年存在明显漂移：O₃ 均值从 105.9 升到 116.3 μg/m³，90 分位高值率从 10.1% 升到 19.3%；PM₂.₅ 均值从 24.7 降到 20.1 μg/m³，高值率从 9.9% 降到 4.5%。这说明 2026 年是 O₃ 偏强、PM₂.₅ 偏弱的一年。后续评估不能只看总体 MAE，应同时报告分季节、分浓度段的误差，并把“测试年分布漂移”写进结果解释；否则 O₃ 模型的总体指标会被高值样本拉高，PM₂.₅ 模型的指标则可能被低值样本“美化”。")

heading("4.4  运行与读取说明", 2)
para("完整生成顺序已写入 README：采集四类原始数据后，依次运行 clean_data.py、build_dataset.py、audit_data.py、eda_stage2.py、build_candidates.py、finalize_dataset.py，最后用 check_final_dataset.py 核验。每一步的输出路径固定，重复运行会覆盖同名文件，不会改动原始采集数据。只读取数据集时不需要重跑采集，直接加载 data/final/model_dataset.csv 即可。")
para("生成命令（在仓库根目录执行）：", indent=False)
for line in ['python src/clean_data.py',
             'python src/build_dataset.py',
             'python src/audit_data.py',
             'python src/eda_stage2.py',
             'python src/build_candidates.py',
             'python src/finalize_dataset.py',
             'python src/check_final_dataset.py']:
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Cm(0.5)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
    r = p.add_run(line)
    r.font.name = "Consolas"
    r.font.size = Pt(9.5)
para("读取示例（Python）：", indent=False)
for line in ['import pandas as pd',
             'df = pd.read_csv("data/final/model_dataset.csv", parse_dates=["date"])',
             'train = df[df.split == "train"]',
             'test = df[df.split == "test"]',
             'feature_cols = [c for c in df.columns if c != "date" and not c.startswith("y_") and c != "split"]',
             'X_train, y_train = train[feature_cols], train["y_next_o3_mda8"]']:
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Cm(0.5)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
    r = p.add_run(line)
    r.font.name = "Consolas"
    r.font.size = Pt(9.5)
para("核验脚本检查了行数、字段数、缺失值、重复日期、划分日期和标签阈值，并用标准化 Ridge 做冒烟测试。结果为：1,421 行、55 列、47 个特征，缺失 0、重复日期 0，训练 1,089 天、测试 332 天；O₃ 的 MAE 为 14.91 μg/m³、R² 为 0.588，PM₂.₅ 的 MAE 为 5.33 μg/m³、R² 为 0.655。该结果只用于证明数据集可读、可训练、量级合理，不作为最终模型指标；正式建模仍需在相同划分上比较基线与多模型。")
p = doc.add_paragraph()
p.paragraph_format.first_line_indent = Cm(0.74)
p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
r = p.add_run("代码与数据已提交至指南一的 Git 仓库（main 分支）。仓库内含本次新增的 7 个数据脚本、data/audit 与 data/final 的统计结果、figures/stage2 的 6 张图，以及本报告的 DOCX 文件；根目录 README.md 给出了完整的运行顺序。")
set_font(r, name="宋体", size=12)
p = doc.add_paragraph()
p.paragraph_format.first_line_indent = Cm(0)
p.paragraph_format.space_before = Pt(6)
r = p.add_run(f"仓库地址：{REPO_URL}")
set_font(r, name="宋体", size=12, bold=True)

# ============ 5 ============
heading("5  小结", 1)
para("本阶段完成了四件事。第一，把 7 个源表或子表盘点清楚，确认核心标签与驱动都能取得，同时识别出官方月报、逐日等级和预警数据的边界，避免在建模阶段误用。第二，用 14 条规则完成质量检查，处理了边界层整段缺测、PM10 低于 PM2.5、官方等级天数超月等 7 项问题，并保留每条处理的前后证据。第三，完成小时—日—月三层整合，匹配数与未匹配原因均可复核，最终表无重复样本，并用一条真实样本还原了从原始小时记录到建模行的全过程。第四，围绕任务提出 6 个分析问题，用图表回答并提炼出四条设计依据，构建并比较了 6 套候选数据集，最终确定 C2 为主数据集。")
para("仍需注意三点局限。其一，标签来自 CAMS 格点再分析，与国控站观测存在系统性差异，绝对浓度和超标判定不宜直接外推到官方口径；其二，边界层插补只解决“有值可用”，不能恢复 2024 年上半年真实日变化，使用时必须保留 blh_missing 标记并在评估中分段检查；其三，2026 年测试集存在明显分布漂移，后续建模应把分季节、分浓度段误差与不确定性一起报告。下一阶段将在此数据集上完成基线、多模型比较与高值日识别，并把本文的候选方案作为消融实验的依据。")

# ============ 参考文献 ============
heading("参考文献", 1, page_break=True)
refs = [
    "[1] 环境保护部. 环境空气质量标准: GB 3095—2012[S]. 北京: 中国环境科学出版社, 2012.",
    "[2] 环境保护部. 环境空气质量指数（AQI）技术规定（试行）: HJ 633—2012[S]. 北京: 中国环境科学出版社, 2012.",
    "[3] Open-Meteo. Historical Weather API[EB/OL]. [2026-12-07]. https://open-meteo.com/en/docs/historical-weather-api.",
    "[4] Open-Meteo. Air Quality API[EB/OL]. [2026-12-07]. https://open-meteo.com/en/docs/air-quality-api.",
    "[5] 南宁市生态环境局. 南宁市生态环境质量信息[EB/OL]. [2026-12-07]. https://sthjj.nanning.gov.cn/xxgk/zfxxgkml/hjzlzk/hjzlyb/.",
    "[6] timor.tech. 节假日 API[EB/OL]. [2026-12-07]. https://timor.tech/api/holiday.",
]
for ref in refs:
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.left_indent = Cm(0.74)
    p.paragraph_format.first_line_indent = Cm(-0.74)
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run(ref)
    set_font(r, size=10.5)

# ============ 附录 ============
heading("附录A  字段说明", 1, page_break=True)
para("表 A.1 逐字段列出最终数据集的 55 列。类型中的 float 表示浮点、int 表示整数、str 表示字符串；角色分为标识、特征、标签和划分。", indent=True)
caption("表 A.1  最终数据集字段说明", above=True)
rows = []
for _, r in DICT.iterrows():
    rows.append((r["字段"], r["类型"], r["单位或取值"], r["角色"], r["说明"]))
table(["字段", "类型", "单位或取值", "角色", "说明"], rows, [3.4, 1.1, 2.2, 1.2, 8.1],
      ["l", "c", "c", "c", "l"], font_size=8)
note("注：完整字段说明同时以 data/final/data_dictionary.csv 提供，本表与其内容一致。")

doc.core_properties.title = "南宁市次日空气质量预测的数据集构建"
doc.core_properties.author = "农雪莲"
doc.core_properties.subject = "《机器学习实战》项目实践指南二 数据集报告"
REPORT.parent.mkdir(parents=True, exist_ok=True)
doc.save(REPORT)
print("saved", REPORT, REPORT.stat().st_size / 1024, "KB")
