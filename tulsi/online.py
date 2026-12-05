"""Online business sheets (2) Digital Payment, (3) Online Dine In, (4) Online Delivery."""

from __future__ import annotations

import sys
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, ttk

from tulsi.catalog import get_online_sheet
from tulsi.exporting import online_sheet_csv
from tulsi.money import format_rupees
from tulsi.periods import days_in_month, format_date, is_sunday, sheet_title
from tulsi import theme
from tulsi.widgets import MoneyEntry, ruled_banner, sheet_switch_bar


COL_W = 108
NO_W = 48
DATE_W = 132
LEFT_W = NO_W + DATE_W
HEAD_H = 54
ROW_H = 34
TOTAL_H = 40


class OnlineBusinessFrame(tk.Frame):
    def __init__(self, master: tk.Misc, app, sheet_id: str) -> None:
        super().__init__(master, bg=theme.PAPER)
        self.app = app
        self.sheet = get_online_sheet(sheet_id)
        self.year = app.year
        self.month = app.month
        self.company_id = app.company_id
        self.entries: dict[tuple[int, str], MoneyEntry] = {}
        self.bank_labels: dict[tuple[int, str], tk.Label] = {}
        self.total_labels: dict[str, tk.Label] = {}
        self._saw_bad = False
        self._build()
        self._load()
        self.app.set_window_title(
            f"{self.app.company_name} — {self.sheet.title} — {sheet_title(self.year, self.month)}"
        )
        self.app.set_status("BANK = Amount - Deduction. Changes sync automatically with Summary Report (1).")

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
        bar = sheet_switch_bar(self, self.app, self.sheet.id, on_export=self._export)
        bar.pack(fill="x", padx=16, pady=(12, 8))

        banner, _labels = ruled_banner(
            self,
            [self.app.company_name, self.sheet.title, sheet_title(self.year, self.month)],
        )
        banner.pack(fill="x", padx=16, pady=(0, 4))

        tk.Label(
            self,
            text=(
                "Each channel computes BANK = AMOUNT - DEDUCTION. "
                "Deductions and amounts automatically flow to Summary Report (1)."
            ),
            bg=theme.PAPER,
            fg=theme.MUTED,
            font=theme.ui(10),
            anchor="w",
        ).pack(fill="x", padx=18, pady=(0, 6))

        sheet_box = tk.Frame(self, bg=theme.PAPER)
        sheet_box.pack(fill="both", expand=True, padx=16, pady=(0, 8))
        sheet_box.grid_columnconfigure(0, minsize=LEFT_W)
        sheet_box.grid_columnconfigure(1, weight=1)
        sheet_box.grid_rowconfigure(1, weight=1)

        # 4 channels * 3 sub-columns = 12 columns
        col_specs: list[tuple[str, str, str]] = []
        for ch in self.sheet.channels:
            col_specs.append((ch.amount_key, f"{ch.label}\n({ch.summary_code})", "amount"))
            col_specs.append((ch.deduction_key, "DEDUCTION", "deduction"))
            col_specs.append((f"{ch.amount_key}_bank", "BANK", "bank"))
        self.col_specs = col_specs

        content_w = COL_W * len(col_specs)
        days = days_in_month(self.year, self.month)
        body_h = days * ROW_H

        self.left_head = tk.Frame(sheet_box, width=LEFT_W, height=HEAD_H, bg=theme.PAPER_DEEP)
        self.left_head.grid(row=0, column=0, sticky="nw")
        self.left_head.pack_propagate(False)
        self._placed_label(self.left_head, "NO", 0, NO_W, theme.PAPER_DEEP, theme.ui(10, "bold"), height=HEAD_H)
        self._placed_label(self.left_head, "DATE", NO_W, DATE_W, theme.PAPER_DEEP, theme.ui(10, "bold"), height=HEAD_H)

        self.right_head = tk.Canvas(sheet_box, height=HEAD_H, bg=theme.PAPER_DEEP, highlightthickness=0)
        self.right_head.grid(row=0, column=1, sticky="ew")
        head_frame = tk.Frame(self.right_head, width=content_w, height=HEAD_H, bg=theme.PAPER_DEEP)
        head_frame.pack_propagate(False)
        for _key, label, kind in col_specs:
            bg = theme.TODAY if kind == "bank" else theme.PAPER_DEEP
            self._header_cell(head_frame, label, bg=bg)
        self.right_head.create_window((0, 0), window=head_frame, anchor="nw", width=content_w, height=HEAD_H)

        self.left_body = tk.Canvas(sheet_box, width=LEFT_W, bg=theme.PAPER, highlightthickness=0)
        self.left_body.grid(row=1, column=0, sticky="ns")
        left_rows = tk.Frame(self.left_body, width=LEFT_W, height=body_h, bg=theme.PAPER)
        left_rows.pack_propagate(False)

        self.right_body = tk.Canvas(sheet_box, bg=theme.PAPER, highlightthickness=0)
        self.right_body.grid(row=1, column=1, sticky="nsew")
        right_rows = tk.Frame(self.right_body, width=content_w, height=body_h, bg=theme.PAPER)
        right_rows.pack_propagate(False)

        today = date.today()
        for day in range(1, days + 1):
            bg = self._row_color(day, today)
            left = tk.Frame(left_rows, width=LEFT_W, height=ROW_H, bg=bg)
            left.pack()
            left.pack_propagate(False)
            self._placed_label(left, f"{day:02d}", 0, NO_W, bg, theme.money(11), anchor="center")
            self._placed_label(
                left,
                format_date(self.year, self.month, day),
                NO_W,
                DATE_W,
                bg,
                theme.money(11),
                anchor="w",
                padx=8,
            )
            right = tk.Frame(right_rows, width=content_w, height=ROW_H, bg=bg)
            right.pack()
            right.pack_propagate(False)
            for key, _label, kind in col_specs:
                if kind == "bank":
                    self.bank_labels[(day, key)] = self._value_label(
                        right, theme.TODAY, font=theme.money(11, "bold")
                    )
                else:
                    self._entry_cell(right, day, key, bg)

        self.left_body.create_window((0, 0), window=left_rows, anchor="nw", width=LEFT_W, height=body_h)
        self.right_body.create_window((0, 0), window=right_rows, anchor="nw", width=content_w, height=body_h)
        self.left_body.configure(scrollregion=(0, 0, LEFT_W, body_h))
        self.right_body.configure(scrollregion=(0, 0, content_w, body_h))
        self.right_head.configure(scrollregion=(0, 0, content_w, HEAD_H))

        yscroll = ttk.Scrollbar(sheet_box, orient="vertical", command=self._yview)
        yscroll.grid(row=1, column=2, sticky="ns")
        self.right_body.configure(yscrollcommand=yscroll.set)

        left_total = tk.Frame(sheet_box, width=LEFT_W, height=TOTAL_H, bg=theme.HEADER)
        left_total.grid(row=2, column=0, sticky="nw")
        left_total.pack_propagate(False)
        tk.Label(
            left_total,
            text="TOTAL",
            bg=theme.HEADER,
            fg=theme.CREAM,
            font=theme.ui(12, "bold"),
        ).place(x=NO_W, y=0, width=DATE_W, height=TOTAL_H)

        self.right_total = tk.Canvas(sheet_box, height=TOTAL_H, bg=theme.HEADER, highlightthickness=0)
        self.right_total.grid(row=2, column=1, sticky="ew")
        total_frame = tk.Frame(self.right_total, width=content_w, height=TOTAL_H, bg=theme.HEADER)
        total_frame.pack_propagate(False)
        for key, _label, _kind in col_specs:
            self.total_labels[key] = self._value_label(
                total_frame,
                theme.HEADER,
                fg=theme.CREAM,
                font=theme.money(11, "bold"),
                height=TOTAL_H,
            )
        self.right_total.create_window((0, 0), window=total_frame, anchor="nw", width=content_w, height=TOTAL_H)
        self.right_total.configure(scrollregion=(0, 0, content_w, TOTAL_H))

        xscroll = ttk.Scrollbar(sheet_box, orient="horizontal", command=self._xview)
        xscroll.grid(row=3, column=1, sticky="ew")
        self.right_body.configure(xscrollcommand=xscroll.set)

        self.bind_all("<MouseWheel>", self._wheel)
        self.bind_all("<Button-4>", self._wheel)
        self.bind_all("<Button-5>", self._wheel)

        if today.year == self.year and today.month == self.month and days > 1:
            start = max(0, (today.day - 3) / days)
            self.left_body.yview_moveto(start)
            self.right_body.yview_moveto(start)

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
            font=theme.ui(9, "bold"),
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
        self.app.set_status("Saved")

    def _load(self) -> None:
        stored = self.app.db.sales_month(self.year, self.month, company_id=self.company_id)
        for (day, key), entry in self.entries.items():
            fields = stored.get(day, {})
            entry.set_paise(fields.get(key))
        self.recalculate()

    def recalculate(self) -> None:
        totals = {key: 0 for key, _label, _kind in self.col_specs}
        any_bad = False
        for day in range(1, days_in_month(self.year, self.month) + 1):
            for ch in self.sheet.channels:
                amt_ok, amt = self.entries[(day, ch.amount_key)].read()
                ded_ok, ded = self.entries[(day, ch.deduction_key)].read()
                if not amt_ok or not ded_ok:
                    any_bad = True
                    bank: int | None = None
                else:
                    if amt is not None:
                        totals[ch.amount_key] += amt
                    if ded is not None:
                        totals[ch.deduction_key] += ded
                    if amt is not None or ded is not None:
                        bank = (amt or 0) - (ded or 0)
                        totals[f"{ch.amount_key}_bank"] += bank
                    else:
                        bank = None
                self.bank_labels[(day, f"{ch.amount_key}_bank")].configure(text=format_rupees(bank))

        for key, _label, _kind in self.col_specs:
            self.total_labels[key].configure(text=format_rupees(totals[key]))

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
        self.right_total.xview(*args)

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
        slug = self.sheet.id.upper()
        path = filedialog.asksaveasfilename(
            parent=self,
            title=f"Export {self.sheet.title}",
            defaultextension=".csv",
            initialfile=f"{company_slug}-{slug}-{title}.csv",
            filetypes=[("Excel CSV", "*.csv")],
        )
        if not path:
            return
        Path(path).write_text(
            online_sheet_csv(self.app.db, self.sheet.id, self.year, self.month, company_id=self.company_id),
            encoding="utf-8-sig",
        )
        self.app.set_status(f"Exported {path}")
