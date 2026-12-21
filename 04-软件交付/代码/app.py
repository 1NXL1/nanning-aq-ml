"""南宁市空气质量次日预测与高值日识别系统 —— Windows 桌面应用（Tkinter）。

功能
----
1. 数据接入：历史回放 / 手动录入当日观测 / 在线获取 Open-Meteo 实况（三种方式）；
2. 模型运行：加载指南三保存的 5 个模型，输出次日 O₃ MDA8、PM2.5、AQI 等级与高值日概率；
3. 可视化：近 30 天实测与次日预测、批量预测柱状图、测试集预测—实测散点、PM2.5 时序、
   官方对照等级命中率（共 5 项，均由应用读取的数据或运行结果生成）；
4. 扩展功能：批量 CSV 预测与导出、官方半月预测三方对照、模型卡片与局限说明。

源码运行：python app.py
打包后：双击安装目录下的 NanningAQ.exe
"""
from __future__ import annotations

import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charts import ChartCanvas
from core import (APP_TITLE, APP_VERSION, FIELD_LABELS, GRADE_ADVICE, AQService, PredictionResult)

PRIMARY = "#165DFF"
ACCENT = "#FF7D00"
BG = "#F4F6FA"
CARD = "#FFFFFF"
TEXT = "#1F2329"
MUTED = "#86909C"
OK = "#00B42A"
WARN = "#FF7D00"
BAD = "#F53F3F"
FONT = "Microsoft YaHei UI"

SHORT_LABELS = {
    "o3_mda8": ("O₃ 8h 最大", "μg/m³"), "o3_mean": ("O₃ 日均", "μg/m³"),
    "pm25_mean": ("PM2.5 日均", "μg/m³"), "pm10_mean": ("PM10 日均", "μg/m³"),
    "no2_mean": ("NO₂ 日均", "μg/m³"), "so2_mean": ("SO₂ 日均", "μg/m³"),
    "co_max8h": ("CO 8h 最大", "μg/m³"), "t_max": ("最高气温", "°C"),
    "t_min": ("最低气温", "°C"), "t_mean": ("平均气温", "°C"),
    "rh_mean": ("平均湿度", "%"), "rh_min": ("最小湿度", "%"),
    "dew_point_mean": ("露点温度", "°C"), "precip_sum": ("日降水量", "mm"),
    "pressure_mean": ("海平面气压", "hPa"), "cloud_mean": ("平均云量", "%"),
    "wind_speed_mean": ("平均风速", "m/s"), "radiation_sum": ("辐射累计", "MJ/m²"),
    "blh_max_imputed": ("边界层高度", "m"),
}

