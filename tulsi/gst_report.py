"""GST Report Download (A to K) + (P to AB) sheet with TOTAL, DEDUCTION, and BALANCE."""

from __future__ import annotations

import sys
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, ttk

from tulsi.exporting import gst_report_csv
from tulsi.money import format_rupees
from tulsi.periods import days_in_month, format_date, is_sunday, sheet_title
from tulsi.summary_math import DEDUCTION_LINK_MAP, GST_REPORT_COLUMNS, compute_summary_report
from tulsi import theme
from tulsi.widgets import FlatButton, ruled_banner, sheet_switch_bar


COL_W = 112
NO_W = 48
DATE_W = 132
LEFT_W = NO_W + DATE_W
HEAD_H = 48
ROW_H = 34
FOOT_ROW_H = 32
FOOT_H = FOOT_ROW_H * 3


class GstReportFrame(tk.Frame):
    """Read-only GST Report sheet (A to K + P to AB) ready for CSV download."""

    def __init__(self, master: tk.Misc, app) -> None:
        super().__init__(master, bg=theme.PAPER)
        self.app = app
        self.year = app.year
        self.month = app.month
        self.company_id = app.company_id
        self.cell_labels: dict[tuple[int, str], tk.Label] = {}
        self.total_labels: dict[str, tk.Label] = {}
        self.ded_labels: dict[str, tk.Label] = {}
        self.bal_labels: dict[str, tk.Label] = {}
        self._build()
        self._load()
        self.app.set_window_title(
            f"{self.app.company_name} — GST Report — {sheet_title(self.year, self.month)}"
        )
        self.app.set_status("GST Report (A to K + P to AB): synced from Sales, Summary, and Online sheets.")

    def destroy(self) -> None:
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")
        super().destroy()

    def commit_edits(self) -> bool:
        return True

    def _build(self) -> None:
        bar = sheet_switch_bar(self, self.app, "gst_report", on_export=self._export)
        bar.pack(fill="x", padx=16, pady=(12, 8))

        banner, _labels = ruled_banner(
            self,
            [self.app.company_name, "GST REPORT DOWNLOAD  (A TO K + P TO AB)", sheet_title(self.year, self.month)],
        )
        banner.pack(fill="x", padx=16, pady=(0, 4))

        tk.Label(
            self,
            text=(
                "Columns A–K (Sales & GST 5%) plus P–AB (Digital Payment, Online Dine-In & Online Delivery) "
                "with TOTAL, DEDUCTION, and BALANCE."
            ),
            bg=theme.PAPER,
            fg=theme.MUTED,
            font=theme.ui(10),
            anchor="w",
        ).pack(fill="x", padx=18, pady=(0, 6))

        sheet = tk.Frame(self, bg=theme.PAPER)
        sheet.pack(fill="both", expand=True, padx=16, pady=(0, 6))
        sheet.grid_columnconfigure(0, minsize=LEFT_W)
        sheet.grid_columnconfigure(1, weight=1)
        sheet.grid_rowconfigure(1, weight=1)

        content_w = COL_W * len(GST_REPORT_COLUMNS)
        days = days_in_month(self.year, self.month)
        body_h = days * ROW_H

        self.left_head = tk.Frame(sheet, width=LEFT_W, height=HEAD_H, bg=theme.PAPER_DEEP)
        self.left_head.grid(row=0, column=0, sticky="nw")
        self.left_head.pack_propagate(False)
        self._placed_label(self.left_head, "NO", 0, NO_W, theme.PAPER_DEEP, theme.ui(9, "bold"), height=HEAD_H)
        self._placed_label(self.left_head, "A\nDATE", NO_W, DATE_W, theme.PAPER_DEEP, theme.ui(9, "bold"), height=HEAD_H)

        self.right_head = tk.Canvas(sheet, height=HEAD_H, bg=theme.PAPER_DEEP, highlightthickness=0)
        self.right_head.grid(row=0, column=1, sticky="ew")
        head_frame = tk.Frame(self.right_head, width=content_w, height=HEAD_H, bg=theme.PAPER_DEEP)
        head_frame.pack_propagate(False)
        for _code, key, text, _editable in GST_REPORT_COLUMNS:
            bg = theme.TODAY if key in {"net_sale", "gst", "gross_sale"} else theme.PAPER_DEEP
            self._header_cell(head_frame, text, bg=bg)
        self.right_head.create_window((0, 0), window=head_frame, anchor="nw", width=content_w, height=HEAD_H)

        self.left_body = tk.Canvas(sheet, width=LEFT_W, bg=theme.PAPER, highlightthickness=0)
        self.left_body.grid(row=1, column=0, sticky="ns")
        left_rows = tk.Frame(self.left_body, width=LEFT_W, height=body_h, bg=theme.PAPER)
        left_rows.pack_propagate(False)

        self.right_body = tk.Canvas(sheet, bg=theme.PAPER, highlightthickness=0)
        self.right_body.grid(row=1, column=1, sticky="nsew")
        right_rows = tk.Frame(self.right_body, width=content_w, height=body_h, bg=theme.PAPER)
        right_rows.pack_propagate(False)

        today = date.today()
        for day in range(1, days + 1):
            bg = self._row_color(day, today)
            left = tk.Frame(left_rows, width=LEFT_W, height=ROW_H, bg=bg)
            left.pack()
            left.pack_propagate(False)
            self._placed_label(left, f"{day:02d}", 0, NO_W, bg, theme.money(10), anchor="center")
            self._placed_label(
                left,
                format_date(self.year, self.month, day),
                NO_W,
                DATE_W,
                bg,
                theme.money(10),
                anchor="w",
                padx=8,
            )
            right = tk.Frame(right_rows, width=content_w, height=ROW_H, bg=bg)
            right.pack()
            right.pack_propagate(False)
            for _code, key, _text, _editable in GST_REPORT_COLUMNS:
                cell_bg = theme.TODAY if key in {"net_sale", "gst", "gross_sale"} else bg
                font = theme.money(11, "bold" if key in {"net_sale", "gst", "gross_sale"} else "normal")
                self.cell_labels[(day, key)] = self._value_label(right, cell_bg, font=font)

        self.left_body.create_window((0, 0), window=left_rows, anchor="nw", width=LEFT_W, height=body_h)
        self.right_body.create_window((0, 0), window=right_rows, anchor="nw", width=content_w, height=body_h)
        self.left_body.configure(scrollregion=(0, 0, LEFT_W, body_h))
        self.right_body.configure(scrollregion=(0, 0, content_w, body_h))
        self.right_head.configure(scrollregion=(0, 0, content_w, HEAD_H))

        yscroll = ttk.Scrollbar(sheet, orient="vertical", command=self._yview)
        yscroll.grid(row=1, column=2, sticky="ns")
        self.right_body.configure(yscrollcommand=yscroll.set)

        left_foot = tk.Frame(sheet, width=LEFT_W, height=FOOT_H, bg=theme.PAPER)
        left_foot.grid(row=2, column=0, sticky="nw")
        left_foot.pack_propagate(False)
        self._foot_title(left_foot, "TOTAL", theme.DANGER_BG, theme.DANGER)
        self._foot_title(left_foot, "DEDUCTION", theme.TODAY, theme.HEADER)
        self._foot_title(left_foot, "BALANCE", theme.HEADER, theme.CREAM)

        self.right_foot = tk.Canvas(sheet, height=FOOT_H, bg=theme.PAPER, highlightthickness=0)
        self.right_foot.grid(row=2, column=1, sticky="ew")
        foot_frame = tk.Frame(self.right_foot, width=content_w, height=FOOT_H, bg=theme.PAPER)
        foot_frame.pack_propagate(False)

        row_total = tk.Frame(foot_frame, width=content_w, height=FOOT_ROW_H, bg=theme.DANGER_BG)
        row_total.pack()
        row_total.pack_propagate(False)
        row_ded = tk.Frame(foot_frame, width=content_w, height=FOOT_ROW_H, bg=theme.TODAY)
        row_ded.pack()
        row_ded.pack_propagate(False)
        row_bal = tk.Frame(foot_frame, width=content_w, height=FOOT_ROW_H, bg=theme.HEADER)
        row_bal.pack()
        row_bal.pack_propagate(False)

        for _code, key, _text, _editable in GST_REPORT_COLUMNS:
            self.total_labels[key] = self._value_label(
                row_total, theme.DANGER_BG, fg=theme.DANGER, font=theme.money(10, "bold"), height=FOOT_ROW_H
            )
            self.ded_labels[key] = self._value_label(
                row_ded, theme.TODAY, fg=theme.HEADER, font=theme.money(10, "bold"), height=FOOT_ROW_H
            )
            self.bal_labels[key] = self._value_label(
                row_bal, theme.HEADER, fg=theme.CREAM, font=theme.money(10, "bold"), height=FOOT_ROW_H
            )

        self.right_foot.create_window((0, 0), window=foot_frame, anchor="nw", width=content_w, height=FOOT_H)
        self.right_foot.configure(scrollregion=(0, 0, content_w, FOOT_H))

        xscroll = ttk.Scrollbar(sheet, orient="horizontal", command=self._xview)
        xscroll.grid(row=3, column=1, sticky="ew")
        self.right_body.configure(xscrollcommand=xscroll.set)

        bottom_bar = tk.Frame(self, bg=theme.PAPER_DEEP, padx=14, pady=8)
        bottom_bar.pack(fill="x", padx=16, pady=(0, 8))
        self.gst_summary_label = tk.Label(
            bottom_bar,
            text="",
            bg=theme.PAPER_DEEP,
            fg=theme.INK,
            font=theme.money(11, "bold"),
        )
        self.gst_summary_label.pack(side="left")
        download_btn = FlatButton(
            bottom_bar,
            "DOWNLOAD GST REPORT (CSV)",
            self._export,
            bg=theme.HEADER,
            hover=theme.HEADER_DEEP,
            font=theme.ui(10, "bold"),
            padx=14,
            pady=6,
        )
        download_btn.pack(side="right")
        download_btn.set_enabled(self.app.has_permission("can_export"))

        self.bind_all("<MouseWheel>", self._wheel)
        self.bind_all("<Button-4>", self._wheel)
        self.bind_all("<Button-5>", self._wheel)

        if today.year == self.year and today.month == self.month and days > 1:
            start = max(0, (today.day - 3) / days)
            self.left_body.yview_moveto(start)
            self.right_body.yview_moveto(start)

    def _foot_title(self, parent: tk.Misc, text: str, bg: str, fg: str) -> None:
        row = tk.Frame(parent, width=LEFT_W, height=FOOT_ROW_H, bg=bg)
        row.pack()
        row.pack_propagate(False)
        tk.Label(
            row, text=text, bg=bg, fg=fg, font=theme.ui(10, "bold"), anchor="w", padx=12
        ).place(x=NO_W - 8, y=0, width=DATE_W + 8, height=FOOT_ROW_H)

    def _row_color(self, day: int, today: date) -> str:
        if today.year == self.year and today.month == self.month and today.day == day:
            return theme.TODAY
        if is_sunday(self.year, self.month, day):
            return theme.SUNDAY
        return theme.PAPER if day % 2 else theme.WHITE

    def _placed_label(
        self,
        parent: tk.Misc,
        text: str,
        x: int,
        width: int,
        bg: str,
        font: tuple,
        anchor: str = "center",
        padx: int = 0,
        height: int = ROW_H,
    ) -> None:
        label = tk.Label(parent, text=text, bg=bg, fg=theme.INK, font=font, anchor=anchor)
        label.place(x=x + padx, y=0, width=width - padx, height=height)

    def _header_cell(self, parent: tk.Misc, text: str, *, bg: str = theme.PAPER_DEEP) -> None:
        cell = tk.Frame(parent, width=COL_W, height=HEAD_H, bg=bg)
        cell.pack(side="left")
        cell.pack_propagate(False)
        tk.Label(
            cell,
            text=text,
            bg=bg,
            fg=theme.INK,
            font=theme.ui(8, "bold"),
            justify="center",
        ).place(relx=0.5, rely=0.5, anchor="center")

    def _value_label(
        self,
        parent: tk.Misc,
        bg: str,
        *,
        fg: str = theme.INK,
        font: tuple | None = None,
        height: int = ROW_H,
    ) -> tk.Label:
        cell = tk.Frame(parent, width=COL_W, height=height, bg=bg)
        cell.pack(side="left")
        cell.pack_propagate(False)
        label = tk.Label(cell, text="", bg=bg, fg=fg, font=font or theme.money(11), anchor="e")
        label.place(x=4, y=0, width=COL_W - 10, height=height)
        return label

    def _load(self) -> None:
        data = compute_summary_report(self.app.db, self.year, self.month, company_id=self.company_id)
        for day in range(1, days_in_month(self.year, self.month) + 1):
            row = data.rows[day]
            for _code, key, _text, _ed in GST_REPORT_COLUMNS:
                self.cell_labels[(day, key)].configure(text=format_rupees(row.get(key)))

        for _code, key, _text, _ed in GST_REPORT_COLUMNS:
            self.total_labels[key].configure(text=format_rupees(data.totals[key]))
            if key in DEDUCTION_LINK_MAP:
                self.ded_labels[key].configure(text=format_rupees(data.deductions[key]))
            else:
                self.ded_labels[key].configure(text="NIL")
            self.bal_labels[key].configure(text=format_rupees(data.balances[key]))

        self.gst_summary_label.configure(
            text=(
                f"NET SALE (I): {format_rupees(data.totals['net_sale'], symbol=True)}   |   "
                f"GST 5% (J): {format_rupees(data.totals['gst'], symbol=True)}   |   "
                f"GROSS SALE (K): {format_rupees(data.totals['gross_sale'], symbol=True)}"
            )
        )

    def _yview(self, *args) -> None:
        self.left_body.yview(*args)
        self.right_body.yview(*args)

    def _xview(self, *args) -> None:
        self.right_head.xview(*args)
        self.right_body.xview(*args)
        self.right_foot.xview(*args)

    def _wheel(self, event: tk.Event) -> None:
        if getattr(event, "delta", 0):
            step = int(-event.delta / 120) if abs(event.delta) >= 120 else (-1 if event.delta > 0 else 1)
        elif getattr(event, "num", None) == 4:
            step = -1
        elif getattr(event, "num", None) == 5:
            step = 1
        else:
            return
        if sys.platform == "darwin" and getattr(event, "delta", 0) and abs(event.delta) < 120:
            step = -1 if event.delta > 0 else 1
        if event.state & 0x0001:
            self._xview("scroll", step, "units")
        else:
            self._yview("scroll", step, "units")

    def _export(self) -> None:
        if not self.app.require_permission("can_export", "export CSV files"):
            return
        title = sheet_title(self.year, self.month)
        company_slug = self.app.company_name.replace(" ", "-")
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Download GST Report",
            defaultextension=".csv",
            initialfile=f"{company_slug}-GST-Report-{title}.csv",
            filetypes=[("Excel CSV", "*.csv")],
        )
        if not path:
            return
        Path(path).write_text(
            gst_report_csv(self.app.db, self.year, self.month, company_id=self.company_id),
            encoding="utf-8-sig",
        )
        self.app.set_status(f"Exported {path}")
