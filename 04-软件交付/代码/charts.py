"""纯 Tkinter Canvas 绘制的轻量图表组件（折线 / 柱状 / 散点）。

不使用 matplotlib，安装包体积更小，也不依赖 TkAgg 后端；所有图表都由应用读取的数据
或运行结果生成，并带标题、图例、坐标轴名称与单位。
"""
from __future__ import annotations

import math
import tkinter as tk
from typing import Iterable, Sequence

TEXT = "#1F2329"
MUTED = "#86909C"
GRID = "#E5E8EF"
CARD = "#FFFFFF"

FONT_T = ("Microsoft YaHei UI", 9, "bold")
FONT = ("Microsoft YaHei UI", 8)
FONT_S = ("Microsoft YaHei UI", 7)


class ChartCanvas(tk.Canvas):
    """一个自适应大小的绘图画布，数据变化或窗口缩放时重绘。"""

    def __init__(self, master, height=240, bg=CARD):
        super().__init__(master, height=height, bg=bg, highlightthickness=0)
        self._kind = None
        self._payload: dict = {}
        self.bind("<Configure>", lambda e: self.redraw())

    # ------------------------------------------------------------ 对外接口
    def clear(self, hint: str = ""):
        self._kind = None
        self._payload = {}
        self.delete("all")
        if hint:
            self.create_text(self.winfo_width() / 2 or 300, 20, text=hint, fill=MUTED, font=FONT, anchor="n")

    def line(self, xs: Sequence, series: Sequence[tuple], hlines: Sequence[tuple] = (),
             title: str = "", xlabel: str = "日期", ylabel: str = "浓度（μg/m³）",
             markers: Sequence[tuple] = (), xtick_fmt=None):
        """series: [(标签, y 值列表, 颜色, 线型 solid|dash|dot), ...]
        hlines: [(y, 标签, 颜色, 线型), ...]
        markers: [(x 位置（索引或标签）, y, 颜色, 形状, 注释文字), ...]"""
        self._kind = "line"
        self._payload = dict(xs=list(xs), series=list(series), hlines=list(hlines), title=title,
                             xlabel=xlabel, ylabel=ylabel, markers=list(markers), xtick_fmt=xtick_fmt)
        self.redraw()

    def bars(self, categories: Sequence[str], series: Sequence[tuple], hlines: Sequence[tuple] = (),
             title: str = "", xlabel: str = "", ylabel: str = "浓度（μg/m³）", annotate: bool = True):
        """series: [(标签, 值列表, 颜色), ...]"""
        self._kind = "bar"
        self._payload = dict(categories=list(categories), series=list(series), hlines=list(hlines),
                             title=title, xlabel=xlabel, ylabel=ylabel, annotate=annotate)
        self.redraw()

    def scatter(self, x: Sequence[float], y: Sequence[float], title: str = "",
                xlabel: str = "", ylabel: str = "", identity: bool = True,
                hline: float | None = None, note: str = "", color: str = "#165DFF"):
        self._kind = "scatter"
        self._payload = dict(x=list(x), y=list(y), title=title, xlabel=xlabel, ylabel=ylabel,
                             identity=identity, hline=hline, note=note, color=color)
        self.redraw()

    # ------------------------------------------------------------ 绘图
    def redraw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60 or self._kind is None:
            return
        ml, mr, mt, mb = 58, 18, 34, 40
        x0, x1, y0, y1 = ml, w - mr, mt, h - mb
        kind = self._kind
        p = self._payload
        if p.get("title"):
            self.create_text(ml, 12, text=p["title"], fill=TEXT, font=FONT_T, anchor="w")

        if kind == "line":
            self._draw_line(x0, x1, y0, y1, p)
        elif kind == "bar":
            self._draw_bar(x0, x1, y0, y1, p)
        else:
            self._draw_scatter(x0, x1, y0, y1, p)

    def _y_range(self, values: Iterable[float], extra: Iterable[float] = ()) -> tuple[float, float]:
        vals = [v for v in list(values) + list(extra) if v is not None and not (isinstance(v, float) and math.isnan(v))]
        if not vals:
            return 0.0, 1.0
        lo, hi = min(vals), max(vals)
        if hi == lo:
            hi, lo = hi + 1, max(0, lo - 1)
        pad = (hi - lo) * .12
        return max(0.0, lo - pad), hi + pad

    def _frame(self, x0, x1, y0, y1, lo, hi, yticks=5):
        for i in range(yticks + 1):
            v = lo + (hi - lo) * i / yticks
            y = y1 - (y1 - y0) * i / yticks
            self.create_line(x0, y, x1, y, fill=GRID)
            self.create_text(x0 - 6, y, text=f"{v:.0f}", fill=MUTED, font=FONT_S, anchor="e")
        self.create_line(x0, y1, x1, y1, fill="#C9CDD4")
        self.create_line(x0, y0, x0, y1, fill="#C9CDD4")

    def _legend(self, x0, y0, items: list[tuple[str, str, str]]):
        """items: (标签, 颜色, 线型/形状)，画在绘图区左上角，避免压住右侧阈值标注。"""
        wmax = max([self._text_width(i[0]) for i in items] + [40]) + 40
        self.create_rectangle(x0 + 4, y0 + 4, x0 + 4 + wmax, y0 + 10 + 15 * len(items), fill=CARD,
                              outline="")
        y = y0 + 8
        for label, color, style in items:
            x = x0 + 10
            if style in ("solid", "dash", "dot"):
                dash = {"solid": (), "dash": (5, 3), "dot": (2, 3)}[style]
                self.create_line(x, y + 5, x + 18, y + 5, fill=color, dash=dash, width=2)
            elif style == "bar":
                self.create_rectangle(x, y, x + 14, y + 10, fill=color, outline="")
            elif style == "star":
                self.create_text(x + 8, y + 5, text="★", fill=color, font=("Microsoft YaHei UI", 9))
            else:
                self.create_oval(x + 2, y + 1, x + 10, y + 9, fill=color, outline="")
            self.create_text(x + 24, y + 5, text=label, fill=MUTED, font=FONT_S, anchor="w")
            y += 15

    def _text_width(self, s: str) -> int:
        return max(24, int(len(s) * 6.2))

    # ------------------------------------------------------------ 折线
    def _draw_line(self, x0, x1, y0, y1, p):
        ys_all = [v for s in p["series"] for v in s[1]]
        ys_all += [hl[0] for hl in p["hlines"]]
        lo, hi = self._y_range(ys_all)
        self._frame(x0, x1, y0, y1, lo, hi)
        n = max(len(p["xs"]), 2)
        step = (x1 - x0) / (n - 1)

        def px(i): return x0 + step * i

        def py(v): return y1 - (y1 - y0) * (v - lo) / (hi - lo)

        for hl, *rest in [(h[0], h[1], h[2], h[3] if len(h) > 3 else "dash") for h in p["hlines"]]:
            dash = {"solid": (), "dash": (6, 3), "dot": (2, 3)}[rest[2]]
            y = py(hl)
            self.create_line(x0, y, x1, y, fill=rest[1], dash=dash, width=1)
            self.create_text(x1 - 4, y - 6, text=rest[0], fill=rest[1], font=FONT_S, anchor="e")

        for label, vals, color, style in p["series"]:
            pts = [(px(i), py(v)) for i, v in enumerate(vals) if v is not None]
            dash = {"solid": (), "dash": (5, 3), "dot": (2, 3)}.get(style, ())
            for i in range(len(pts) - 1):
                self.create_line(*pts[i], *pts[i + 1], fill=color, width=2, dash=dash)
            for (x, y) in pts:
                self.create_oval(x - 2, y - 2, x + 2, y + 2, fill=color, outline="")

        for m in p["markers"]:
            idx, val, color, shape, note = m[:5]
            x, y = px(idx), py(val)
            if shape == "star":
                self.create_text(x, y, text="★", fill=color, font=("Microsoft YaHei UI", 12))
            else:
                self.create_rectangle(x - 4, y - 4, x + 4, y + 4, fill=color, outline="")
            if note:
                right = x > (x0 + x1) / 2
                self.create_text(x - 10 if right else x + 8, y - 6, text=note, fill=color,
                                 font=FONT_S, anchor="e" if right else "w")

        self._x_ticks(x0, x1, p["xs"], p.get("xtick_fmt"))
        self.create_text((x0 + x1) / 2, y1 + 26, text=p["xlabel"], fill=MUTED, font=FONT)
        self.create_text(14, (y0 + y1) / 2, text=p["ylabel"], fill=MUTED, font=FONT, angle=90)
        self._legend(x0, y0, [(s[0], s[2], s[3]) for s in p["series"]])

    def _x_ticks(self, x0, x1, xs, fmt=None):
        n = len(xs)
        if n == 0:
            return
        k = max(1, n // 7)
        for i in range(0, n, k):
            x = x0 + (x1 - x0) * i / max(1, n - 1)
            label = fmt(xs[i]) if fmt else str(xs[i])
            self.create_line(x, self.winfo_height() - 40, x, self.winfo_height() - 36, fill="#C9CDD4")
            self.create_text(x, self.winfo_height() - 32, text=label, fill=MUTED, font=FONT_S, anchor="n")

    # ------------------------------------------------------------ 柱状
    def _draw_bar(self, x0, x1, y0, y1, p):
        vals_all = [v for s in p["series"] for v in s[1]] + [hl[0] for hl in p["hlines"]]
        lo, hi = self._y_range(vals_all, [0])
        lo = 0
        self._frame(x0, x1, y0, y1, lo, hi)
        n = len(p["categories"])
        gw = (x1 - x0) / max(1, n)
        m = len(p["series"])
        bw = gw * 0.72 / m
        for i, cat in enumerate(p["categories"]):
            for j, (label, vals, color) in enumerate(p["series"]):
                v = vals[i] if i < len(vals) else 0
                x = x0 + gw * i + gw * 0.14 + bw * j
                y = y1 - (y1 - y0) * (v - lo) / (hi - lo)
                self.create_rectangle(x, y, x + bw - 2, y1, fill=color, outline="")
                if p.get("annotate"):
                    self.create_text(x + (bw - 2) / 2, y - 8, text=f"{v:.0f}", fill=MUTED, font=FONT_S)
            self.create_text(x0 + gw * (i + 0.5), y1 + 12, text=str(cat), fill=MUTED, font=FONT_S, anchor="n",
                             angle=0 if n <= 8 else 45)
        for hl, label, color, *rest in p["hlines"]:
            y = y1 - (y1 - y0) * (hl - lo) / (hi - lo)
            self.create_line(x0, y, x1, y, fill=color, dash=(6, 3))
            self.create_text(x1 - 4, y - 6, text=label, fill=color, font=FONT_S, anchor="e")
        if p.get("xlabel"):
            self.create_text((x0 + x1) / 2, self.winfo_height() - 10, text=p["xlabel"], fill=MUTED, font=FONT)
        self.create_text(14, (y0 + y1) / 2, text=p["ylabel"], fill=MUTED, font=FONT, angle=90)
        self._legend(x0 + 10, y0, [(s[0], s[2], "bar") for s in p["series"]])

    # ------------------------------------------------------------ 散点
    def _draw_scatter(self, x0, x1, y0, y1, p):
        xs, ys = p["x"], p["y"]
        lo_x, hi_x = self._y_range(xs, [0])
        lo_y, hi_y = self._y_range(ys, [0])
        self._frame(x0, x1, y0, y1, lo_y, hi_y)
        if p.get("identity"):
            self.create_line(x0, y1, x1, y0, fill=MUTED, dash=(6, 3))

        def px(v): return x0 + (x1 - x0) * (v - lo_x) / (hi_x - lo_x)

        def py(v): return y1 - (y1 - y0) * (v - lo_y) / (hi_y - lo_y)

        for vx, vy in zip(xs, ys):
            if vx is None or vy is None:
                continue
            x, y = px(vx), py(vy)
            self.create_oval(x - 2, y - 2, x + 2, y + 2, fill=p["color"], outline="")
        if p.get("hline"):
            y = py(p["hline"])
            self.create_line(x0, y, x1, y, fill="#FF7D00", dash=(2, 3))
            self.create_text(x1 - 4, y - 6, text=f"高值日阈值 {p['hline']:.1f}", fill="#FF7D00",
                             font=FONT_S, anchor="e")
        if p.get("note"):
            self.create_text(x0 + 8, y0 + 8, text=p["note"], fill=MUTED, font=FONT_S, anchor="nw")
        self.create_text((x0 + x1) / 2, y1 + 26, text=p["xlabel"], fill=MUTED, font=FONT)
        self.create_text(14, (y0 + y1) / 2, text=p["ylabel"], fill=MUTED, font=FONT, angle=90)