MANUAL_FIELDS = ["o3_mda8", "o3_mean", "pm25_mean", "pm10_mean", "no2_mean", "so2_mean", "co_max8h",
                 "t_max", "t_min", "t_mean", "rh_mean", "rh_min", "dew_point_mean", "precip_sum",
                 "pressure_mean", "cloud_mean", "wind_speed_mean", "radiation_sum", "blh_max_imputed"]


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_TITLE} v{APP_VERSION}")
        self.configure(bg=BG)
        self.geometry("1240x860")
        self.minsize(1140, 780)
        self._set_icon()
        self.service: AQService | None = None
        self.last_result: PredictionResult | None = None
        self.batch_df: pd.DataFrame | None = None
        self.date_var = tk.StringVar()
        self.mode_var = tk.StringVar(value="replay")
        self.year_var = tk.StringVar(value="2026")
        self.entries: dict[str, ttk.Entry] = {}
        self._style()
        self._header()
        self._tabs()
        self.after(60, self._load)

    # ------------------------------------------------------------------ 外观
    def _set_icon(self):
        for name in ("app.ico", "assets/app.ico"):
            p = Path(__file__).resolve().parent / name
            try:
                if p.exists():
                    self.iconbitmap(default=str(p))
                    break
            except Exception:
                pass

    def _style(self):
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure("TFrame", background=BG)
        st.configure("Card.TFrame", background=CARD)
        st.configure("TLabel", background=BG, foreground=TEXT, font=(FONT, 10))
        st.configure("Card.TLabel", background=CARD, foreground=TEXT, font=(FONT, 10))
        st.configure("H1.TLabel", background=PRIMARY, foreground="#FFFFFF", font=(FONT, 16, "bold"))
        st.configure("H2.TLabel", background=PRIMARY, foreground="#DCE6FF", font=(FONT, 10))
        st.configure("Section.TLabel", background=CARD, foreground=TEXT, font=(FONT, 11, "bold"))
        st.configure("Muted.TLabel", background=CARD, foreground=MUTED, font=(FONT, 9))
        st.configure("TNotebook", background=BG, borderwidth=0)
        st.configure("TNotebook.Tab", font=(FONT, 10), padding=(18, 9))
        st.map("TNotebook.Tab", background=[("selected", CARD)], foreground=[("selected", PRIMARY)])
        st.configure("Primary.TButton", font=(FONT, 10, "bold"), padding=(16, 9),
                     background=PRIMARY, foreground="#FFFFFF", borderwidth=0)
        st.map("Primary.TButton", background=[("active", "#0E42D2"), ("disabled", "#A9C0FF")])
        st.configure("Ghost.TButton", font=(FONT, 9), padding=(10, 6))
        st.configure("TRadiobutton", background=CARD, font=(FONT, 10))
        st.configure("Treeview", font=(FONT, 9), rowheight=26, background=CARD,
                     fieldbackground=CARD, borderwidth=0)
        st.configure("Treeview.Heading", font=(FONT, 9, "bold"), background="#EEF3FF")
        st.configure("TEntry", padding=4)

    def _header(self):
        bar = tk.Frame(self, bg=PRIMARY, height=70)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        left = tk.Frame(bar, bg=PRIMARY)
        left.pack(side="left", padx=22, pady=10)
        ttk.Label(left, text=APP_TITLE, style="H1.TLabel").pack(anchor="w")
        ttk.Label(left, text="O₃ / PM₂.₅ 次日预测 · 高值日识别 · 官方预测对照",
                  style="H2.TLabel").pack(anchor="w", pady=(2, 0))
        self.status_var = tk.StringVar(value="正在加载模型与数据…")
        tk.Label(bar, textvariable=self.status_var, bg=PRIMARY, fg="#E8F0FF", font=(FONT, 9)
                 ).pack(side="right", padx=22)

    def _tabs(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=14, pady=12)
        self.tab_single = ttk.Frame(self.nb)
        self.tab_batch = ttk.Frame(self.nb)
        self.tab_eval = ttk.Frame(self.nb)
        self.tab_official = ttk.Frame(self.nb)
        self.tab_about = ttk.Frame(self.nb)
        for t, name in [(self.tab_single, "  单日预测  "), (self.tab_batch, "  批量预测  "),
                        (self.tab_eval, "  模型评估  "), (self.tab_official, "  官方预测对照  "),
                        (self.tab_about, "  关于与说明  ")]:
            self.nb.add(t, text=name)
        self._build_single()
        self._build_batch()
        self._build_eval()
        self._build_official()
        self._build_about()

    # ------------------------------------------------------------------ 加载
    def _load(self):
        try:
            self.service = AQService()
            self.date_var.set(self.service.last_data_date())
            self.status_var.set(f"模型已就绪 · 数据覆盖至 {self.service.last_data_date()} · v{APP_VERSION}")
            self._prefill()
            self._refresh_eval()
            self._refresh_official()
            self._refresh_about()
            self.trend.clear("运行“单日预测”后显示近 30 天实测与次日预测")
            self._auto = None
            argv = sys.argv[1:]
            if "--auto" in argv:
                self._auto = argv[argv.index("--auto") + 1]
                self.after(1800, lambda: self._automate(self._auto))
        except Exception as e:
            self.status_var.set("加载失败")
            messagebox.showerror("启动失败", f"模型或数据加载失败：\n{e}")

    # ------------------------------------------------------------------ 单日
    def _build_single(self):
        wrap = ttk.Frame(self.tab_single)
        wrap.pack(fill="both", expand=True, padx=6, pady=6)
        left = ttk.Frame(wrap, style="Card.TFrame", width=432)
        left.pack(side="left", fill="y", padx=(0, 12))
        left.pack_propagate(False)
        ttk.Label(left, text="① 数据接入", style="Section.TLabel").pack(anchor="w", padx=18, pady=(16, 2))
        ttk.Label(left, text="三种输入方式，特征口径与训练时一致", style="Muted.TLabel").pack(anchor="w", padx=18)

        modes = ttk.Frame(left, style="Card.TFrame")
        modes.pack(fill="x", padx=18, pady=8)
        for val, txt in [("replay", "历史回放（内置数据集，与训练同口径）"),
                         ("manual", "手动录入当日观测（可只填部分要素）"),
                         ("live", "在线获取 Open-Meteo 实况（需联网）")]:
            ttk.Radiobutton(modes, text=txt, value=val, variable=self.mode_var,
                            command=self._on_mode).pack(anchor="w", pady=1)

        row = ttk.Frame(left, style="Card.TFrame")
        row.pack(fill="x", padx=18, pady=(4, 2))
        ttk.Label(row, text="观测日", style="Card.TLabel").pack(side="left")
        ttk.Entry(row, textvariable=self.date_var, width=13).pack(side="left", padx=8)
        ttk.Button(row, text="载入该日观测", style="Ghost.TButton", command=self._prefill).pack(side="left")
        ttk.Label(left, text="格式 YYYY-MM-DD，预测对象为该日的次日", style="Muted.TLabel").pack(anchor="w", padx=18)

        self.manual_box = ttk.Frame(left, style="Card.TFrame")
        self.manual_box.pack(fill="x", padx=18, pady=8)
        ttk.Label(self.manual_box, text="② 当日观测值（μg/m³、°C、%、mm、hPa、m/s、MJ/m²）",
                  style="Muted.TLabel").pack(anchor="w")
        grid = ttk.Frame(self.manual_box, style="Card.TFrame")
        grid.pack(fill="x", pady=4)
        for i, key in enumerate(MANUAL_FIELDS):
            r, c = divmod(i, 3)
            card = ttk.Frame(grid, style="Card.TFrame")
            card.grid(row=r, column=c, sticky="ew", padx=2, pady=3)
            grid.columnconfigure(c, weight=1)
            name, unit = SHORT_LABELS.get(key, FIELD_LABELS[key])
            ttk.Label(card, text=f"{name} ({unit})", style="Muted.TLabel",
                      wraplength=132, justify="left").pack(anchor="w")
            e = ttk.Entry(card, width=10)
            e.pack(fill="x")
            self.entries[key] = e

        btns = ttk.Frame(left, style="Card.TFrame")
        btns.pack(fill="x", padx=18, pady=(6, 4))
        self.run_btn = ttk.Button(btns, text="③ 运行预测", style="Primary.TButton", command=self._run)
        self.run_btn.pack(fill="x")
        self.src_label = ttk.Label(left, text="", style="Muted.TLabel", wraplength=390, justify="left")
        self.src_label.pack(anchor="w", padx=18, pady=(2, 12))

        right = ttk.Frame(wrap)
        right.pack(side="left", fill="both", expand=True)
        cards = ttk.Frame(right, style="Card.TFrame")
        cards.pack(fill="x")
        self.metric_vars = {}
        for i, (key, cap) in enumerate([("o3", "次日 O₃ MDA8（μg/m³）"), ("pm25", "次日 PM2.5 日均（μg/m³）"),
                                        ("aqi", "预测 AQI / 等级"), ("prob", "高值日概率（阈值 0.5）")]):
            c = ttk.Frame(cards, style="Card.TFrame")
            c.grid(row=0, column=i, sticky="ew", padx=6, pady=10)
            cards.columnconfigure(i, weight=1)
            v = tk.StringVar(value="—")
            self.metric_vars[key] = v
            tk.Label(c, textvariable=v, bg=CARD, fg=TEXT, font=(FONT, 19, "bold")).pack(anchor="w", padx=14)
            ttk.Label(c, text=cap, style="Muted.TLabel").pack(anchor="w", padx=14)

        self.advice_var = tk.StringVar(value="运行预测后，这里给出结果含义与健康建议。")
        tk.Label(right, textvariable=self.advice_var, bg="#EEF4FF", fg="#0E42D2", font=(FONT, 10),
                 justify="left", anchor="w", padx=14, pady=10, wraplength=700).pack(fill="x", pady=(10, 8))

        table = ttk.Frame(right, style="Card.TFrame")
        table.pack(fill="x")
        ttk.Label(table, text="结果明细与含义", style="Section.TLabel").pack(anchor="w", padx=12, pady=(8, 4))
        self.res_table = ttk.Treeview(table, columns=("k", "v", "m"), show="headings", height=4)
        for col, txt, w in [("k", "指标", 155), ("v", "数值", 135), ("m", "含义", 520)]:
            self.res_table.heading(col, text=txt)
            self.res_table.column(col, width=w, anchor="w")
        self.res_table.pack(fill="x", padx=12, pady=(0, 8))

        self.tip_var = tk.StringVar(value="")
        tk.Label(right, textvariable=self.tip_var, bg=BG, fg=WARN, font=(FONT, 9), justify="left",
                 anchor="w", wraplength=740).pack(fill="x", pady=(0, 6))

        self.trend = ChartCanvas(right, height=250)
        self.trend.pack(fill="both", expand=True)
        self._on_mode()

    def _automate(self, kind: str):
        """演示/自动截图用：按参数切换到对应功能并执行一次。"""
        try:
            if kind == "single":
                self.nb.select(self.tab_single)
                self.mode_var.set("replay")
                self._on_mode()
                self.date_var.set("2026-11-28")
                self._run()
            elif kind == "manual":
                self.nb.select(self.tab_single)
                self.date_var.set("2026-11-28")
                self.mode_var.set("manual")
                self._prefill()
                self._run()
            elif kind == "batch":
                self.nb.select(self.tab_batch)
                self._sample()
            elif kind == "eval":
                self.nb.select(self.tab_eval)
            elif kind == "official":
                self.nb.select(self.tab_official)
                self.year_var.set("2026")
                self._refresh_official()
            elif kind == "about":
                self.nb.select(self.tab_about)
        except Exception as e:
            print("automate failed:", e)

    def _on_mode(self):
        state = "normal" if self.mode_var.get() == "manual" else "disabled"
        for e in self.entries.values():
            e.configure(state=state)
        if self.mode_var.get() == "live":
            self.run_btn.configure(text="③ 获取在线实况并预测")
            self.src_label.configure(text="自动拉取最近两天逐小时空气质量与气象，汇总为最近完整日。")
        else:
            self.run_btn.configure(text="③ 运行预测")
            self.src_label.configure(text="")

    def _overrides(self) -> dict[str, float]:
        out = {}
        for k, e in self.entries.items():
            txt = e.get().strip()
            if txt:
                try:
                    out[k] = float(txt)
                except ValueError:
                    raise ValueError(f"“{FIELD_LABELS[k][0]}”填写的内容不是数值：{txt}")
        return out

    def _prefill(self):
        if not self.service:
            return
        try:
            day = pd.Timestamp(self.date_var.get().strip())
        except Exception:
            return
        vals = self.service.df.loc[day] if day in self.service.df.index else self.service.month_median(day.month)
        for k, e in self.entries.items():
            v = vals.get(k, np.nan)
            e.configure(state="normal")
            e.delete(0, tk.END)
            if pd.notna(v):
                e.insert(0, f"{float(v):.1f}")
        self._on_mode()

    def _run(self):
        if not self.service:
            return
        mode = self.mode_var.get()
        try:
            if mode == "live":
                obs, vals, meta = self.service.fetch_live()
                self.date_var.set(obs)
                for k, e in self.entries.items():
                    e.delete(0, tk.END)
                    if k in vals:
                        e.insert(0, f"{vals[k]:.1f}")
                res = self.service.predict(obs, vals, source="live")
                self.src_label.configure(text=f"来源：{meta['数据来源']}；覆盖 {meta['覆盖时段']}"
                                             f"（{meta['小时数']} 小时）")
            elif mode == "manual":
                res = self.service.predict(self.date_var.get().strip(), self._overrides(), source="manual")
                self.src_label.configure(text="来源：手动录入，滞后项由内置历史序列重算")
            else:
                res = self.service.predict(self.date_var.get().strip(), None, source="replay")
                self.src_label.configure(text="来源：内置建模数据集（与训练完全同口径）")
        except Exception as e:
            messagebox.showerror("预测失败", str(e))
            return
        self.last_result = res
        self._show(res)

    def _show(self, res: PredictionResult):
        self.metric_vars["o3"].set(f"{res.o3:.1f}")
        self.metric_vars["pm25"].set(f"{res.pm25:.1f}")
        self.metric_vars["aqi"].set(f"{res.aqi:.0f} · {res.等级}")
        self.metric_vars["prob"].set(f"{res.高值日概率:.1%}")
        line = f"观测日 {res.obs_date} → 预测日 {res.target_date}｜{res.来源}\n{self.service.suggestion(res)}"
        if res.实测_o3 is not None:
            line += (f"\n核对：实测 O₃ {res.实测_o3:.1f} μg/m³、PM2.5 {res.实测_pm25:.1f} μg/m³"
                     f"（用于验证，正式业务可关闭）")
        self.advice_var.set(line)
        for iid in self.res_table.get_children():
            self.res_table.delete(iid)
        for k, v, m in res.rows():
            self.res_table.insert("", "end", values=(k, v, m))
        self.tip_var.set("⚠ " + "；".join(res.提示) if res.提示 else "")
        self._draw_trend(res)

    def _draw_trend(self, res: PredictionResult):
        sub = self.service.aqi_df.loc[:pd.Timestamp(res.obs_date)].tail(30)
        xs = [f"{d:%m-%d}" for d in sub.index]
        o3 = [float(v) if pd.notna(v) else None for v in sub["o3_8h"]]
        pm = [float(v) if pd.notna(v) else None for v in sub["pm25"]]
        xs += [f"{pd.Timestamp(res.target_date):%m-%d}"]
        o3 += [res.o3]
        pm += [res.pm25]
        idx = len(xs) - 1
        self.trend.line(
            xs,
            [("实测 O₃ MDA8", o3, PRIMARY, "solid"), ("实测 PM2.5 日均", pm, ACCENT, "solid")],
            hlines=[(143.2, "O₃ 高值日阈值 143.2 μg/m³", PRIMARY, "dash"),
                    (75, "PM2.5 二级标准 75 μg/m³", ACCENT, "dot")],
            markers=[(idx, res.o3, PRIMARY, "star", f"次日O₃预测 {res.o3:.1f}"),
                     (idx, res.pm25, ACCENT, "star", "次日PM2.5")],
            title="近 30 天实测浓度与次日预测（横轴：日期；纵轴：浓度 μg/m³）",
            xlabel="日期（月-日）", ylabel="浓度（μg/m³）",
        )

    # ------------------------------------------------------------------ 批量
    def _build_batch(self):
        wrap = ttk.Frame(self.tab_batch)
        wrap.pack(fill="both", expand=True, padx=6, pady=6)
        bar = ttk.Frame(wrap, style="Card.TFrame")
        bar.pack(fill="x")
        ttk.Label(bar, text="批量预测（扩展功能）：导入 CSV，逐行预测并导出结果",
                  style="Section.TLabel").pack(side="left", padx=14, pady=10)
        ttk.Button(bar, text="载入样例", style="Ghost.TButton", command=self._sample).pack(side="right", padx=6)
        ttk.Button(bar, text="导出结果", style="Ghost.TButton", command=self._export).pack(side="right", padx=6)
        ttk.Button(bar, text="导入 CSV", style="Primary.TButton", command=self._import).pack(side="right", padx=6)
        self.batch_path = tk.StringVar(value="未导入文件。CSV 至少包含 date 列（YYYY-MM-DD），其余列可填当日观测值。")
        ttk.Label(wrap, textvariable=self.batch_path, style="Muted.TLabel", background=BG
                  ).pack(fill="x", padx=4, pady=(6, 4))

        box = ttk.Frame(wrap, style="Card.TFrame")
        box.pack(fill="both", expand=True)
        cols = ("观测日", "预测日", "预测_O3_MDA8", "预测_PM25", "预测_AQI", "等级", "高值日概率", "补齐字段数")
        self.batch_table = ttk.Treeview(box, columns=cols, show="headings", height=8)
        for c in cols:
            self.batch_table.heading(c, text=c)
            self.batch_table.column(c, width=106, anchor="center")
        self.batch_table.pack(fill="both", expand=True, padx=8, pady=6)

        self.batch_msg = tk.StringVar(value="")
        tk.Label(wrap, textvariable=self.batch_msg, bg=BG, fg=WARN, justify="left", anchor="w",
                 wraplength=1120, font=(FONT, 9)).pack(fill="x", pady=(2, 2))
        self.batch_chart = ChartCanvas(wrap, height=200)
        self.batch_chart.pack(fill="x", pady=(0, 4))

    def _import(self):
        p = filedialog.askopenfilename(title="选择批量预测 CSV",
                                      filetypes=[("CSV 文件", "*.csv"), ("所有文件", "*.*")])
        if p:
            self._run_batch(p)

    def _sample(self):
        cands = [Path(__file__).resolve().parent / "assets" / "样例_批量输入.csv",
                 Path(__file__).resolve().parents[2] / "04-软件交付" / "代码" / "assets" / "样例_批量输入.csv"]
        for p in cands:
            if p.exists():
                self._run_batch(str(p))
                return
        messagebox.showinfo("样例不存在", "未找到样例文件 样例_批量输入.csv")

    def _run_batch(self, path: str):
        if not self.service:
            return
        try:
            df, errs = self.service.predict_batch(path)
        except Exception as e:
            messagebox.showerror("导入失败", str(e))
            self.batch_msg.set(f"✗ {e}")
            return
        self.batch_df = df
        self.batch_path.set(f"已导入：{Path(path).name}（可用 {len(df)} 行）")
        for iid in self.batch_table.get_children():
            self.batch_table.delete(iid)
        for _, r in df.iterrows():
            self.batch_table.insert("", "end", values=(
                r["观测日"], r["预测日"], f"{r['预测_O3_MDA8']:.1f}", f"{r['预测_PM25']:.1f}",
                f"{r['预测_AQI']:.0f}", r["等级"], f"{r['高值日概率']:.1%}", int(r["补齐字段数"])))
        if errs:
            self.batch_msg.set(f"⚠ 发现 {len(errs)} 处问题：" + "；".join(errs[:5]) + ("……" if len(errs) > 5 else ""))
        else:
            self.batch_msg.set("✓ 全部行预测成功")
        self._draw_batch()

    def _draw_batch(self):
        d = self.batch_df
        if d is None or d.empty:
            self.batch_chart.clear("导入 CSV 或载入样例后显示批量预测图表")
            return
        self.batch_chart.bars(
            [str(x)[5:] for x in d["观测日"]],
            [("预测 O₃ MDA8（μg/m³）", list(d["预测_O3_MDA8"]), PRIMARY),
             ("预测 PM2.5 日均（μg/m³）", list(d["预测_PM25"]), ACCENT)],
            hlines=[(143.2, "O₃ 高值日阈值 143.2", PRIMARY)],
            title="批量预测结果（横轴：观测日；纵轴：预测浓度 μg/m³）",
            xlabel="观测日（月-日）", ylabel="浓度（μg/m³）",
        )

    def _export(self):
        if self.batch_df is None or self.batch_df.empty:
            messagebox.showinfo("无结果", "请先导入 CSV 并完成批量预测")
            return
        p = filedialog.asksaveasfilename(title="导出批量预测结果", defaultextension=".csv",
                                        initialfile="批量预测结果.csv", filetypes=[("CSV 文件", "*.csv")])
        if p:
            self.batch_df.to_csv(p, index=False, encoding="utf-8-sig")
            messagebox.showinfo("已导出", f"结果已保存到：\n{p}")

    # ------------------------------------------------------------------ 评估
    def _build_eval(self):
        wrap = ttk.Frame(self.tab_eval)
        wrap.pack(fill="both", expand=True, padx=6, pady=6)
        head = ttk.Frame(wrap, style="Card.TFrame")
        head.pack(fill="x")
        ttk.Label(head, text="模型评估：2026 年测试集（未参与训练与调参）",
                  style="Section.TLabel").pack(side="left", padx=14, pady=10)
        self.eval_vars = {k: tk.StringVar(value="—") for k in ("n", "mae", "r2", "pm25_mae", "hit")}
        cards = ttk.Frame(wrap, style="Card.TFrame")
        cards.pack(fill="x", pady=(8, 0))
        for i, (k, cap) in enumerate([("n", "测试样本（天）"), ("mae", "O₃ MAE（μg/m³）"),
                                      ("r2", "O₃ 决定系数 R²"), ("pm25_mae", "PM2.5 MAE（μg/m³）"),
                                      ("hit", "高值日 F1")]):
            c = ttk.Frame(cards, style="Card.TFrame")
            c.grid(row=0, column=i, sticky="ew", padx=6)
            cards.columnconfigure(i, weight=1)
            tk.Label(c, textvariable=self.eval_vars[k], bg=CARD, fg=TEXT, font=(FONT, 17, "bold")
                     ).pack(anchor="w", padx=14, pady=(10, 0))
            ttk.Label(c, text=cap, style="Muted.TLabel").pack(anchor="w", padx=14, pady=(0, 10))
        ttk.Label(wrap, text="MAE 越小越好，R² 越接近 1 越好；F1 为 O₃ 超过 143.2 μg/m³ 高值日的调和平均。",
                  style="Muted.TLabel", background=BG).pack(anchor="w", padx=8, pady=(6, 2))

        charts = ttk.Frame(wrap, style="Card.TFrame")
        charts.pack(fill="both", expand=True)
        charts.columnconfigure(0, weight=1)
        charts.columnconfigure(1, weight=1)
        charts.rowconfigure(0, weight=1)
        self.eval_scatter = ChartCanvas(charts, height=280)
        self.eval_scatter.grid(row=0, column=0, sticky="nsew", padx=(4, 2), pady=4)
        self.eval_series = ChartCanvas(charts, height=280)
        self.eval_series.grid(row=0, column=1, sticky="nsew", padx=(2, 4), pady=4)

    def _refresh_eval(self):
        if not self.service:
            return
        m = self.service.eval_metrics()
        self.eval_vars["n"].set(f"{m['n']}")
        self.eval_vars["mae"].set(f"{m['mae']:.2f}")
        self.eval_vars["r2"].set(f"{m['r2']:.3f}")
        self.eval_vars["pm25_mae"].set(f"{m['pm25_mae']:.2f}")
        self.eval_vars["hit"].set(f"{self.service.card['高值日结果']['S2 预测值 ≥143.2']['F1']:.3f}")

        t = self.service.test_pred
        self.eval_scatter.scatter(
            list(t["y_next_o3_mda8"].astype(float)), list(t["pred_o3w"].astype(float)),
            title=f"O₃ 预测—实测散点（n={m['n']}，MAE={m['mae']:.2f}，R²={m['r2']:.3f}）",
            xlabel="实测 O₃ MDA8（μg/m³）", ylabel="预测 O₃ MDA8（μg/m³）",
            identity=True, hline=143.2, note="虚线为 1:1 理想线，橙线为高值日阈值 143.2")
        self.eval_series.line(
            [f"{d:%m-%d}" for d in t.index],
            [("实测 PM2.5 日均", [float(v) for v in t["y_next_pm25_mean"]], ACCENT, "solid"),
             ("模型预测 PM2.5", [float(v) for v in t["pred_pm25"]], PRIMARY, "dash")],
            title="2026 年 PM2.5 实测与预测（纵轴：μg/m³）",
            xlabel="日期（月-日）", ylabel="浓度（μg/m³）",
        )

    # ------------------------------------------------------------------ 官方
    def _build_official(self):
        wrap = ttk.Frame(self.tab_official)
        wrap.pack(fill="both", expand=True, padx=6, pady=6)
        bar = ttk.Frame(wrap, style="Card.TFrame")
        bar.pack(fill="x")
        ttk.Label(bar, text="官方半月趋势预测 / 本模型 / 实测 三方等级对照（扩展功能）",
                  style="Section.TLabel").pack(side="left", padx=14, pady=10)
        ttk.Combobox(bar, textvariable=self.year_var, width=8, state="readonly",
                     values=["全部", "2026", "2025", "2024", "2023"]).pack(side="right", padx=6)
        ttk.Button(bar, text="刷新对照", style="Ghost.TButton", command=self._refresh_official).pack(side="right")

        self.off_sum = tk.StringVar(value="")
        ttk.Label(wrap, textvariable=self.off_sum, style="Muted.TLabel", background=BG,
                  wraplength=1110, justify="left").pack(fill="x", padx=4, pady=(6, 2))
        cols = ("日期", "官方预测", "模型预测", "实测等级", "官方发布日期")
        self.off_table = ttk.Treeview(wrap, columns=cols, show="headings", height=6)
        for c in cols:
            self.off_table.heading(c, text=c)
            self.off_table.column(c, width=130, anchor="center")
        self.off_table.pack(fill="both", expand=True, padx=6, pady=6)
        self.off_chart = ChartCanvas(wrap, height=210)
        self.off_chart.pack(fill="x", pady=(0, 4))

    def _refresh_official(self):
        if not self.service:
            return
        year = None if self.year_var.get() == "全部" else int(self.year_var.get())
        df = self.service.official_compare(year)
        for iid in self.off_table.get_children():
            self.off_table.delete(iid)
        for _, r in df.iloc[::-1].head(60).iterrows():
            self.off_table.insert("", "end", values=(r["日期"], r["官方预测"], r["模型预测"] or "—",
                                                     r["实测等级"] or "—", r["发布日期"] or "—"))
        d = df.dropna(subset=["实测等级"])
        stats, labels, vals = [], [], []
        for col, color in (("官方预测", ACCENT), ("模型预测", PRIMARY)):
            s = d.dropna(subset=[col])
            if len(s):
                rate = float((s[col] == s["实测等级"]).mean())
                stats.append(f"{col}：{len(s)} 天，等级命中 {rate:.1%}")
                labels.append(col)
                vals.append(rate * 100)
        f1_model = self._pollution_f1(d, "模型预测")
        f1_off = self._pollution_f1(d, "官方预测")
        stats.append(f"污染日 F1：模型 {f1_model:.3f}、官方 {f1_off:.3f}")
        self.off_sum.set("；".join(stats))
        self.off_chart.bars(labels, [("等级完全命中率（%）", vals, PRIMARY)],
                            title="等级完全命中率对比（纵轴：命中率 %，越高越好）",
                            ylabel="命中率（%）")

    @staticmethod
    def _pollution_f1(df: pd.DataFrame, col: str) -> float:
        s = df.dropna(subset=[col])
        if not len(s):
            return 0.0
        pred = s[col].astype(str).str.contains("污染")
        true = s["实测等级"].astype(str).str.contains("污染")
        tp = int((pred & true).sum())
        fp = int((pred & ~true).sum())
        fn = int((~pred & true).sum())
        if tp == 0:
            return 0.0
        p, r = tp / (tp + fp), tp / (tp + fn)
        return 2 * p * r / (p + r)

    # ------------------------------------------------------------------ 关于
    def _build_about(self):
        wrap = ttk.Frame(self.tab_about, style="Card.TFrame")
        wrap.pack(fill="both", expand=True, padx=6, pady=6)
        self.about_txt = tk.Text(wrap, wrap="word", bg=CARD, fg=TEXT, relief="flat",
                                 font=(FONT, 10), padx=18, pady=16)
        self.about_txt.pack(fill="both", expand=True)
        self._refresh_about()

    def _refresh_about(self):
        self.about_txt.configure(state="normal")
        self.about_txt.delete("1.0", tk.END)
        self.about_txt.insert("1.0", self._about_text())
        self.about_txt.configure(state="disabled")

    def _about_text(self) -> str:
        card = self.service.card if self.service else {}
        return f"""南宁市空气质量次日预测与高值日识别系统  v{APP_VERSION}

一、目标用户与应用场景
   目标用户：市级生态环境部门值班预报员、环境科研人员、关注空气质量的公众。
   应用场景：每日下午用当日观测（或在线实况）运行一次，得到次日 O₃ MDA8、PM2.5 日均、
   AQI 等级与高值日概率，用于次日预警会商、健康提示与官方半月预测的补充参考。

二、软件功能
   1. 数据接入（三种）：历史回放 / 手动录入当日观测 / 在线获取 Open-Meteo 实况；
   2. 模型运行：加载 5 个已训练模型，输出预测值、AQI 等级、高值日概率与健康建议；
   3. 可视化（五项）：近 30 天实测与次日预测、批量预测柱状图、O₃ 预测—实测散点、
      PM2.5 实测—预测时序、官方对照等级命中率；
   4. 扩展功能：批量 CSV 预测与导出、官方半月预测三方对照、模型卡片与局限说明。

三、模型信息（models/stage3/model_card.json）
   版本：{card.get('版本', '—')}
   训练数据：{card.get('训练数据', '—')}
   特征数：{card.get('特征', {}).get('数量', '—')}（只用 t 日及以前可获得的观测 + t+1 日日历）
   O₃ 主模型：{card.get('模型', {}).get('o3_lasso_weighted', {}).get('类型', '—')}（高值加权）
   PM2.5 主模型：{card.get('模型', {}).get('pm25_histgb', {}).get('类型', '—')}
   高值日模型：{card.get('模型', {}).get('high_logit', {}).get('类型', '—')}
   测试集（2026 年）：O₃ MAE 14.74 μg/m³、R² 0.586、高值日 F1 0.593

四、数据来源
   S1 Open-Meteo 历史气象再分析 API；S2 Open-Meteo 空气质量（CAMS）API；
   S3 南宁市生态环境局官网（月报 50 篇、半月趋势预测 139 篇）；S4 timor.tech 节假日 API。

五、已知局限
   · 污染物来自 CAMS 格点，与国控站实测存在系统差，绝对阈值不宜直接当作超标判定；
   · 气象特征为再分析实况而非预报场，属“完美气象”设定；
   · 在线模式使用最近完整日实况，属临近预报，不能替代官方 15 天趋势预测；
   · 手动录入模式下未录入的气象要素按同月历史中位数补齐，精度低于历史回放模式。
"""


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
