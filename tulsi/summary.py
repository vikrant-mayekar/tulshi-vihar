"""(1) SUMMARY REPORT (1): Full A-AB ledger with GST, daily expenses, deductions, and bottom amount."""

from __future__ import annotations

import sys
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, ttk

from tulsi.exporting import summary_csv
from tulsi.money import format_rupees
from tulsi.periods import days_in_month, format_date, is_sunday, sheet_title
from tulsi.summary_math import (
    BREAKDOWN_KEYS,
    DEDUCTION_LINK_MAP,
    SUMMARY_COLUMNS,
    compute_day_summary,
    compute_summary_report,
)
from tulsi import theme
from tulsi.widgets import MoneyEntry, ruled_banner, sheet_switch_bar


COL_W = 112
NO_W = 48
DATE_W = 132
LEFT_W = NO_W + DATE_W
HEAD_H = 48
ROW_H = 34
FOOT_ROW_H = 32
FOOT_H = FOOT_ROW_H * 3


class SummaryFrame(tk.Frame):
    def __init__(self, master: tk.Misc, app) -> None:
        super().__init__(master, bg=theme.PAPER)
        self.app = app
        self.year = app.year
        self.month = app.month
        self.company_id = app.company_id
        self.entries: dict[tuple[int, str], MoneyEntry] = {}
        self.calc_labels: dict[tuple[int, str], tk.Label] = {}
        self.total_labels: dict[str, tk.Label] = {}
        self.ded_labels: dict[str, tk.Label] = {}
        self.bal_labels: dict[str, tk.Label] = {}
        self._daily_expenses: dict[int, int] = {}
        self._stored_fields: dict[int, dict[str, int | None]] = {}
        self._custom_net_by_day: dict[int, tuple[int, bool]] = {}
        self._saw_bad = False
        self._build()
        self._load()
        self.app.set_window_title(
            f"{self.app.company_name} — Summary Report (1) — {sheet_title(self.year, self.month)}"
        )
        self.app.set_status(
            "Summary Report (1): I=B..H, J=5% GST, K=I+J, N=Daily Expenses, O=K-L-M-N, X=O-(P..W)."
        )

    def destroy(self) -> None:
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")
        super().destroy()

    def commit_edits(self) -> bool:
        for entry in self.entries.values():
            if not entry.commit():
                entry.focus_set()
                self.app.set_status("Enter amounts as numbers, for example 1050 or 1050.50")
                return False
        return True

    def _build(self) -> None:
        bar = sheet_switch_bar(self, self.app, "summary", on_export=self._export)
        bar.pack(fill="x", padx=16, pady=(12, 8))

        banner, _labels = ruled_banner(
            self,
            [self.app.company_name, "(1) SUMMARY REPORT (1)", sheet_title(self.year, self.month)],
        )
        banner.pack(fill="x", padx=16, pady=(0, 4))

        tk.Label(
            self,
            text=(
                "Daily Expenses (N) come from Daily Payments. "
                "Deductions for P..S, T..W, Y..AB come from sheets (2), (3), (4)."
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

        content_w = COL_W * len(SUMMARY_COLUMNS)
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
        for _code, key, text, _editable in SUMMARY_COLUMNS:
            bg = theme.TODAY if key in {"balance_o", "balance_x"} else theme.PAPER_DEEP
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
            for _code, key, _text, editable in SUMMARY_COLUMNS:
                if editable:
                    self._entry_cell(right, day, key, bg)
                else:
                    cell_bg = theme.TODAY if key in {"balance_o", "balance_x"} else bg
                    self.calc_labels[(day, key)] = self._value_label(
                        right, cell_bg, font=theme.money(11, "bold" if key in {"balance_o", "balance_x"} else "normal")
                    )

        self.left_body.create_window((0, 0), window=left_rows, anchor="nw", width=LEFT_W, height=body_h)
        self.right_body.create_window((0, 0), window=right_rows, anchor="nw", width=content_w, height=body_h)
        self.left_body.configure(scrollregion=(0, 0, LEFT_W, body_h))
        self.right_body.configure(scrollregion=(0, 0, content_w, body_h))
        self.right_head.configure(scrollregion=(0, 0, content_w, HEAD_H))

        yscroll = ttk.Scrollbar(sheet, orient="vertical", command=self._yview)
        yscroll.grid(row=1, column=2, sticky="ns")
        self.right_body.configure(yscrollcommand=yscroll.set)

        # Frozen footer: TOTAL (red tint), DEDUCTION (green tint), BALANCE (header dark green)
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

        for _code, key, _text, _editable in SUMMARY_COLUMNS:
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

        # Bottom Amount strip (Document 1 Page 2)
        bottom_bar = tk.Frame(self, bg=theme.PAPER_DEEP, padx=14, pady=8)
        bottom_bar.pack(fill="x", padx=16, pady=(0, 8))
        tk.Label(
            bottom_bar,
            text="BOTTOM AMOUNT = (O + Y + Z + AA + AB) - (P + Q + R + S + T + U + V + W)",
            bg=theme.PAPER_DEEP,
            fg=theme.MUTED,
            font=theme.ui(10, "bold"),
        ).pack(side="left")
        self.bottom_amount_label = tk.Label(
            bottom_bar,
            text="₹ 0.00",
            bg=theme.HEADER,
            fg=theme.CREAM,
            font=theme.money(13, "bold"),
            padx=14,
            pady=4,
        )
        self.bottom_amount_label.pack(side="right")
        self.bottom_parts_label = tk.Label(
            bottom_bar,
            text="",
            bg=theme.PAPER_DEEP,
            fg=theme.INK,
            font=theme.money(10),
        )
        self.bottom_parts_label.pack(side="right", padx=(0, 14))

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

    def _entry_cell(self, parent: tk.Misc, day: int, key: str, bg: str) -> None:
        cell = tk.Frame(parent, width=COL_W, height=ROW_H, bg=bg)
        cell.pack(side="left")
        cell.pack_propagate(False)
        entry = MoneyEntry(
            cell,
            on_commit=lambda paise, d=day, k=key: self._save(d, k, paise),
            on_change=self.recalculate,
        )
        entry.place(x=5, y=4, width=COL_W - 10, height=ROW_H - 8)
        if not self.app.has_permission("can_entry"):
            entry.configure(state="readonly")
        entry.bind("<Return>", lambda _event, d=day, k=key: self._move(d, k, 1))
        entry.bind("<Down>", lambda _event, d=day, k=key: self._move(d, k, 1))
        entry.bind("<Up>", lambda _event, d=day, k=key: self._move(d, k, -1))
        entry.bind("<Shift-Return>", lambda _event, d=day, k=key: self._move(d, k, -1))
        self.entries[(day, key)] = entry

    def _move(self, day: int, key: str, delta: int) -> str:
        current = self.entries[(day, key)]
        if not current.commit():
            self.app.set_status("Enter amounts as numbers, for example 1050 or 1050.50")
            return "break"
        target = self.entries.get((day + delta, key))
        if target is not None:
            target.focus_set()
        return "break"

    def _save(self, day: int, key: str, paise: int | None) -> None:
        self.app.db.set_sales_field(
            self.year, self.month, day, key, paise, company_id=self.company_id
        )
        day_fields = self._stored_fields.setdefault(day, {})
        day_fields[key] = paise
        if key in BREAKDOWN_KEYS or key == "party_bill":
            c_net, has_c_net = self._custom_net_by_day.get(day, (0, False))
            has_breakdown = has_c_net or any(day_fields.get(k) is not None for k in BREAKDOWN_KEYS)
            if has_breakdown:
                new_net = sum((day_fields.get(k) or 0) for k in (*BREAKDOWN_KEYS, "party_bill")) + c_net
                self.app.db.set_sales_field(
                    self.year, self.month, day, "net_sale", new_net, company_id=self.company_id
                )
                day_fields["net_sale"] = new_net
            elif day_fields.get("net_sale") is None and paise is not None:
                self.app.db.set_sales_field(
                    self.year, self.month, day, "net_sale", paise, company_id=self.company_id
                )
                day_fields["net_sale"] = paise
        self.app.set_status("Saved")

    def _load(self) -> None:
        self._stored_fields = self.app.db.sales_month(
            self.year, self.month, company_id=self.company_id
        )
        self._daily_expenses = self.app.db.daily_expenses_by_day(
            self.year, self.month, company_id=self.company_id
        )
        cols = self.app.db.sales_columns(self.company_id)
        custom_net_ids = {c.id for c in cols if c.is_custom and c.counts_toward_net}
        custom_vals = self.app.db.sales_custom_month(
            self.year, self.month, company_id=self.company_id
        )
        self._custom_net_by_day = {}
        for day in range(1, days_in_month(self.year, self.month) + 1):
            total = 0
            found = False
            for col_id in custom_net_ids:
                if (day, col_id) in custom_vals:
                    total += custom_vals[(day, col_id)]
                    found = True
            self._custom_net_by_day[day] = (total, found)

        for (day, key), entry in self.entries.items():
            fields = self._stored_fields.get(day, {})
            entry.set_paise(fields.get(key))
        self.recalculate()

    def recalculate(self) -> None:
        totals = {key: 0 for _code, key, _text, _ed in SUMMARY_COLUMNS}
        deductions = {key: 0 for _code, key, _text, _ed in SUMMARY_COLUMNS}
        any_bad = False

        for day in range(1, days_in_month(self.year, self.month) + 1):
            stored_day = dict(self._stored_fields.get(day, {}))
            for _code, key, _text, editable in SUMMARY_COLUMNS:
                if not editable:
                    continue
                ok, val = self.entries[(day, key)].read()
                if not ok:
                    any_bad = True
                else:
                    stored_day[key] = val

            c_net, has_c_net = self._custom_net_by_day.get(day, (0, False))
            computed = compute_day_summary(
                stored_day,
                self._daily_expenses.get(day),
                custom_net_paise=c_net,
                has_custom_net=has_c_net,
            )

            for _code, key, _text, editable in SUMMARY_COLUMNS:
                val = computed.get(key)
                if not editable:
                    self.calc_labels[(day, key)].configure(text=format_rupees(val))
                if val is not None:
                    totals[key] += val
                ded_key = DEDUCTION_LINK_MAP.get(key)
                if ded_key is not None:
                    ded_val = stored_day.get(ded_key)
                    if ded_val is not None:
                        deductions[key] += ded_val

        balances = {key: totals[key] - deductions[key] for _c, key, _t, _e in SUMMARY_COLUMNS}
        for _code, key, _text, _editable in SUMMARY_COLUMNS:
            self.total_labels[key].configure(text=format_rupees(totals[key]))
            if key in DEDUCTION_LINK_MAP:
                self.ded_labels[key].configure(text=format_rupees(deductions[key]))
            else:
                self.ded_labels[key].configure(text="NIL")
            self.bal_labels[key].configure(text=format_rupees(balances[key]))

        o_bal = balances["balance_o"]
        del_bank = (
            balances["swiggy_delivery"]
            + balances["zomato_delivery"]
            + balances["app_delivery"]
            + balances["other_delivery"]
        )
        dig_dine_bank = (
            balances["paytm"]
            + balances["cards"]
            + balances["pluxee"]
            + balances["other"]
            + balances["swiggy_dineout"]
            + balances["zomato_dining"]
            + balances["app_dining"]
            + balances["other_dining"]
        )
        bottom = (o_bal + del_bank) - dig_dine_bank
        self.bottom_parts_label.configure(
            text=(
                f"O: {format_rupees(o_bal, symbol=True)}   |   "
                f"Y..AB: {format_rupees(del_bank, symbol=True)}   |   "
                f"P..W: {format_rupees(dig_dine_bank, symbol=True)}"
            )
        )
        self.bottom_amount_label.configure(text=format_rupees(bottom, symbol=True) or "₹ 0.00")

        if any_bad:
            self.app.set_status("Enter amounts as numbers, for example 1050 or 1050.50")
        elif self._saw_bad:
            self.app.set_status("Saved")
        self._saw_bad = any_bad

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
        if not self.commit_edits():
            return
        title = sheet_title(self.year, self.month)
        company_slug = self.app.company_name.replace(" ", "-")
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Export summary report",
            defaultextension=".csv",
            initialfile=f"{company_slug}-Summary-Report-{title}.csv",
            filetypes=[("Excel CSV", "*.csv")],
        )
        if not path:
            return
        Path(path).write_text(
            summary_csv(self.app.db, self.year, self.month, company_id=self.company_id),
            encoding="utf-8-sig",
        )
        self.app.set_status(f"Exported {path}")
