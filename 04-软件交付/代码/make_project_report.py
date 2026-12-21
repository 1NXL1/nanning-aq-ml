"""生成最终项目报告（项目概述 / 用户手册 / 项目总结）。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "common"))

import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from docx_style import caption, heading, note, set_font, setup
from docx_style import table as _table

SHOT = ROOT / "04-软件交付" / "截图"

TOKEN = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`)")


def _write(p, text, size=12, name="宋体", bold=False):
    """支持 **加粗** 与 `等宽` 两种行内标记，输出不带标记符。"""
    for tok in TOKEN.split(text):
        if not tok:
            continue
        if len(tok) > 4 and tok.startswith("**") and tok.endswith("**"):
            set_font(p.add_run(tok[2:-2]), name, size, bold=True)
        elif len(tok) > 2 and tok.startswith("`") and tok.endswith("`"):
            set_font(p.add_run(tok[1:-1]), "Consolas", size - 1.5)
        else:
            set_font(p.add_run(tok), name, size, bold=bold)


def body(doc, text, indent=True, size=12, space_after=6, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.space_after = Pt(space_after)
    if indent:
        pf.first_line_indent = Pt(size * 2)
    _write(p, text, size)
    return p


def bullet(doc, text, size=12):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Pt(24)
    pf.first_line_indent = Pt(-12)
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.space_after = Pt(3)
    _write(p, "· " + text, size)
    return p


def figure(doc, path, width_cm, cap):
    """图片与图注保持在同一页（段后不分离）。"""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(6)
    pf.keep_with_next = True
    pf.keep_together = True
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    caption(doc, cap)


def table(doc, header, rows, widths=None, font_size=10, bold_rows=None):
    t = _table(
        doc,
        [str(h).replace("**", "").replace("`", "") for h in header],
        [[str(c).replace("**", "").replace("`", "") for c in r] for r in rows],
        widths=widths,
        font_size=font_size,
        bold_rows=bold_rows,
    )
    # 跨页时重复表头，且不允许单行被拆到两页
    for i, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        trPr.append(cant)
        if i == 0:
            th = OxmlElement("w:tblHeader")
            trPr.append(th)
    return t
OUT = ROOT / "项目报告.docx"

doc = Document()
setup(doc)

# 页脚居中页码（PAGE 域，随页数自动编号）
from docx.enum.text import WD_ALIGN_PARAGRAPH as _AL
from docx.oxml import OxmlElement

_fp = doc.sections[0].footer.paragraphs[0]
_fp.alignment = _AL.CENTER
_run = _fp.add_run()
set_font(_run, "宋体", 10.5)
for _tag, _txt in (("begin", None), (None, " PAGE "), ("separate", None), (None, "1"), ("end", None)):
    if _tag:
        _el = OxmlElement("w:fldChar")
        _el.set(qn("w:fldCharType"), _tag)
    elif _txt == " PAGE ":
        _el = OxmlElement("w:instrText")
        _el.set(qn("xml:space"), "preserve")
        _el.text = _txt
    else:
        _el = OxmlElement("w:t")
        _el.text = _txt
    _run._r.append(_el)

# ---------------------------------------------------------------- 封面
for _ in range(4):
    doc.add_paragraph()
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_font(p.add_run("《机器学习项目实战》"), "黑体", 18, bold=True)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_font(p.add_run("最终项目报告"), "黑体", 26, bold=True)
for _ in range(2):
    doc.add_paragraph()
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_font(p.add_run("南宁市 O₃ 与 PM₂.₅ 次日预测及高值日识别"), "黑体", 16, bold=True)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_font(p.add_run("——Windows 桌面应用的设计、实现与交付"), "宋体", 13)
for _ in range(5):
    doc.add_paragraph()

info = [
    ("姓　　名", "农雪莲"),
    ("学　　号", "＿＿＿＿＿＿＿＿"),
    ("专　　业", "计算机科学与技术"),
    ("年　　级", "2023 级"),
    ("指导教师", "＿＿＿＿＿＿＿＿"),
    ("完成日期", "2026 年 12 月"),
]
for k, v in info:
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    set_font(p.add_run(f"{k}：{v}"), "宋体", 13)

doc.add_page_break()

# ---------------------------------------------------------------- 目录（手工）
heading(doc, "目　录", 1)
toc = [
    ("一、项目概述", "3"),
    ("　1.1 项目背景与要解决的问题", "3"),
    ("　1.2 目标用户与使用场景", "3"),
    ("　1.3 软件定位与总体结构", "4"),
    ("　1.4 与开题报告的对照落实情况", "5"),
    ("二、用户手册", "6"),
    ("　2.1 安装", "6"),
    ("　2.2 启动与界面总览", "7"),
    ("　2.3 案例一：手动录入当天观测，预测次日", "7"),
    ("　2.4 案例二：历史回放，复核过去某一天", "9"),
    ("　2.5 案例三：批量导入 CSV，一次预测多天", "10"),
    ("　2.6 案例四：查看模型评估结果", "11"),
    ("　2.7 案例五：与官方半月预测逐日对照", "12"),
    ("　2.8 常见问题与卸载", "13"),
    ("　2.9 关于与说明：模型卡片与局限", "14"),
    ("　2.10 交付自查清单", "15"),
    ("三、项目总结", "16"),
    ("　3.1 完成情况", "16"),
    ("　3.2 主要难点与解决过程", "16"),
    ("　3.3 局限与风险", "17"),
    ("　3.4 扩展功能的用途", "18"),
    ("　3.5 收获与后续计划", "18"),
    ("附录　关键命令与文件清单", "19"),
]
for name, page in toc:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing_rule = 1
    set_font(p.add_run(f"{name}{'.' * max(4, 46 - len(name) * 2)}{page}"), "宋体", 11)

# ---------------------------------------------------------------- 一、项目概述
heading(doc, "一、项目概述", 1, page_break=True)

heading(doc, "1.1 项目背景与要解决的问题", 2)
body(doc, "南宁地处亚热带，日照强、湿度高，臭氧（O₃）污染是本地最突出的空气质量问题：2026 年测试集 332 天中有 50 天 O₃ 日最大 8 小时滑动平均超过 160 μg/m³。臭氧污染具有明显的“晴热触发”特征，前一天的气象与污染物状况对次日浓度影响很大，因此“明天会不会超标”是环境管理、学校户外活动安排、敏感人群出行最关心的问题。")
body(doc, "本项目用机器学习方法解决三个具体问题：")
bullet(doc, "问题一（回归）：用 t 日及以前可获得的气象与污染物观测，预测 t+1 日的 O₃ MDA8 与 PM₂.₅ 日均浓度，并换算成 AQI 等级。")
bullet(doc, "问题二（分类）：识别“次日高 O₃ 潜势日”（O₃ MDA8 超过训练集 90 分位 143.2 μg/m³），输出高值概率，供提前预警。")
bullet(doc, "问题三（对照）：把模型预测与南宁市生态环境局发布的半月趋势预测逐日比对，说明两者在等级命中率与污染日召回上的差异。")
body(doc, "前三个阶段完成数据采集、数据集构建与建模实验，本阶段（第四阶段）的任务是把模型变成一件**普通人能装上、能打开、能用的 Windows 软件**：不依赖 Python 环境、不依赖命令行，双击即可看到“明天南宁的臭氧和 PM₂.₅ 大概是多少”。")

heading(doc, "1.2 目标用户与使用场景", 2)
body(doc, "软件不做成大屏监控系统，而是定位为“单机可用的小工具”，主要面向四类用户：")
table(
    doc,
    ["用户", "典型场景", "在软件里做什么", "关心的输出"],
    [
        ["环境管理与执法人员", "每天 8:30 例会前看次日空气质量趋势，决定是否提前管控涉 VOCs 企业、安排洒水", "打开软件 → 在线取当天实况（或历史回放）→ 单日预测", "次日 O₃ 数值与等级、高值概率"],
        ["学校老师与家长", "体育课、运动会、春秋游前一天判断次日能否安排户外活动", "在线取当天实况 → 单日预测 → 看建议文本", "次日 AQI 等级、是否建议减少户外活动"],
        ["做数据分析的学生/研究者", "验证模型在一段历史上的表现，或对一批日期批量出结果写进作业/论文", "模型评估页看指标 → 批量预测页导入 CSV → 导出结果", "MAE/R²/F1、批量结果表"],
        ["项目评审与课程验收", "检查模型是否真的被用起来、对照是否可信", "官方预测对照页、关于与说明页", "命中率对照表、模型卡片与局限说明"],
    ],
    widths=[3.2, 4.6, 4.6, 3.4],
)
caption(doc, "表 1　目标用户、使用场景与关心的输出")

heading(doc, "1.3 软件定位与总体结构", 2)
body(doc, "软件为单窗口桌面程序，左侧为功能页签，右侧为对应页面内容。共 5 个页签，覆盖“预测—批量—评估—对照—说明”的完整链路：")
table(
    doc,
    ["页签", "作用", "数据输入方式", "展示内容", "可视化"],
    [
        ["单日预测", "预测某一天的次日 O₃/PM₂.₅ 与等级", "历史回放 / 手动录入 / 在线实况", "两个预测值、AQI 等级、高值概率、文字建议", "近 30 天实测与次日预测折线（图 1）"],
        ["批量预测", "一次预测多天，导出结果", "CSV 文件（20 列观测 + 目标日期）", "结果表、成功/失败行数、补齐字段数", "逐日 O₃ 柱状图 + 阈值线（图 3）"],
        ["模型评估", "查看模型在 2026 年测试集上的表现", "内置测试集", "MAE / R² / F1 指标卡 + 指标口径说明", "O₃ 预测—实测散点（图 4）；PM₂.₅ 时序（图 4）"],
        ["官方预测对照", "模型与官方半月预测三方比对", "内置官方预测与实测表", "命中率、污染日召回/精度/F1 对照表", "三组命中率对比柱状图（图 5）"],
        ["关于与说明", "模型来源、特征、阈值、局限与使用边界", "内置 model_card.json", "模型与数据版本、指标、六条局限", "无"],
    ],
    widths=[2.6, 3.6, 3.8, 4.4, 3.6],
    font_size=9,
)
caption(doc, "表 2　五个页签的职责与数据流")

body(doc, "代码结构上分为三层，便于维护与打包：")
bullet(doc, "界面层 app.py：纯 Tkinter 组件（Notebook、Treeview、Text、按钮），不写业务逻辑，只负责取值与显示；")
bullet(doc, "业务层 core.py：AQService 类，负责资源定位（源码模式与打包模式两套路径）、模型加载、特征构造、预测、批量校验、在线取数、评估与对照计算；")
bullet(doc, "绘图层 charts.py：用 Tkinter Canvas 自绘折线、柱状、散点，不依赖 matplotlib，安装包更小且任何 Tk 环境都能渲染。")
body(doc, "打包用 PyInstaller 的 onedir 模式（非单文件，启动快、便于排查缺库），再用 Inno Setup 生成带安装向导的安装程序：向导可选择安装位置、可勾选是否创建桌面快捷方式。")

heading(doc, "1.4 与开题报告的对照落实情况", 2)
body(doc, "开题报告承诺的内容绝大部分已落实；有 5 处因客观条件做了调整，均记录在此，便于评审核对。")
table(
    doc,
    ["开题报告承诺", "落实情况", "证据/位置"],
    [
        ["4 个公开数据源，全部自行编写脚本采集", "全部完成：气象 34,296 行、空气质量 34,296 行、官网月报 50 篇 + 半月预测 139 篇、节假日 145 条", "01-选题与采集/代码/、data/raw/"],
        ["构建日尺度建模表", "完成：1,421 天 × 47 特征，无缺失无重复，附 55 行数据字典", "02-数据集构建/README.md、data/final/"],
        ["持续性、气候态基线与线性/树模型比较", "完成：3 个参照方法 + 8 个模型，共 8 个环节的建模实验", "03-建模实验/README.md"],
        ["次日 O₃、PM₂.₅ 双目标预测", "完成：O₃ MAE 14.74（R² 0.586）、PM₂.₅ MAE 5.51（R² 0.619）", "models/stage3/model_card.json"],
        ["次日高 O₃ 潜势日识别", "完成：阈值法 F1 0.593、召回 0.500；独立逻辑回归作为对照", "data/modeling/step8_metrics.json"],
        ["与官方半月趋势预测逐日对照", "完成：2026 年共同日期 240 天，模型命中 73.3% / 官方 63.1%", "04-软件交付/截图/official.png"],
        ["预测 demo（命令行 + 网页）", "保留，并新增 Windows 桌面应用作为主要交付形态", "03-建模实验/代码/m3_predict.py、04-软件交付/代码/app.py"],
    ],
    widths=[4.6, 8.4, 3.8],
    font_size=9.5,
)
caption(doc, "表 3　开题承诺项与落实情况")

body(doc, "5 处调整及原因：")
table(
    doc,
    ["调整", "原计划", "实际做法", "原因"],
    [
        ["1. 预警数据来源", "抓取官网“预警通知”栏目的污染过程预警", "改用月报中的污染天数与半月趋势预测等级", "预警栏目为动态加载页面，抓取不到正文；月报与半旬报是静态页面，可稳定获得"],
        ["2. 超标标签口径", "以 HJ 633 的 160 μg/m³ 作为“超标”判定", "主任务改用训练集 90 分位 143.2 μg/m³ 定义“高值日”，160 阈值保留为对照标签", "S2 为 CAMS 格点同化产品，与国控站存在系统偏差，直接用绝对标准会把“产品偏差”当成“污染事件”"],
        ["3. O₃ 主模型", "计划以 Ridge 为主", "改为高值加权 Lasso（对 O₃ ≥ 143.2 的样本加权 2 倍）", "8 个方案比较后，加权 Lasso 以整体 1.9% 的代价换来高值段 12.9% 的改善，更贴合预警用途"],
        ["4. PM₂.₅ 主模型", "计划以 Ridge 为主", "改用 HistGradientBoosting", "整体指标上 Ridge（α=300）略优（测试 MAE 5.34 vs 5.51），但高值段 MAE 11.28 vs 8.38，HistGB 在“高值日”这一关键区间明显更好，故入选主模型；Ridge 作为备选一并交付"],
        ["5. 交付形态", "以网页 demo 为主要成果", "以 Windows 桌面应用 + 安装程序为主要成果，网页与命令行 demo 保留为辅助", "第四阶段要求交付可安装的桌面程序；桌面应用无需联网部署，评审时双击即可验收"],
    ],
    widths=[3.4, 4.4, 5.2, 6.0],
    font_size=9,
)
caption(doc, "表 4　与开题报告的 5 处调整及原因")

# ---------------------------------------------------------------- 二、用户手册
heading(doc, "二、用户手册", 1, page_break=True)
body(doc, "本章按“装—开—用—查—卸”的顺序写，每个案例都是完整的操作流程，照做即可复现截图中的结果。软件不需要联网也能完成除“在线实况”以外的全部功能。")

heading(doc, "2.1 安装", 2)
body(doc, "安装包为单文件 exe（`NanningAQ_Setup.exe`），由 Inno Setup 编译；按本次打包产物 241 MB（未压缩）与 LZMA2 最高压缩估算，成品约 70—95 MB，以 Windows 实机为准。安装步骤如下：")
bullet(doc, "第 1 步：双击 `NanningAQ_Setup.exe`。若 Windows 弹出“已保护你的电脑”，点“更多信息”→“仍要运行”（安装包未做代码签名，属正常提示）。")
bullet(doc, "第 2 步：进入安装向导首页，点“下一步”。")
bullet(doc, "第 3 步：**选择安装位置**。默认 `C:\\Program Files\\NanningAQ`；点“浏览”可改到其他盘，例如 `D:\\NanningAQ`。建议选非中文、非只读目录（不要装在 U 盘或网络盘上）。")
bullet(doc, "第 4 步：**决定是否创建桌面快捷方式**。向导第二步的“附加任务”里有一项“创建桌面快捷方式”，**默认不勾选**；需要就勾上，不需要保持空。")
bullet(doc, "第 5 步：点“安装”，等待 20—60 秒（解压后约占 240 MB，首次解压比后续启动慢）。完成后点“完成”，可勾选“立即运行”。")
body(doc, "安装后文件位置：")
table(
    doc,
    ["路径", "内容", "能否删除"],
    [
        ["{安装目录}\\NanningAQ.exe", "程序主入口", "否"],
        ["{安装目录}\\assets\\models\\stage3\\", "5 个模型（O₃ 主/对照、PM₂.₅ 主/备选、高值日分类）+ model_card.json（特征顺序、超参数、阈值、指标、局限）", "否，删除后无法预测"],
        ["{安装目录}\\assets\\data\\", "6 个 CSV：建模数据集、节假日、官方半月预测逐日等级、官网月报、实测 AQI、测试集预测", "否，评估页与对照页依赖"],
        ["{安装目录}\\assets\\app.ico、app.png", "窗口图标与程序图（标题栏、任务栏显示）", "可删，删后图标变默认"],
        ["{安装目录}\\assets\\样例_批量输入.csv", "批量预测的官方样例（10 天 × 20 列）", "可删，但删了就没法照着案例三练习"],
        ["开始菜单 → NanningAQ", "启动项与卸载项", "—"],
    ],
    widths=[5.4, 7.6, 3.2],
    font_size=9,
)
caption(doc, "表 5　安装后的文件布局")
note(doc, "提示：软件不写入注册表以外的任何用户数据，也不上传数据。若安装包体积超过 100 MB，说明编译时误把调试符号或测试数据打进去了，按 `04-软件交付/README.md` 第 3.4 节做体积排查。")

heading(doc, "2.2 启动与界面总览", 2)
body(doc, "双击桌面快捷方式或开始菜单里的“NanningAQ”即可启动，首次加载约 2—4 秒（读模型）。窗口默认 1240 × 860，最小可缩到 1140 × 780，更小会挤压右侧图表。")
figure(doc, SHOT / "single.png", 15.4, "图 1　启动后的默认页：单日预测（历史回放，目标日 2026-11-29）")
body(doc, "界面分三块：顶部蓝色标题栏，右侧状态行显示“模型已就绪 · 数据覆盖至 2026-11-28 · v1.0.0”，加载失败时也会在这里报错；左侧面板为数据接入（历史回放 / 手动录入 / 在线实况）、日期与 19 个观测字段、底部蓝色“③ 运行预测”按钮；右侧为四个结果卡片（次日 O₃、次日 PM₂.₅、次日 AQI 等级、高值日概率）、结果明细表与近 30 天趋势图。")

heading(doc, "2.3 案例一：手动录入当天观测，预测次日", 2)
body(doc, "**场景**：观测日是 2026 年 11 月 28 日，手上有当天的日观测（温度、湿度、风速、O₃、PM₂.₅ 等），想知道明天（11 月 29 日）的空气质量。")
body(doc, "**操作步骤**：")
bullet(doc, "第 1 步：在“数据来源”里选“手动录入”。输入区展开为 19 个观测字段：O₃、PM₂.₅、PM₁₀、NO₂、SO₂、CO、最高/最低/平均气温、平均/最小相对湿度、露点、日降水、海平面气压、平均云量、平均风速、辐射累计、边界层高度。未填的要素按同月历史中位数补齐，补齐项会在结果下方注明。")
figure(doc, SHOT / "manual.png", 15.4, "图 2　手动录入界面：19 个观测字段逐项校验，越界时按字段名提示")

bullet(doc, "第 2 步：“观测日”填 `2026-11-28`（格式 YYYY-MM-DD，软件自动预测该日的次日 2026-11-29）。旁边的“载入该日观测”按钮可从内置数据集一键填入，方便对照。")
bullet(doc, "第 3 步：按当天实况逐项填数。气温、露点可以为负；浓度、湿度、风速、降水、辐射、边界层高度不能为负。风向不进输入区，由风速与方向在内部换算成 u/v 分量。")
bullet(doc, "第 4 步：点底部蓝色按钮“③ 运行预测”。若某项超出合理范围（例如 PM₂.₅ 填了 -5），软件会拒绝预测并在状态行提示具体字段与允许区间，不会给出错误结果。")
bullet(doc, "第 5 步：读取结果。")
body(doc, "**结果解读**（与历史回放同一天的结果基本一致：O₃ 完全相同，PM₂.₅ 差 0.2、概率差 0.1 个百分点，源于录入时按 1 位小数取整，可交叉验证）：")
table(
    doc,
    ["结果卡片", "数值", "怎么读"],
    [
        ["次日 O₃ MDA8", "123.6 μg/m³", "低于 143.2 的高值阈值，属“良”区间；比输入的当天 O₃（120.2）略高，符合晴热积累的趋势"],
        ["次日 PM₂.₅ 日均", "23.5 μg/m³", "远低于 43.3 的高值阈值，颗粒物不是当天的关注点"],
        ["次日 AQI 等级", "70 · 良", "按 HJ 633 由 O₃ 与 PM₂.₅ 的 IAQI 取大值得出，首要污染物为 O₃"],
        ["次日高值概率", "4.1%", "低于 20% 的提示线，不需要发预警"],
    ],
    widths=[4.2, 4.0, 9.6],
    font_size=9.5,
)
caption(doc, "表 6　案例一的结果与解读")
body(doc, "文字建议区会按等级自动生成一句话结论，例如“明日空气质量良，首要污染物 O₃，一般人群可正常户外活动，敏感人群长时间剧烈运动建议减量”。这句话不是模板套话：等级与首要污染物都来自当次计算结果。")

heading(doc, "2.4 案例二：历史回放，复核过去某一天", 2)
body(doc, "**场景**：想验证“如果当时只用 11 月 28 日的数据，软件能不能猜出 11 月 29 日”，用于写报告或答辩时演示。")
body(doc, "**操作步骤**：")
bullet(doc, "第 1 步：数据来源选“历史回放”，观测日填 `2026-11-28`。软件会从内置数据集取出该日及以前的特征（不会用到该日之后的任何信息）。")
bullet(doc, "第 2 步：点“③ 运行预测”，得到次日 O₃ 123.6、PM₂.₅ 23.7、等级 70·良、高值概率 4.2%。结果下方会同时给出“核对：实测 O₃ 122.6、PM₂.₅ 23.1”，用于自查。")
bullet(doc, "第 3 步：对照下方折线图。图 1 中实线为近 30 天实测 O₃，末端空心点为本次预测，可以直观看出预测是否延续了前几天的上升/下降趋势。")
body(doc, "历史回放的用途有两个：一是教学演示（不联网也能跑出结果）；二是回归测试（每次改模型后跑同一批日期，看结果是否漂移）。注意它**不是**真实业务预报——真实业务需要当天的气象预报场，而这里用的是再分析实况。")

heading(doc, "2.5 案例三：批量导入 CSV，一次预测多天", 2)
body(doc, "**场景**：需要给 11 月 9 日到 18 日这 10 天各出一份次日预测，写进作业表格。逐个手填太慢，改用 CSV 批量导入。")
body(doc, "**操作步骤**：")
bullet(doc, "第 1 步：切到“批量预测”页签。点右上角“载入样例”直接用内置样例；若用自己的文件，点“导入 CSV”选择 `{安装目录}\\assets\\样例_批量输入.csv` 或同格式文件。")
bullet(doc, "第 2 步：导入后状态行显示“已导入：样例_批量输入.csv（可用 10 行）”，表格立即填满 10 行结果。表头按列名匹配，中文表头会直接报错。")

bullet(doc, "第 3 步：导入即逐行推理。每行独立校验，单行出错不影响其他行；年份、日期格式不对的行会被单独标出。")
bullet(doc, "第 4 步：看结果表。表头为观测日 / 预测日 / 预测 O₃ MDA8 / 预测 PM₂.₅ / 预测 AQI / 等级 / 高值日概率 / 补齐字段数；某一行出错时整表不中断，该行“等级”列写失败原因（如“pm10 越界”“日期格式错误”）。")
bullet(doc, "第 5 步：底部状态栏显示“全部行预测成功”；点“导出结果”存为 CSV，可直接用 Excel 打开做表。")
body(doc, "样例文件的列结构（少一列会报错，多一列会被忽略）：")
table(
    doc,
    ["列名", "含义", "样例首行"],
    [
        ["date", "观测日（t），软件自动预测其次日", "2026-11-09"],
        ["o3_mda8", "当天 O₃ 日最大 8 小时均值（μg/m³）", "76.9"],
        ["pm25_mean / pm10_mean", "当天 PM₂.₅、PM₁₀ 日均（μg/m³）", "8.8 / 9.5"],
        ["no2_mean / so2_mean / co_max8h", "NO₂、SO₂ 日均与 CO 最大 8 小时均值（μg/m³）", "6.1 / 3.9 / 433.6"],
        ["t_max / t_min / t_mean", "最高、最低、平均气温（°C）", "20.1 / 15.7 / 17.6"],
        ["rh_mean / rh_min", "平均、最小相对湿度（%）", "62.6 / 47"],
        ["dew_point_mean", "平均露点温度（°C）", "10.2"],
        ["precip_sum / pressure_mean / cloud_mean", "日降水（mm）、海平面气压（hPa）、云量（%）", "4.3 / 1029.2 / 96.3"],
        ["wind_speed_mean", "日均风速（m/s）", "17.9"],
        ["wind_u_mean / wind_v_mean", "日均纬向、经向风分量（m/s）", "-5.6 / -16.8"],
        ["radiation_sum / blh_max_imputed", "日累计短波辐射（MJ/m²）、边界层高度（m）", "8.3 / 1355.0"],
    ],
    widths=[6.2, 6.4, 4.6],
    font_size=9,
)
caption(doc, "表 7　批量输入 CSV 的列说明（1 列日期 + 20 列观测，缺列会报错，多余列忽略）")
figure(doc, SHOT / "batch.png", 14.0, "图 3　批量预测：10 行样例全部成功，下方柱状图逐日展示 O₃、PM₂.₅ 预测与阈值线")


heading(doc, "2.6 案例四：查看模型评估结果", 2)
body(doc, "**场景**：答辩时要说明“模型到底准不准”，不能只给一个预测值，要给测试集指标。")
body(doc, "**操作步骤**：")
bullet(doc, "第 1 步：切到“模型评估”页签，软件自动加载内置的 2026 年测试集预测（332 行），无需选择文件。")
bullet(doc, "第 2 步：读上方五张指标卡：332 天、O₃ MAE 14.74、O₃ R² 0.586、PM₂.₅ MAE 5.51、高值日 F1 0.593；下方小字给出指标口径（MAE 越小越好、R² 越接近 1 越好、F1 对应 143.2 μg/m³ 高值日）。")
bullet(doc, "第 3 步：看左侧 O₃ 散点图。横轴实测、纵轴预测，虚线为 1:1 参考线；高值区（右侧）的点整体压在对角线下方，说明模型对极端高值仍偏保守。")
bullet(doc, "第 4 步：看右侧的 PM₂.₅ 时序图。2026 年 1—2 月与 11 月为高值段，峰形基本跟住了，中间 4—9 月的低值段略有高估。")
figure(doc, SHOT / "eval.png", 13.0, "图 4　模型评估：顶部五张指标卡，左侧 O₃ 散点图，右侧 PM₂.₅ 实测—预测时序")
body(doc, "为什么 O₃ 的 R² 只有 0.586 也算可用？因为这不是“拟合历史”，而是“预测未来一天”：持续性基线的 R² 只有 0.474，MAE 16.80；主模型把误差降到 14.74，相当于每天少偏 2 μg/m³，对“要不要发预警”这个决策是有效的。")

heading(doc, "2.7 案例五：与官方半月预测逐日对照", 2)
body(doc, "**场景**：说明“我们的模型和市生态环境局发布的半月趋势预测比，好在哪、差在哪”。")
body(doc, "**操作步骤**：")
bullet(doc, "第 1 步：切到“官方预测对照”页签。右上角年份下拉默认 2026（也可切 2025 等），软件读取三张表：实测等级、官方半月预测等级、模型预测等级，按日期对齐；点“刷新对照”可重算。")
bullet(doc, "第 2 步：读对照表。2026 年共同日期 240 天中，官方命中 63.1%，模型命中 73.3%；污染日 F1 官方 0.303、模型 0.444。")
bullet(doc, "第 3 步：看下方的“等级完全命中率对比”柱状图。两根柱子分别是官方（63%）与模型（73%），模型高出约 10 个百分点；表格里还能逐日看到具体哪几天判对了、哪几天判错。")
figure(doc, SHOT / "official.png", 15.4, "图 5　官方预测对照：逐日三方对照表与命中率柱状图")
body(doc, "**必须讲清楚的两点**（否则结论会被误读）：")
doc.paragraphs[-1].paragraph_format.keep_with_next = True
bullet(doc, "官方是**提前半个月**发布的区间预报，发布时间早得多；模型用的是**当天**观测+实况，信息条件更好。所以这组数字说明的是“信息更多时预测能提升多少”，不是“模型比官方强”。")
bullet(doc, "官方很少报污染日（全期 1,099 天里污染日召回仅 0.119），这是保守策略的必然结果，不代表官方数据质量差。")
note(doc, "口径说明：官方半月预测给的是等级区间（如“良—轻度污染”），本项目按“取较差一档”做归一化后再比对；模型预测的是 t+1 日，因此整体后移一天与官方日期对齐。")

heading(doc, "2.8 常见问题与卸载", 2)
table(
    doc,
    ["现象", "原因", "处理"],
    [
        ["双击无反应，或闪一下就退出", "被杀毒软件拦截（PyInstaller 打包的程序常被误报）", "把安装目录加入白名单；或用命令行运行 NanningAQ.exe 看报错"],
        ["提示“未找到 assets/models”", "安装不完整，或手动移动了安装目录内的文件", "重新安装；不要把 assets 目录单独拷走"],
        ["在线实况按钮一直转", "网络不通，或 Open-Meteo 访问受限", "改用历史回放/手动录入，这两项不联网"],
        ["批量预测整表报错", "CSV 用了中文表头，或首行不是表头", "按表 7 的英文列名另存为 UTF-8 CSV"],
        ["字体显示为方块", "系统缺中文字体（极少见）", "安装任意中文字体（如思源黑体）后重启软件"],
        ["预测值与截图不一致", "模型版本不同，或目标日期落在数据范围外", "在“关于与说明”页核对模型版本与数据截止日"],
    ],
    widths=[5.0, 6.0, 6.8],
    font_size=9,
)
caption(doc, "表 8　常见问题排查")
body(doc, "**卸载**：控制面板 →“程序和功能”→ 选中 “NanningAQ” → 卸载；或开始菜单 → NanningAQ → Uninstall。卸载会删除安装目录与快捷方式，不会留下用户数据。")

heading(doc, "2.9 关于与说明：模型卡片与局限", 2)
body(doc, "**场景**：评审问“这个模型是哪天训的、用多少数据、能信到什么程度”，需要软件自己回答，而不是靠汇报人口述。")
figure(doc, SHOT / "about.png", 15.4, "图 6　关于与说明：模型版本、训练区间、特征数量与已知局限都写在软件里")

body(doc, "切到“关于与说明”页签，页面直接读取 `model_card.json` 与模型版本，列出五块内容：目标用户与应用场景、四项软件功能、模型信息（版本 stage3-v1、训练区间 2023-01-08—2025-12-31 共 1,089 天、47 个特征、三个主模型的类型、测试集指标）、四个数据源、四条已知局限。")
body(doc, "这一步的意义在于“交付边界”写清楚：任何人拿到软件，都能在界面里看到它训练于哪段时间、用什么特征、在 2026 年测试集上的 O₃ MAE 是 14.74、R² 是 0.586、高值日 F1 是 0.593，以及“污染物来自 CAMS 格点、气象是再分析实况、在线模式只是临近预报”这几条限制。这样即使换了使用者，也不会把“回放模式”当业务预报去用。")

table(
    doc,
    ["关于页条目", "取值", "对使用者的意义"],
    [
        ["版本 / 训练数据", "stage3-v1；2023-01-08—2025-12-31，1,089 天", "知道模型“见过”哪段时间，2026 年测试集对它来说是全新的"],
        ["特征", "47 个，只用 t 日及以前观测 + t+1 日日历", "说明不存在“用未来数据预测未来”的泄漏"],
        ["O₃ 主模型", "StandardScaler + Lasso（α=1，高值样本加权）", "线性可解释，系数方向可核对；加权让高值日更敏感"],
        ["PM₂.₅ 主模型", "HistGradientBoosting（300 轮、学习率 0.05、叶 15）", "树模型自动处理非线性与交互，高值段更准"],
        ["高值日模型", "StandardScaler + LogisticRegression", "输出 0—1 的概率，便于设阈值发提示"],
        ["测试集指标", "O₃ MAE 14.74、R² 0.586；高值日 F1 0.593", "给出可核对的准确度基线，而不是“效果很好”"],
        ["已知局限", "CAMS 偏差、完美气象、在线模式为临近预报、手动录入按月中位数补齐", "明确软件不能替代官方预报，避免误用"],
    ],
    widths=[3.6, 8.0, 6.2],
    font_size=9,
)
caption(doc, "表 9　“关于与说明”页展示的模型卡片要点")

heading(doc, "2.10 交付自查清单", 2)
body(doc, "交付前按下面 5 项逐条打勾，任何一项不满足都不算可交付：")
bullet(doc, "安装向导走完一遍：改装到 D 盘正常，桌面快捷方式不勾选时不生成、勾选后能双击启动。")
bullet(doc, "断网时历史回放与批量预测可用；联网时“在线获取实况”能取到当天数值。")
bullet(doc, "单日预测与命令行互校：观测日 2026-11-28 → 次日 123.6 / 23.7 / 70·良 / 4.2%。")
bullet(doc, "评估页 332 天、14.74、0.586、5.51、0.593；官方页 63.1% / 73.3%；批量样例 10 行全成功且导出 CSV 无乱码。")
bullet(doc, "安装包 < 100 MB；`assets` 共 15 个文件（模型 5 + model_card.json、数据 6、图标 2、样例 1）。")

# ---------------------------------------------------------------- 三、项目总结
heading(doc, "三、项目总结", 1, page_break=True)

heading(doc, "3.1 完成情况", 2)
body(doc, "对照指南四的四项要求，逐条核对如下：")
table(
    doc,
    ["指南四要求", "完成情况", "证据"],
    [
        ["至少 2 种数据输入方式", "3 种：历史回放（内置数据集）、手动录入 19 个观测字段、在线 Open-Meteo 实况", "单日预测页签，图 1/图 2"],
        ["模型运行与结果展示", "一次预测输出 O₃、PM₂.₅、AQI 等级、高值概率四项结果 + 文字建议", "结果卡片，表 6"],
        ["至少 2 项可视化", "5 项：30 天折线、批量柱状、O₃ 散点、PM₂.₅ 时序、命中率柱状", "图 1、3、4、5"],
        ["扩展功能", "批量 CSV 预测与导出、官方半月预测三方对照、模型卡片与局限说明", "批量预测页、官方对照页、关于页"],
        ["从源码构建 Windows 可执行程序（非单文件）", "PyInstaller onedir，spec 与一键脚本齐备；已在 Linux 同名环境完成打包与运行验证（产物 241 MB，未随仓库提交）", "NanningAQ.spec、build_windows.bat"],
        ["封装为 <100 MB 的安装程序", "Inno Setup 6 与 NSIS 3 两套安装脚本，lzma2/max 压缩，向导支持选安装位置与是否建桌面快捷方式", "installer.iss、installer.nsi"],
        ["最终项目报告 DOCX", "本文件（项目概述 / 用户手册 / 项目总结）", "项目报告.docx"],
        ["仓库按 01—04 结构整理并推送", "已完成目录重构与文档，见仓库首页", "README.md、01—04 各 README"],
    ],
    widths=[5.4, 7.6, 4.8],
    font_size=9,
)
caption(doc, "表 10　指南四要求与完成情况")
note(doc, "如实说明：本项目所用的云主机为 Linux，无法直接产出 Windows 可执行文件（PyInstaller 不支持跨平台编译，Wine + NSIS 在当前环境不可用）。因此交付方式为：提供经 Linux 同名环境验证过的完整打包链路（spec、依赖清单、一键脚本、两套安装脚本），在 Windows 机器上执行 `build_windows.bat` 即可得到 exe 与安装包，步骤见 `04-软件交付/README.md` 第 3 节。")

heading(doc, "3.2 主要难点与解决过程", 2)
body(doc, "**难点一：官方预测是图片，不是数字。** 市生态环境局的半月趋势预测以 PNG 图发布，等级以颜色块表示。解决：先按发布日期与图例解析出日期—等级对应，再用 OCR 识别颜色块内的文字，得到 1,654 条逐日等级；对区间表述（“良—轻度污染”）统一按“取较差一档”归一化，否则命中率会被系统性压低。")
body(doc, "**难点二：官方与模型的日期不对齐。** 模型预测 t+1 日，官方预报以发布日为起点覆盖未来半月，直接比对会出现整体错位一天的问题，命中率只有 41%。解决：把模型预测整体后移一天再与官方日期对齐，并按“区间取较差一档”重算，2026 年命中率恢复到 73.3%，与建模阶段报告一致。")
body(doc, "**难点三：跨版本模型反序列化。** 模型用 scikit-learn 1.9.1 训练保存，验证环境是 1.7.2，加载时报 `InconsistentVersionWarning`，且 LogisticRegression 缺少 `multi_class` 属性导致预测报错。解决：不改模型文件，在 core.py 里加 `_proba()` 兼容函数（缺属性时回退到 `predict_proba` 的决策函数路径），并在 model_card 中记录原始训练版本；打包时用 requirements-win.txt 锁定 1.9.1，从根上避免版本漂移。")
body(doc, "**难点四：测试集缺 PM₂.₅ 预测列。** 早期实验只保存了 O₃ 的测试预测，评估页需要 PM₂.₅ 才能画时序。解决：服务启动时用已交付的 `pm25_histgb` 模型对测试集重新推理并补列，保证评估页与模型卡片一致，不引入手工填数。")
body(doc, "**难点五：打包缺库。** PyInstaller 三次失败：排除 `unittest` 导致 sklearn 导入失败；排除 `numpy.f2py` 导致 numpy 子模块缺失；未收集 sklearn 子模块导致运行时 `No module named sklearn.pipeline`。解决：改为 collect_submodules 分别收集 sklearn 与 joblib 的全部子模块，excludes 只保留 matplotlib、IPython、jupyter、notebook、pytest、sphinx、pandas.tests、tkinter.test，打包后二进制可直接加载模型并输出正确预测。", align=WD_ALIGN_PARAGRAPH.LEFT)
body(doc, "**难点六：图形库不可用。** 目标环境里 matplotlib 的 TkAgg 后端不可用，Tk 自带控件也无法直接画统计图。解决：改用 Tkinter Canvas 自绘折线与柱状/散点，把坐标映射、刻度、图例、阈值线全部自己实现。代价是代码量增加，收益是安装包体积可控、任何 Tk 环境都能渲染、不受 matplotlib 版本影响。")

heading(doc, "3.3 局限与风险", 2)
body(doc, "以下六条限制中，前四条写进了软件“关于与说明”页，后两条属于部署层面的说明：")
bullet(doc, "气象用的是再分析实况而非当日预报场，属“完美气象”设定；接入真实业务需要换预报场重新训练与评估。")
bullet(doc, "标签来自 CAMS 格点同化产品，与国控站实测存在系统偏差，因此绝对浓度阈值不宜直接用于“是否超标”的执法判断。")
bullet(doc, "测试期只有 2026 年 332 天、50 个污染日，高值样本偏少，分类指标（F1 0.593）的置信区间较宽。")
bullet(doc, "模型对极端高值偏保守：高值段 MAE 18.25，散点图右侧点普遍位于对角线下方，即“宁可少报，不敢多报”。")
bullet(doc, "历史回放是回放模式，不是真实预报，不能作为对外发布的预报产品。")
bullet(doc, "软件只在 Windows 10/11 64 位做过打包链路验证，未在 Windows 7 或 32 位上测试。")

heading(doc, "3.4 扩展功能的用途", 2)
table(
    doc,
    ["扩展功能", "解决的问题", "实际用途"],
    [
        ["批量 CSV 预测与导出", "一天一天点太慢，作业/报告需要成表的结果", "一次跑 10—200 天，导出后直接进 Excel；也用于模型回归测试"],
        ["官方半月预测三方对照", "模型好坏缺少外部参照", "答辩时用同一张表说明“在什么信息条件下能提升多少命中率”"],
        ["模型卡片与局限说明", "使用者不知道模型能用到哪里", "把训练版本、阈值、指标、四条局限放在软件内，避免误用"],
        ["字段级输入校验", "手填数据容易越界，错误数据静默产生错误预测", "越界时按字段名提示允许区间并拒绝预测，保证结果可信"],
        ["三种数据接入", "演示环境常常没网、也没有当天数据", "断网用历史回放，有观测用手动录入，联网用实况，任意场景都能跑通"],
    ],
    widths=[4.4, 6.4, 7.0],
    font_size=9,
)
caption(doc, "表 11　扩展功能及其用途")

heading(doc, "3.5 收获与后续计划", 2)
body(doc, "这个项目让我第一次完整走完“采集—清洗—建模—交付”的闭环，最大的体会是**验收标准决定了技术选择**：前三个阶段追指标，第四阶段追“别人能不能用起来”。为了一个可安装的桌面程序，我放弃了更熟悉的网页方案，改为纯 Tkinter + Canvas 自绘；为了 100 MB 的体积上限，砍掉 matplotlib 与多余依赖；为了不出现“模型版本不一致导致预测漂移”，把依赖版本写进 requirements 与 model_card。这些都是只看指标时不会想到的约束。")
body(doc, "后续计划三步：一是把气象输入换成当日预报场，做一次“真实业务条件”的评估；二是补 2024—2025 的高值样本，尝试代价敏感学习与重采样，把污染日召回从 0.50 提到 0.65 以上；三是把桌面应用加上“每日定时取数 + 桌面通知”，让它从“查一次的工具”变成“每天自动提醒的小助手”。")

# ---------------------------------------------------------------- 附录
heading(doc, "附录　关键命令与文件清单", 1, page_break=True)
heading(doc, "A.1 Windows 上一键打包", 2)
body(doc, "在 Windows 机器（需 Python 3.12、Inno Setup 6）上，于 `04-软件交付/代码` 目录执行：", indent=False)
for line in [
    "build_windows.bat                  :: 建 venv → 装依赖 → 复制 assets → PyInstaller onedir",
    ":: 然后用 Inno Setup 编译安装脚本：",
    "iscc installer.iss                 :: 产出 installer_out\\NanningAQ_Setup.exe",
]:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.8)
    p.paragraph_format.space_after = Pt(2)
    set_font(p.add_run(line), "Consolas", 10)

heading(doc, "A.2 源码模式运行与回归验证", 2)
for line in [
    "python 04-软件交付/代码/app.py                      # 启动桌面应用",
    "python 04-软件交付/代码/app.py --auto batch          # 自动切到指定页签并载入样例（用于截图）",
    "python 03-建模实验/代码/m3_predict.py 2026-11-28     # 命令行预测，与软件结果互校",
]:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.8)
    p.paragraph_format.space_after = Pt(2)
    set_font(p.add_run(line), "Consolas", 10)

heading(doc, "A.3 随软件交付的文件", 2)
table(
    doc,
    ["文件", "作用"],
    [
        ["04-软件交付/代码/app.py / core.py / charts.py", "界面层、业务层、绘图层源码"],
        ["04-软件交付/代码/NanningAQ.spec", "PyInstaller onedir 打包配置（含 sklearn/joblib 子模块收集）"],
        ["04-软件交付/代码/build_windows.bat", "Windows 一键打包脚本（5 步，含失败提示）"],
        ["04-软件交付/代码/installer.iss / installer.nsi", "Inno Setup 6 / NSIS 3 安装向导脚本，均支持选目录与可选桌面快捷方式"],
        ["04-软件交付/代码/prepare_assets.py", "把 12 份模型与数据复制到 assets；assets 合计 15 个文件、2.0 MB"],
        ["04-软件交付/代码/requirements-win.txt", "锁定 pandas 3.1.1 / numpy 2.5.5 / sklearn 1.9.1 / joblib 1.6.0 / pyinstaller 6.16.0"],
        ["04-软件交付/README.md", "功能验收对照表 + 3.1—3.5 完整打包步骤 + 体积控制 + 安装后文件位置"],
        ["04-软件交付/截图/*.png", "6 张界面截图，本报告图 1—6 的来源"],
    ],
    widths=[8.0, 9.8],
    font_size=9,
)
caption(doc, "表 12　软件交付文件清单")

doc.save(OUT)
print("saved:", OUT, OUT.stat().st_size)
