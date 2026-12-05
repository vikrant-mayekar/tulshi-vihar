"""Business Reports (Page 22) and Graphics / Trend Charts (Page 23)."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from tulsi.exporting import business_report_csv
from tulsi.money import format_rupees
from tulsi.periods import MONTHS, MONTH_FULL, sheet_title
from tulsi import theme
from tulsi.widgets import FlatButton, ruled_banner


SALE_COLOR = "#1E3A34"
EXPENSE_COLOR = "#A6843D"
PROFIT_COLOR = "#2D7A4F"
LOSS_COLOR = "#8C3030"


class ReportsFrame(tk.Frame):
    def __init__(self, master: tk.Misc, app, initial_tab: str = "table") -> None:
        super().__init__(master, bg=theme.PAPER)
        self.app = app
        self.tab = initial_tab  # "table" or "chart"
        self.mode_var = tk.StringVar(value="MONTHLY")
        self.year_var = tk.StringVar(value=str(app.year))
        self.month_var = tk.StringVar(value=MONTHS[app.month - 1])
        self.tab_buttons: dict[str, FlatButton] = {}
        self.mode_buttons: dict[str, FlatButton] = {}
        self._chart_hitboxes: list[tuple[float, float, float, float, str]] = []
        self._build()
        self._refresh()
        self.app.set_window_title(f"{self.app.company_name} — Business Reports")
        self.app.set_status("Business Reports: view Monthly or Yearly Profit & Loss table and Graphics / Trend.")

    def destroy(self) -> None:
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")
        super().destroy()

    def commit_edits(self) -> bool:
        return True

    def _build(self) -> None:
        top = tk.Frame(self, bg=theme.PAPER)
        top.pack(fill="x", padx=16, pady=(12, 8))
        FlatButton(top, "←  BACK", self.app.show_home, bg=theme.HEADER, padx=12, pady=6).pack(side="left")

        tabs = tk.Frame(top, bg=theme.PAPER)
        tabs.pack(side="left", padx=(14, 0))
        for key, label in (("table", "BUSINESS REPORT"), ("chart", "GRAPHICS / TREND")):
            btn = FlatButton(
                tabs,
                label,
                lambda k=key: self._set_tab(k),
                bg=theme.PAPER_DEEP,
                fg=theme.INK,
                hover=theme.LINE,
                padx=12,
                pady=6,
            )
            btn.pack(side="left", padx=(0, 8))
            self.tab_buttons[key] = btn

        FlatButton(
            top, "EXPORT CSV", self._export, bg=theme.BRASS, hover=theme.BRASS_DARK, padx=14, pady=6
        ).pack(side="right")

        self.banner, self.banner_labels = ruled_banner(
            self, [self.app.company_name, "BUSINESS REPORTS", ""]
        )
        self.banner.pack(fill="x", padx=16, pady=(0, 8))

        # Controls: MONTHLY / YEARLY buttons + Year + Month
        controls = tk.Frame(self, bg=theme.PAPER_DEEP, padx=14, pady=8)
        controls.pack(fill="x", padx=16, pady=(0, 8))

        tk.Label(controls, text="REPORT:", bg=theme.PAPER_DEEP, fg=theme.MUTED, font=theme.ui(10, "bold")).pack(
            side="left"
        )
        for m_val in ("MONTHLY", "YEARLY"):
            m_btn = FlatButton(
                controls,
                m_val,
                lambda mv=m_val: self._set_mode(mv),
                bg=theme.PAPER,
                fg=theme.INK,
                hover=theme.LINE,
                font=theme.ui(10, "bold"),
                padx=12,
                pady=4,
            )
            m_btn.pack(side="left", padx=(8 if m_val == "MONTHLY" else 4, 14 if m_val == "YEARLY" else 0))
            self.mode_buttons[m_val] = m_btn

        tk.Label(controls, text="YEAR:", bg=theme.PAPER_DEEP, fg=theme.MUTED, font=theme.ui(10, "bold")).pack(
            side="left"
        )
        years = [str(y) for y in range(2020, 2041)]
        if str(self.app.year) not in years:
            years.append(str(self.app.year))
            years.sort()
        year_box = ttk.Combobox(
            controls,
            textvariable=self.year_var,
            values=years,
            state="readonly",
            width=8,
            font=theme.ui(11),
        )
        year_box.pack(side="left", padx=(8, 18))
        year_box.bind("<<ComboboxSelected>>", lambda _e: self._refresh())

        self.month_label = tk.Label(
            controls, text="MONTH:", bg=theme.PAPER_DEEP, fg=theme.MUTED, font=theme.ui(10, "bold")
        )
        self.month_box = ttk.Combobox(
            controls,
            textvariable=self.month_var,
            values=MONTHS,
            state="readonly",
            width=8,
            font=theme.ui(11),
        )
        self.month_box.bind("<<ComboboxSelected>>", lambda _e: self._refresh())

        self.summary_pill = tk.Label(
            controls, text="", bg=theme.PAPER_DEEP, fg=theme.INK, font=theme.money(11, "bold")
        )
        self.summary_pill.pack(side="right")

        # Content host (switches between table and chart)
        self.host = tk.Frame(self, bg=theme.PAPER)
        self.host.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        self._build_table_view()
        self._build_chart_view()
        self._sync_tab_buttons()

    def _build_table_view(self) -> None:
        self.table_frame = tk.Frame(self.host, bg=theme.PAPER)
        self.table_frame.grid_columnconfigure(0, weight=1)
        self.table_frame.grid_rowconfigure(1, weight=1)

        head = tk.Frame(self.table_frame, bg=theme.PAPER_DEEP)
        head.grid(row=0, column=0, sticky="ew")
        head.grid_columnconfigure(1, weight=1)
        head.grid_columnconfigure(0, minsize=72)
        head.grid_columnconfigure(2, minsize=200)
        head.grid_columnconfigure(3, minsize=200)
        tk.Label(head, text="NO", bg=theme.PAPER_DEEP, fg=theme.MUTED, font=theme.ui(10, "bold")).grid(
            row=0, column=0, padx=12, pady=8, sticky="w"
        )
        tk.Label(head, text="LEDGER", bg=theme.PAPER_DEEP, fg=theme.MUTED, font=theme.ui(10, "bold")).grid(
            row=0, column=1, padx=8, pady=8, sticky="w"
        )
        tk.Label(
            head, text="(₹)", bg=theme.PAPER_DEEP, fg=theme.MUTED, font=theme.ui(10, "bold")
        ).grid(row=0, column=2, padx=14, pady=8, sticky="e")
        tk.Label(
            head, text="(₹)", bg=theme.PAPER_DEEP, fg=theme.MUTED, font=theme.ui(10, "bold")
        ).grid(row=0, column=3, padx=14, pady=8, sticky="e")

        self.table_canvas = tk.Canvas(self.table_frame, bg=theme.PAPER, highlightthickness=0)
        self.table_canvas.grid(row=1, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(self.table_frame, orient="vertical", command=self.table_canvas.yview)
        scroll.grid(row=0, column=1, rowspan=2, sticky="ns")
        self.table_canvas.configure(yscrollcommand=scroll.set)
        self.table_body = tk.Frame(self.table_canvas, bg=theme.PAPER)
        self.table_body.grid_columnconfigure(0, weight=1)
        self.table_win = self.table_canvas.create_window((0, 0), window=self.table_body, anchor="nw")
        self.table_body.bind(
            "<Configure>", lambda _e: self.table_canvas.configure(scrollregion=self.table_canvas.bbox("all"))
        )
        self.table_canvas.bind(
            "<Configure>", lambda e: self.table_canvas.itemconfigure(self.table_win, width=e.width)
        )
        self.bind_all("<MouseWheel>", self._wheel)
        self.bind_all("<Button-4>", self._wheel)
        self.bind_all("<Button-5>", self._wheel)

        # Footer totals: Total, Total (-), Final Amount (Image 5)
        foot = tk.Frame(self.table_frame, bg=theme.HEADER)
        foot.grid(row=2, column=0, sticky="ew")
        foot.grid_columnconfigure(1, weight=1)
        foot.grid_columnconfigure(0, minsize=72)
        foot.grid_columnconfigure(2, minsize=200)
        foot.grid_columnconfigure(3, minsize=200)

        tk.Label(foot, text="", bg=theme.PAPER_DEEP).grid(row=0, column=0, sticky="nsew")
        tk.Label(
            foot, text="Total", bg=theme.PAPER_DEEP, fg=theme.INK, font=theme.ui(11, "bold"), anchor="w"
        ).grid(row=0, column=1, padx=12, pady=6, sticky="ew")
        tk.Label(foot, text="", bg=theme.PAPER_DEEP).grid(row=0, column=2, sticky="nsew")
        self.tot_inc_lbl = tk.Label(
            foot, text="₹ 0.00", bg=theme.PAPER_DEEP, fg=theme.HEADER, font=theme.money(12, "bold"), anchor="e"
        )
        self.tot_inc_lbl.grid(row=0, column=3, padx=14, pady=6, sticky="ew")

        tk.Label(foot, text="", bg=theme.DANGER_BG).grid(row=1, column=0, sticky="nsew")
        tk.Label(
            foot, text="Total (-)", bg=theme.DANGER_BG, fg=theme.DANGER, font=theme.ui(11, "bold"), anchor="w"
        ).grid(row=1, column=1, padx=12, pady=6, sticky="ew")
        tk.Label(foot, text="", bg=theme.DANGER_BG).grid(row=1, column=2, sticky="nsew")
        self.tot_exp_lbl = tk.Label(
            foot, text="₹ 0.00", bg=theme.DANGER_BG, fg=theme.DANGER, font=theme.money(12, "bold"), anchor="e"
        )
        self.tot_exp_lbl.grid(row=1, column=3, padx=14, pady=6, sticky="ew")

        tk.Label(foot, text="", bg=theme.HEADER).grid(row=2, column=0, sticky="nsew")
        tk.Label(
            foot, text="Final Amount", bg=theme.HEADER, fg=theme.CREAM, font=theme.ui(12, "bold"), anchor="w"
        ).grid(row=2, column=1, padx=12, pady=9, sticky="ew")
        tk.Label(foot, text="", bg=theme.HEADER).grid(row=2, column=2, sticky="nsew")
        self.pl_lbl = tk.Label(
            foot, text="₹ 0.00", bg=theme.HEADER, fg=theme.CREAM, font=theme.money(13, "bold"), anchor="e"
        )
        self.pl_lbl.grid(row=2, column=3, padx=14, pady=9, sticky="ew")

    def _build_chart_view(self) -> None:
        self.chart_frame = tk.Frame(self.host, bg=theme.PAPER)
        self.chart_canvas = tk.Canvas(
            self.chart_frame,
            width=860,
            height=420,
            bg=theme.WHITE,
            highlightthickness=1,
            highlightbackground=theme.LINE,
        )
        self.chart_canvas.pack(fill="both", expand=True)
        self.chart_canvas.bind("<Configure>", lambda _e: self._draw_chart())
        self.chart_canvas.bind("<Motion>", self._on_chart_hover)

    def _set_tab(self, tab: str) -> None:
        self.tab = tab
        self._sync_tab_buttons()
        self._refresh()

    def _set_mode(self, mode: str) -> None:
        self.mode_var.set(mode)
        self._refresh()

    def _sync_mode_buttons(self) -> None:
        current = self.mode_var.get().upper()
        for m_val, btn in self.mode_buttons.items():
            active = m_val == current
            bg = theme.HEADER if active else theme.PAPER
            fg = theme.CREAM if active else theme.INK
            hover = theme.HEADER_DEEP if active else theme.LINE
            btn._bg = bg
            btn._hover = hover
            btn.configure(bg=bg)
            btn.label.configure(bg=bg, fg=fg)

    def _wheel(self, event: tk.Event) -> None:
        if self.tab != "table" or self.table_body.winfo_height() <= self.table_canvas.winfo_height():
            return
        if getattr(event, "delta", 0):
            step = int(-event.delta / 120) if abs(event.delta) >= 120 else (-1 if event.delta > 0 else 1)
        elif getattr(event, "num", None) == 4:
            step = -1
        elif getattr(event, "num", None) == 5:
            step = 1
        else:
            return
        self.table_canvas.yview_scroll(step, "units")

    def _sync_tab_buttons(self) -> None:
        for key, btn in self.tab_buttons.items():
            active = key == self.tab
            bg = theme.BRASS if active else theme.PAPER_DEEP
            fg = theme.CREAM if active else theme.INK
            hover = theme.BRASS_DARK if active else theme.LINE
            btn._bg = bg
            btn._hover = hover
            btn.configure(bg=bg)
            btn.label.configure(bg=bg, fg=fg)

        if self.tab == "table":
            self.chart_frame.pack_forget()
            self.table_frame.pack(fill="both", expand=True)
        else:
            self.table_frame.pack_forget()
            self.chart_frame.pack(fill="both", expand=True)

    def _selected_period(self) -> tuple[str, int, int]:
        mode = self.mode_var.get().lower()
        year = int(self.year_var.get())
        month = MONTHS.index(self.month_var.get()) + 1
        return mode, year, month

    def _refresh(self) -> None:
        self._sync_mode_buttons()
        mode, year, month = self._selected_period()
        if mode == "monthly":
            self.month_label.pack(side="left")
            self.month_box.pack(side="left", padx=(8, 12))
            period_title = sheet_title(year, month)
        else:
            self.month_label.pack_forget()
            self.month_box.pack_forget()
            period_title = f"YEAR {year}"

        banner_mid = "BUSINESS REPORT" if self.tab == "table" else "GRAPHICS | TREND"
        self.banner_labels[0].configure(text=self.app.company_name)
        self.banner_labels[1].configure(text=f"{banner_mid} ({mode.upper()})")
        self.banner_labels[2].configure(text=period_title)

        report = self.app.db.business_report(mode, year, month, company_id=self.app.company_id)
        pl = report["final_amount"]
        pl_tag = "FINAL AMOUNT"
        self.summary_pill.configure(
            text=(
                f"TOTAL: {format_rupees(report['sales_total'], symbol=True)}   |   "
                f"TOTAL (-): {format_rupees(report['total_expenses'], symbol=True)}   |   "
                f"{pl_tag}: {format_rupees(pl, symbol=True)}"
            ),
            fg=PROFIT_COLOR if pl >= 0 else LOSS_COLOR,
        )

        if self.tab == "table":
            self._render_table(report)
        else:
            self._draw_chart()

    def _render_table(self, report: dict) -> None:
        for child in self.table_body.winfo_children():
            child.destroy()

        for idx, item in enumerate(report["rows"]):
            kind = item["kind"]
            if kind == "section":
                bg = theme.DANGER_BG
                no_fg = theme.DANGER
                name_fg = theme.DANGER
                name_font = theme.ui(11, "bold")
            elif kind == "subtotal":
                bg = theme.PAPER_DEEP
                no_fg = theme.INK
                name_fg = theme.INK
                name_font = theme.ui(11, "bold")
            else:
                bg = theme.PAPER if idx % 2 == 0 else theme.WHITE
                no_fg = theme.INK
                name_fg = theme.INK
                name_font = theme.ui(12, "bold")

            row = tk.Frame(self.table_body, bg=bg)
            row.grid(row=idx, column=0, sticky="ew")
            row.grid_columnconfigure(1, weight=1)
            row.grid_columnconfigure(0, minsize=72)
            row.grid_columnconfigure(2, minsize=200)
            row.grid_columnconfigure(3, minsize=200)

            tk.Label(
                row,
                text=item["no"],
                bg=bg,
                fg=no_fg,
                font=theme.ui(11, "bold") if kind == "section" else theme.money(11),
            ).grid(row=0, column=0, padx=12, pady=6, sticky="w")
            tk.Label(row, text=item["name"], bg=bg, fg=name_fg, font=name_font, anchor="w").grid(
                row=0, column=1, padx=8, pady=6, sticky="ew"
            )
            inner_text = format_rupees(item["inner"]) if item["inner"] is not None else ""
            outer_text = format_rupees(item["outer"]) if item["outer"] is not None else ""
            tk.Label(row, text=inner_text, bg=bg, fg=theme.INK, font=theme.money(12), anchor="e").grid(
                row=0, column=2, padx=14, pady=6, sticky="e"
            )
            tk.Label(row, text=outer_text, bg=bg, fg=theme.HEADER, font=theme.money(12, "bold"), anchor="e").grid(
                row=0, column=3, padx=14, pady=6, sticky="e"
            )

        self.tot_inc_lbl.configure(text=format_rupees(report["sales_total"], symbol=True))
        self.tot_exp_lbl.configure(text=format_rupees(report["total_expenses"], symbol=True))
        pl = report["final_amount"]
        self.pl_lbl.configure(
            text=format_rupees(pl, symbol=True),
            fg="#B7F0C8" if pl >= 0 else "#FFD3D3",
        )
        self.table_canvas.configure(scrollregion=self.table_canvas.bbox("all"))

    def _draw_chart(self) -> None:
        c = self.chart_canvas
        c.delete("all")
        self._chart_hitboxes.clear()
        w = c.winfo_width() if c.winfo_width() >= 120 else c.winfo_reqwidth()
        h = c.winfo_height() if c.winfo_height() >= 120 else c.winfo_reqheight()
        if w < 120 or h < 120:
            return

        mode, year, month = self._selected_period()
        if mode == "monthly":
            report = self.app.db.business_report("monthly", year, month, company_id=self.app.company_id)
            groups = [
                (
                    f"{MONTH_FULL[month - 1]}-{year}",
                    report["sales_total"] / 100.0,
                    report["total_expenses"] / 100.0,
                    report["profit_loss"] / 100.0,
                )
            ]
            title = f"{self.app.company_name} — MONTHLY GRAPHICS / TREND ({sheet_title(year, month)})"
        else:
            groups = []
            for m in range(1, 13):
                r = self.app.db.business_report("monthly", year, m, company_id=self.app.company_id)
                groups.append(
                    (
                        f"{MONTHS[m - 1]}-{str(year)[-2:]}",
                        r["sales_total"] / 100.0,
                        r["total_expenses"] / 100.0,
                        r["profit_loss"] / 100.0,
                    )
                )
            title = f"{self.app.company_name} — YEARLY GRAPHICS / TREND ({year})"

        # Title & Legend
        c.create_text(24, 24, text=title, anchor="w", fill=theme.INK, font=theme.ui(12, "bold"))
        legend_items = [
            ("SALE", SALE_COLOR),
            ("EXPENSE", EXPENSE_COLOR),
            ("PROFIT", PROFIT_COLOR),
            ("LOSS", LOSS_COLOR),
        ]
        lx = w - 24
        for name, color in reversed(legend_items):
            tw = len(name) * 8 + 26
            lx -= tw
            c.create_rectangle(lx, 17, lx + 14, 31, fill=color, outline="")
            c.create_text(lx + 20, 24, text=name, anchor="w", fill=theme.INK, font=theme.ui(9, "bold"))

        pad_l, pad_r, pad_t, pad_b = 92, 32, 60, 56
        plot_w = max(40, w - pad_l - pad_r)
        plot_h = max(40, h - pad_t - pad_b)

        vals = [v for _lbl, s, e, p in groups for v in (s, e, p)]
        max_v = max(100.0, max(vals, default=0.0))
        min_v = min(0.0, min(vals, default=0.0))
        span = max(1.0, max_v - min_v)
        zero_y = pad_t + (max_v / span) * plot_h

        # Horizontal gridlines
        steps = 5
        for i in range(steps + 1):
            frac = i / steps
            val = max_v - frac * span
            y = pad_t + frac * plot_h
            c.create_line(pad_l, y, pad_l + plot_w, y, fill=theme.ROW_LINE, dash=(2, 3))
            c.create_text(
                pad_l - 10,
                y,
                text=f"₹ {val:,.0f}",
                anchor="e",
                fill=theme.MUTED,
                font=theme.money(9),
            )

        # Zero axis line
        c.create_line(pad_l, zero_y, pad_l + plot_w, zero_y, fill=theme.INK, width=1.5)
        c.create_line(pad_l, pad_t, pad_l, pad_t + plot_h, fill=theme.INK, width=1.5)

        group_w = plot_w / len(groups)
        bar_area = group_w * (0.48 if len(groups) == 1 else 0.72)
        bar_w = max(8.0, min(68.0, bar_area / 3.2))
        gap = max(2.0, bar_w * 0.16)

        for idx, (label, sale_v, exp_v, pl_v) in enumerate(groups):
            cx = pad_l + (idx + 0.5) * group_w
            total_bars_w = 3 * bar_w + 2 * gap
            start_x = cx - total_bars_w / 2.0

            series = (
                ("SALE", sale_v, SALE_COLOR),
                ("EXPENSE", exp_v, EXPENSE_COLOR),
                ("PROFIT" if pl_v >= 0 else "LOSS", pl_v, PROFIT_COLOR if pl_v >= 0 else LOSS_COLOR),
            )
            for b_idx, (s_name, val, color) in enumerate(series):
                x0 = start_x + b_idx * (bar_w + gap)
                x1 = x0 + bar_w
                y_val = pad_t + ((max_v - val) / span) * plot_h
                y0, y1 = (y_val, zero_y) if val >= 0 else (zero_y, y_val)
                if abs(y1 - y0) < 2 and val != 0:
                    y0 = zero_y - 2 if val > 0 else zero_y
                    y1 = zero_y if val > 0 else zero_y + 2
                c.create_rectangle(x0, y0, x1, y1, fill=color, outline="")
                tip = f"{label}  |  SALE: ₹ {sale_v:,.2f}  |  EXPENSE: ₹ {exp_v:,.2f}  |  PROFIT/LOSS: ₹ {pl_v:,.2f}"
                self._chart_hitboxes.append((x0, min(y0, y1) - 10, x1, max(y0, y1) + 10, tip))

                if len(groups) == 1 or abs(val) > 0:
                    lbl_y = (y0 - 10) if val >= 0 else (y1 + 10)
                    txt = f"₹ {val:,.0f}" if len(groups) == 1 else f"{val:,.0f}"
                    if len(groups) == 1:
                        c.create_text(
                            (x0 + x1) / 2, lbl_y, text=f"{s_name}: {txt}", fill=theme.INK, font=theme.money(9, "bold")
                        )
                    elif bar_w >= 16:
                        c.create_text((x0 + x1) / 2, lbl_y, text=txt, fill=theme.INK, font=theme.money(8))

            c.create_text(
                cx,
                pad_t + plot_h + 18,
                text=label,
                fill=theme.INK,
                font=theme.ui(10 if len(groups) == 1 else 9, "bold"),
            )

    def _on_chart_hover(self, event: tk.Event) -> None:
        for x0, y0, x1, y1, tip in self._chart_hitboxes:
            if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                self.app.set_status(tip)
                return

    def _export(self) -> None:
        if not self.app.require_permission("can_export", "export CSV files"):
            return
        mode, year, month = self._selected_period()
        company_slug = self.app.company_name.replace(" ", "-")
        tag = sheet_title(year, month) if mode == "monthly" else str(year)
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Export Business Report",
            defaultextension=".csv",
            initialfile=f"{company_slug}-Business-Report-{tag}.csv",
            filetypes=[("Excel CSV", "*.csv")],
        )
        if not path:
            return
        Path(path).write_text(
            business_report_csv(self.app.db, mode, year, month, company_id=self.app.company_id),
            encoding="utf-8-sig",
        )
        self.app.set_status(f"Exported {path}")
