"""Home page: company, year, month, ledger index, summary/online books, dashboard & reports."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from tulsi.catalog import Ledger
from tulsi.money import format_rupees
from tulsi.periods import MONTHS, MONTH_FULL
from tulsi import theme
from tulsi.widgets import FlatButton


class HomeFrame(tk.Frame):
    def __init__(self, master: tk.Misc, app) -> None:
        super().__init__(master, bg=theme.PAPER)
        self.app = app
        self._companies_by_name: dict[str, int] = {}
        self._sales_expanded = True
        self._build()
        self._apply(announce=False)
        self.app.set_status("Choose a company, year, and month, then open a book or report.")

    def destroy(self) -> None:
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")
        super().destroy()

    def commit_edits(self) -> bool:
        return True

    def _build(self) -> None:
        header = tk.Frame(self, bg=theme.HEADER)
        header.pack(fill="x")

        top_strip = tk.Frame(header, bg=theme.HEADER)
        top_strip.pack(fill="x", padx=20, pady=(14, 4))

        title_col = tk.Frame(top_strip, bg=theme.HEADER)
        title_col.pack(side="left")
        self.header_company = tk.Label(
            title_col,
            text=self.app.company_name,
            bg=theme.HEADER,
            fg=theme.CREAM,
            font=theme.title(30),
        )
        self.header_company.pack(anchor="w")
        tk.Label(
            title_col,
            text="SALES, SUMMARY, PAYMENT LEDGERS & BUSINESS REPORTS",
            bg=theme.HEADER,
            fg=theme.BRASS,
            font=theme.ui(10, "bold"),
        ).pack(anchor="w", pady=(2, 8))

        nav_actions = tk.Frame(top_strip, bg=theme.HEADER)
        nav_actions.pack(side="right", pady=6)
        user = self.app.current_user
        user_tag = f"{user.role.upper()}: {user.username}" if user else "GUEST"
        self.role_btn = FlatButton(
            nav_actions,
            f"{user_tag}  |  LOGOUT",
            self.app.logout,
            bg=theme.BRASS if self.app.is_owner else theme.HEADER_DEEP,
            hover=theme.BRASS_DARK,
            font=theme.ui(10, "bold"),
            padx=12,
            pady=6,
        )
        self.role_btn.pack(side="left", padx=(0, 8))

        self.dash_btn = FlatButton(
            nav_actions,
            "DASHBOARD",
            lambda: self.app.open_dashboard("companies"),
            bg=theme.HEADER_DEEP,
            font=theme.ui(10, "bold"),
            padx=12,
            pady=6,
        )
        self.dash_btn.pack(side="left", padx=(0, 8))
        self.dash_btn.set_enabled(self.app.has_permission("can_dashboard"))

        self.rep_btn = FlatButton(
            nav_actions,
            "BUSINESS REPORTS",
            lambda: self.app.open_reports("table"),
            bg=theme.HEADER_DEEP,
            font=theme.ui(10, "bold"),
            padx=12,
            pady=6,
        )
        self.rep_btn.pack(side="left", padx=(0, 8))
        self.rep_btn.set_enabled(self.app.has_permission("can_reports"))

        self.chart_btn = FlatButton(
            nav_actions,
            "GRAPHICS / TREND",
            lambda: self.app.open_reports("chart"),
            bg=theme.HEADER_DEEP,
            font=theme.ui(10, "bold"),
            padx=12,
            pady=6,
        )
        self.chart_btn.pack(side="left", padx=(0, 8))
        self.chart_btn.set_enabled(self.app.has_permission("can_reports"))

        self.clear_btn = FlatButton(
            nav_actions,
            "DATA CLEAR",
            self.app.open_data_clear,
            bg=theme.DANGER,
            hover="#6E2222",
            font=theme.ui(10, "bold"),
            padx=12,
            pady=6,
        )
        self.clear_btn.pack(side="left")
        self.clear_btn.set_enabled(self.app.has_permission("can_data_clear"))

        body = tk.Frame(self, bg=theme.PAPER)
        body.pack(fill="both", expand=True)

        # Selector card (Document 2 Page 1 + Company Selector)
        selector_border = tk.Frame(body, bg=theme.INK, padx=1, pady=1)
        selector_border.pack(pady=(14, 6))
        selector = tk.Frame(selector_border, bg=theme.PAPER, padx=28, pady=12)
        selector.pack()

        picks = tk.Frame(selector, bg=theme.PAPER)
        picks.pack()

        companies = self.app.db.companies()
        self._companies_by_name = {c.name: c.id for c in companies}
        tk.Label(picks, text="COMPANY :", bg=theme.PAPER, fg=theme.INK, font=theme.ui(11, "bold")).pack(
            side="left"
        )
        self.company_var = tk.StringVar(value=self.app.company_name)
        self.company_box = ttk.Combobox(
            picks,
            textvariable=self.company_var,
            values=[c.name for c in companies],
            state="readonly",
            width=22,
            font=theme.ui(11),
        )
        self.company_box.pack(side="left", padx=(8, 18))

        tk.Label(picks, text="YEAR :", bg=theme.PAPER, fg=theme.INK, font=theme.ui(11, "bold")).pack(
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
            width=7,
            font=theme.ui(11),
        )
        self.year_box.pack(side="left", padx=(8, 18))

        tk.Label(picks, text="MONTH :", bg=theme.PAPER, fg=theme.INK, font=theme.ui(11, "bold")).pack(
            side="left"
        )
        self.month_var = tk.StringVar(value=MONTHS[self.app.month - 1])
        self.month_box = ttk.Combobox(
            picks,
            textvariable=self.month_var,
            values=MONTHS,
            state="readonly",
            width=7,
            font=theme.ui(11),
        )
        self.month_box.pack(side="left", padx=(8, 16))
        FlatButton(picks, "OK", lambda: self._apply(True), padx=22, pady=5).pack(side="left")

        self.company_box.bind("<<ComboboxSelected>>", lambda _event: self._apply(False))
        self.year_box.bind("<<ComboboxSelected>>", lambda _event: self._apply(False))
        self.month_box.bind("<<ComboboxSelected>>", lambda _event: self._apply(False))

        # Ledger Index Table (Document 2 Page 1)
        table_border = tk.Frame(body, bg=theme.INK, padx=1, pady=1)
        table_border.pack(fill="both", expand=True, padx=32, pady=(8, 8))
        table = tk.Frame(table_border, bg=theme.PAPER)
        table.pack(fill="both", expand=True)

        title_row = tk.Frame(table, bg=theme.PAPER)
        title_row.pack(fill="x", padx=14, pady=(8, 0))
        self.table_company = tk.Label(
            title_row,
            text=self.app.company_name,
            bg=theme.PAPER,
            fg=theme.INK,
            font=theme.ui(13, "bold"),
        )
        self.table_company.pack(side="left")
        self.period_heading = tk.Label(
            title_row,
            text="",
            bg=theme.PAPER,
            fg=theme.INK,
            font=theme.ui(12, "bold"),
        )
        self.period_heading.pack(side="right")

        columns = tk.Frame(table, bg=theme.PAPER_DEEP)
        columns.pack(fill="x", pady=(8, 0))
        self._column_label(columns, "NO", 8).pack(side="left", padx=(14, 0), pady=5)
        self._column_label(columns, "TYPE OF LEDGER", 26).pack(side="left", padx=8, pady=5)
        self._column_label(columns, "PERIOD TOTAL", 16).pack(side="right", padx=(0, 52), pady=5)

        scroll_wrap = tk.Frame(table, bg=theme.PAPER)
        scroll_wrap.pack(fill="both", expand=True)
        self.ledger_canvas = tk.Canvas(scroll_wrap, bg=theme.PAPER, highlightthickness=0)
        self.ledger_canvas.pack(side="left", fill="both", expand=True)
        lscroll = ttk.Scrollbar(scroll_wrap, orient="vertical", command=self.ledger_canvas.yview)
        lscroll.pack(side="right", fill="y")
        self.ledger_canvas.configure(yscrollcommand=lscroll.set)

        self.rows_host = tk.Frame(self.ledger_canvas, bg=theme.PAPER)
        self.ledger_win = self.ledger_canvas.create_window((0, 0), window=self.rows_host, anchor="nw")
        self.rows_host.bind(
            "<Configure>", lambda _e: self.ledger_canvas.configure(scrollregion=self.ledger_canvas.bbox("all"))
        )
        self.ledger_canvas.bind(
            "<Configure>", lambda e: self.ledger_canvas.itemconfigure(self.ledger_win, width=e.width)
        )

        # Summary & Online Sheets Bar (Document 1 Pages 1-4)
        doc1_bar = tk.Frame(body, bg=theme.PAPER_DEEP, padx=16, pady=8)
        doc1_bar.pack(fill="x", padx=32, pady=(0, 8))
        tk.Label(
            doc1_bar,
            text="SUMMARY & ONLINE SHEETS :",
            bg=theme.PAPER_DEEP,
            fg=theme.MUTED,
            font=theme.ui(10, "bold"),
        ).pack(side="left", padx=(0, 10))
        FlatButton(
            doc1_bar,
            "(1) SUMMARY REPORT",
            self.app.open_summary,
            bg=theme.HEADER,
            font=theme.ui(10, "bold"),
            padx=12,
            pady=5,
        ).pack(side="left", padx=(0, 8))
        FlatButton(
            doc1_bar,
            "(2) ONLINE DIGITAL PAYMENT",
            lambda: self.app.open_online("digital"),
            bg=theme.BRASS,
            hover=theme.BRASS_DARK,
            font=theme.ui(10, "bold"),
            padx=12,
            pady=5,
        ).pack(side="left", padx=(0, 8))
        FlatButton(
            doc1_bar,
            "(3) ONLINE DINE IN BUSINESS",
            lambda: self.app.open_online("dine_in"),
            bg=theme.BRASS,
            hover=theme.BRASS_DARK,
            font=theme.ui(10, "bold"),
            padx=12,
            pady=5,
        ).pack(side="left", padx=(0, 8))
        FlatButton(
            doc1_bar,
            "(4) ONLINE DELIVERY BUSINESS",
            lambda: self.app.open_online("delivery"),
            bg=theme.BRASS,
            hover=theme.BRASS_DARK,
            font=theme.ui(10, "bold"),
            padx=12,
            pady=5,
        ).pack(side="left", padx=(0, 8))
        FlatButton(
            doc1_bar,
            "GST REPORT",
            self.app.open_gst_report,
            bg=theme.HEADER,
            font=theme.ui(10, "bold"),
            padx=12,
            pady=5,
        ).pack(side="left")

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
        ).pack(side="left", padx=16, pady=7)
        self.backup_btn = FlatButton(
            footer, "BACKUP", self.app.backup, bg=theme.HEADER, padx=14, pady=5
        )
        self.backup_btn.pack(side="right", padx=16, pady=7)
        self.backup_btn.set_enabled(self.app.has_permission("can_backup"))

        self.bind_all("<MouseWheel>", self._wheel)
        self.bind_all("<Button-4>", self._wheel)
        self.bind_all("<Button-5>", self._wheel)

    def _wheel(self, event: tk.Event) -> None:
        if self.rows_host.winfo_height() <= self.ledger_canvas.winfo_height():
            return
        if getattr(event, "delta", 0):
            step = int(-event.delta / 120) if abs(event.delta) >= 120 else (-1 if event.delta > 0 else 1)
        elif getattr(event, "num", None) == 4:
            step = -1
        elif getattr(event, "num", None) == 5:
            step = 1
        else:
            return
        self.ledger_canvas.yview_scroll(step, "units")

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
        selected_company = self.company_var.get()
        if selected_company in self._companies_by_name:
            self.app.set_company(self._companies_by_name[selected_company])
        year = int(self.year_var.get())
        month = MONTHS.index(self.month_var.get()) + 1
        self.app.set_period(year, month)

        self.header_company.configure(text=self.app.company_name)
        self.table_company.configure(text=self.app.company_name)
        self.period_heading.configure(text=f"YEAR : {year}      MONTH : {MONTHS[month - 1]}")
        self._paint_rows()
        if announce:
            self.app.set_status(f"Opened {self.app.company_name} — {MONTH_FULL[month - 1]} {year}")

    def _period_total(self, ledger: Ledger) -> str:
        cid = self.app.company_id
        if ledger.kind == "sales":
            paise, has_data = self.app.db.sales_gross_total(self.app.year, self.app.month, company_id=cid)
        else:
            paise, has_data = self.app.db.payment_total(
                ledger.id, ledger.kind, self.app.year, self.app.month, company_id=cid
            )
        if not has_data:
            return "—"
        return format_rupees(paise, symbol=True)

    def _toggle_sales(self) -> None:
        self._sales_expanded = not self._sales_expanded
        self._paint_rows()

    def _bind_row_events(self, host: tk.Frame, widgets: tuple[tk.Widget, ...], base_bg: str, command) -> None:
        def on_click(_event: tk.Event | None = None) -> None:
            command()

        def on_enter(_event: tk.Event, items=widgets) -> None:
            for item in items:
                item.configure(bg=theme.TODAY)

        def on_leave(_event: tk.Event, items=widgets, color=base_bg, parent=host) -> None:
            x, y = parent.winfo_pointerxy()
            target = parent.winfo_containing(x, y)
            while target is not None:
                if target is parent:
                    return
                target = target.master
            for item in items:
                item.configure(bg=color)

        for widget in widgets:
            widget.bind("<Button-1>", on_click)
            widget.bind("<Enter>", on_enter)
            widget.bind("<Leave>", on_leave)
            widget.configure(cursor="hand2")

    def _paint_rows(self) -> None:
        for child in self.rows_host.winfo_children():
            child.destroy()
        ledgers = self.app.db.ledger_types(self.app.company_id)
        for index, ledger in enumerate(ledgers):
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
                font=theme.ui(12, "bold"),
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
            arrow_txt = ("▼" if self._sales_expanded else "▶") if ledger.kind == "sales" else "▶"
            arrow = tk.Label(
                row,
                text=arrow_txt,
                bg=bg,
                fg=theme.HEADER,
                font=theme.ui(11, "bold"),
                width=4,
            )
            number.pack(side="left", padx=(14, 0), pady=6)
            name.pack(side="left", fill="x", padx=8, pady=6)
            arrow.pack(side="right", padx=(0, 10))
            total.pack(side="right", padx=(0, 8))
            widgets = (row, number, name, total, arrow)

            if ledger.kind == "sales":
                self._bind_row_events(row, widgets, bg, self._toggle_sales)
                if self._sales_expanded:
                    sub_items = (
                        ("(1)", "SUMMARY REPORT", self.app.open_summary),
                        ("(2)", "ONLINE - DIGITAL - PAYMENT", lambda: self.app.open_online("digital")),
                        ("(3)", "ONLINE DINE IN BUSINESS", lambda: self.app.open_online("dine_in")),
                        ("(4)", "ONLINE DELIVERY BUSINESS", lambda: self.app.open_online("delivery")),
                        ("GST", "GST REPORT DOWNLOAD (A–K + P–AB)", self.app.open_gst_report),
                        ("•", "SALES DATA (DAILY ENTRY)", lambda: self.app.open_ledger("sales")),
                    )
                    for sub_code, sub_label, sub_cmd in sub_items:
                        sub_bg = theme.PAPER_DEEP
                        sub_row = tk.Frame(self.rows_host, bg=sub_bg, cursor="hand2")
                        sub_row.pack(fill="x")
                        prefix = tk.Label(
                            sub_row,
                            text=f"↳ {sub_code}",
                            bg=sub_bg,
                            fg=theme.HEADER,
                            font=theme.money(10, "bold"),
                            width=8,
                            anchor="e",
                        )
                        lbl = tk.Label(
                            sub_row,
                            text=sub_label,
                            bg=sub_bg,
                            fg=theme.INK,
                            font=theme.ui(10, "bold"),
                            anchor="w",
                        )
                        sub_arrow = tk.Label(
                            sub_row,
                            text="▶",
                            bg=sub_bg,
                            fg=theme.BRASS_DARK,
                            font=theme.ui(9, "bold"),
                            width=4,
                        )
                        prefix.pack(side="left", padx=(42, 4), pady=4)
                        lbl.pack(side="left", fill="x", padx=4, pady=4)
                        sub_arrow.pack(side="right", padx=(0, 10))
                        self._bind_row_events(sub_row, (sub_row, prefix, lbl, sub_arrow), sub_bg, sub_cmd)
            else:
                self._bind_row_events(
                    row, widgets, bg, lambda lid=ledger.id: self.app.open_ledger(lid)
                )
