"""Home page: year, month, and the ledger index from the diagram."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from tulsi.catalog import LEDGERS, Ledger
from tulsi.money import format_rupees
from tulsi.periods import MONTHS, MONTH_FULL
from tulsi import theme
from tulsi.widgets import FlatButton


class HomeFrame(tk.Frame):
    def __init__(self, master: tk.Misc, app) -> None:
        super().__init__(master, bg=theme.PAPER)
        self.app = app
        self._build()
        self._apply(announce=False)
        self.app.set_status("Choose a year and month, then open a book.")

    def commit_edits(self) -> bool:
        return True

    def _build(self) -> None:
        header = tk.Frame(self, bg=theme.HEADER)
        header.pack(fill="x")
        tk.Label(
            header,
            text="TULSI VIHAR",
            bg=theme.HEADER,
            fg=theme.CREAM,
            font=theme.title(34),
        ).pack(pady=(20, 0))
        tk.Label(
            header,
            text="SALES AND PAYMENT LEDGERS",
            bg=theme.HEADER,
            fg=theme.BRASS,
            font=theme.ui(11, "bold"),
        ).pack(pady=(2, 18))

        body = tk.Frame(self, bg=theme.PAPER)
        body.pack(fill="both", expand=True)

        selector_border = tk.Frame(body, bg=theme.INK, padx=1, pady=1)
        selector_border.pack(pady=(20, 6))
        selector = tk.Frame(selector_border, bg=theme.PAPER, padx=36, pady=14)
        selector.pack()
        tk.Label(
            selector,
            text="TULSI VIHAR",
            bg=theme.PAPER,
            fg=theme.INK,
            font=theme.ui(16, "bold"),
        ).pack()

        picks = tk.Frame(selector, bg=theme.PAPER)
        picks.pack(pady=(12, 8))
        tk.Label(picks, text="YEAR :", bg=theme.PAPER, fg=theme.INK, font=theme.ui(12, "bold")).pack(
            side="left"
        )
        years = [str(year) for year in range(2020, 2041)]
        if str(self.app.year) not in years:
            years.append(str(self.app.year))
            years.sort()
        self.year_var = tk.StringVar(value=str(self.app.year))
        self.year_box = ttk.Combobox(
            picks,
            textvariable=self.year_var,
            values=years,
            state="readonly",
            width=8,
            font=theme.ui(12),
        )
        self.year_box.pack(side="left", padx=(8, 22))
        tk.Label(picks, text="MONTH :", bg=theme.PAPER, fg=theme.INK, font=theme.ui(12, "bold")).pack(
            side="left"
        )
        self.month_var = tk.StringVar(value=MONTHS[self.app.month - 1])
        self.month_box = ttk.Combobox(
            picks,
            textvariable=self.month_var,
            values=MONTHS,
            state="readonly",
            width=8,
            font=theme.ui(12),
        )
        self.month_box.pack(side="left", padx=(8, 0))
        self.year_box.bind("<<ComboboxSelected>>", lambda _event: self._apply(False))
        self.month_box.bind("<<ComboboxSelected>>", lambda _event: self._apply(False))
        FlatButton(selector, "OK", lambda: self._apply(True), padx=28, pady=6).pack(pady=(6, 2))

        table_border = tk.Frame(body, bg=theme.INK, padx=1, pady=1)
        table_border.pack(fill="both", expand=True, padx=36, pady=(12, 16))
        table = tk.Frame(table_border, bg=theme.PAPER)
        table.pack(fill="both", expand=True)

        title_row = tk.Frame(table, bg=theme.PAPER)
        title_row.pack(fill="x", padx=14, pady=(10, 0))
        tk.Label(
            title_row,
            text="TULSI VIHAR",
            bg=theme.PAPER,
            fg=theme.INK,
            font=theme.ui(13, "bold"),
        ).pack(side="left")
        self.period_heading = tk.Label(
            title_row,
            text="",
            bg=theme.PAPER,
            fg=theme.INK,
            font=theme.ui(12, "bold"),
        )
        self.period_heading.pack(side="right")

        columns = tk.Frame(table, bg=theme.PAPER_DEEP)
        columns.pack(fill="x", pady=(10, 0))
        self._column_label(columns, "NO", 8).pack(side="left", padx=(14, 0), pady=6)
        self._column_label(columns, "TYPE OF LEDGER", 24).pack(side="left", padx=8, pady=6)
        self._column_label(columns, "PERIOD TOTAL", 16).pack(side="right", padx=(0, 52), pady=6)

        self.rows_host = tk.Frame(table, bg=theme.PAPER)
        self.rows_host.pack(fill="both", expand=True)

        footer = tk.Frame(self, bg=theme.PAPER_DEEP)
        footer.pack(fill="x")
        tk.Label(
            footer,
            text=(
                "The sales total is gross sale. Daily, weekly and monthly totals are for the month shown. "
                "Quarterly, half-yearly and yearly totals cover the period that contains that month."
            ),
            bg=theme.PAPER_DEEP,
            fg=theme.MUTED,
            font=theme.ui(10),
            wraplength=760,
            justify="left",
        ).pack(side="left", padx=16, pady=8)
        FlatButton(footer, "BACKUP", self.app.backup, bg=theme.HEADER, padx=14, pady=6).pack(
            side="right", padx=16, pady=8
        )

    def _column_label(self, parent: tk.Misc, text: str, width: int) -> tk.Label:
        return tk.Label(
            parent,
            text=text,
            bg=theme.PAPER_DEEP,
            fg=theme.MUTED,
            font=theme.ui(10, "bold"),
            width=width,
            anchor="w",
        )

    def _apply(self, announce: bool) -> None:
        year = int(self.year_var.get())
        month = MONTHS.index(self.month_var.get()) + 1
        self.app.set_period(year, month)
        self.period_heading.configure(text=f"YEAR : {year}      MONTH : {MONTHS[month - 1]}")
        self._paint_rows()
        if announce:
            self.app.set_status(f"Opened {MONTH_FULL[month - 1]} {year}")

    def _period_total(self, ledger: Ledger) -> str:
        if ledger.kind == "sales":
            paise, has_data = self.app.db.sales_gross_total(self.app.year, self.app.month)
        else:
            paise, has_data = self.app.db.payment_total(
                ledger.id, ledger.kind, self.app.year, self.app.month
            )
        if not has_data:
            return "—"
        return format_rupees(paise, symbol=True)

    def _paint_rows(self) -> None:
        for child in self.rows_host.winfo_children():
            child.destroy()
        for index, ledger in enumerate(LEDGERS):
            bg = theme.PAPER if index % 2 == 0 else theme.WHITE
            row = tk.Frame(self.rows_host, bg=bg, cursor="hand2")
            row.pack(fill="x")
            number = tk.Label(
                row,
                text=f"{ledger.number:02d}",
                bg=bg,
                fg=theme.INK,
                font=theme.money(12),
                width=6,
            )
            name = tk.Label(
                row,
                text=ledger.name,
                bg=bg,
                fg=theme.INK,
                font=theme.ui(13, "bold"),
                anchor="w",
            )
            total = tk.Label(
                row,
                text=self._period_total(ledger),
                bg=bg,
                fg=theme.INK,
                font=theme.money(12),
                width=16,
                anchor="e",
            )
            arrow = tk.Label(
                row,
                text="▶",
                bg=bg,
                fg=theme.HEADER,
                font=theme.ui(11, "bold"),
                width=4,
            )
            number.pack(side="left", padx=(14, 0), pady=7)
            name.pack(side="left", fill="x", padx=8, pady=7)
            arrow.pack(side="right", padx=(0, 10))
            total.pack(side="right", padx=(0, 8))
            widgets = (row, number, name, total, arrow)

            def open_ledger(_event: tk.Event | None = None, ledger_id: str = ledger.id) -> None:
                self.app.open_ledger(ledger_id)

            def on_enter(_event: tk.Event, items=widgets) -> None:
                for item in items:
                    item.configure(bg=theme.TODAY)

            def on_leave(_event: tk.Event, items=widgets, color=bg, host=row) -> None:
                x, y = host.winfo_pointerxy()
                target = host.winfo_containing(x, y)
                while target is not None:
                    if target is host:
                        return
                    target = target.master
                for item in items:
                    item.configure(bg=color)

            for widget in widgets:
                widget.bind("<Button-1>", open_ledger)
                widget.bind("<Enter>", on_enter)
                widget.bind("<Leave>", on_leave)
                widget.configure(cursor="hand2")
