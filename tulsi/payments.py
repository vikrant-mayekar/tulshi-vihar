"""Payment books. Each printed description is a line; the amount is for one page."""

from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from tulsi.catalog import Ledger
from tulsi.exporting import payments_csv
from tulsi.money import format_rupees
from tulsi.periods import (
    add_months,
    banner_period,
    days_in_month,
    period_caption,
    period_key,
    quarter_of,
    sheet_title,
    weeks_in_month,
)
from tulsi import theme
from tulsi.widgets import FlatButton, MoneyEntry, ask_text, ruled_banner


class PaymentFrame(tk.Frame):
    def __init__(self, master: tk.Misc, app, ledger: Ledger) -> None:
        super().__init__(master, bg=theme.PAPER)
        self.app = app
        self.ledger = ledger
        self.company_id = app.company_id
        self.day = 1
        self.week = 1
        self.categories = []
        self.entries: dict[int, MoneyEntry] = {}
        self.row_frames: dict[int, tk.Frame] = {}
        self.name_labels: dict[int, tk.Label] = {}
        self.search_var = tk.StringVar()
        self.filled_only = tk.BooleanVar(value=False)
        self._saw_bad = False
        self._build()
        self.reload_categories()
        self._refresh_title()
        self.app.set_status("Leave a line blank when there is nothing to enter. The total is for this page.")

    def destroy(self) -> None:
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")
        super().destroy()

    def commit_edits(self) -> bool:
        for entry in self.entries.values():
            if not entry.commit():
                entry.focus_set()
                self.app.set_status("Enter amounts as numbers, for example 250 or 250.50")
                return False
        return True

    def _build(self) -> None:
        bar = tk.Frame(self, bg=theme.PAPER)
        bar.pack(fill="x", padx=16, pady=(12, 8))
        FlatButton(bar, "←  BACK", self.app.show_home, bg=theme.HEADER).pack(side="left")
        export_text = "EXPORT MONTH" if self.ledger.kind in {"daily", "weekly"} else "EXPORT"
        self.export_btn = FlatButton(
            bar, export_text, self._export, bg=theme.BRASS, hover=theme.BRASS_DARK
        )
        self.export_btn.pack(side="right")
        self.export_btn.set_enabled(self.app.has_permission("can_export"))

        self.banner, self.banner_labels = ruled_banner(self, [self.app.company_name, self.ledger.name, ""])
        self.banner.pack(fill="x", padx=16)

        nav = tk.Frame(self, bg=theme.PAPER)
        nav.pack(fill="x", padx=16, pady=(10, 4))
        self.prev_btn = FlatButton(nav, "◀  PREVIOUS", lambda: self._shift(-1), bg=theme.HEADER, padx=12, pady=6)
        self.prev_btn.pack(side="left")
        self.next_btn = FlatButton(nav, "NEXT  ▶", lambda: self._shift(1), bg=theme.HEADER, padx=12, pady=6)
        self.next_btn.pack(side="right")
        self.date_label = tk.Label(
            nav,
            text="",
            bg=theme.PAPER,
            fg=theme.INK,
            font=theme.ui(14, "bold"),
        )
        self.date_label.pack(side="left", expand=True, fill="x")

        tools = tk.Frame(self, bg=theme.PAPER)
        tools.pack(fill="x", padx=16, pady=(0, 8))
        tk.Label(tools, text="FIND", bg=theme.PAPER, fg=theme.MUTED, font=theme.ui(10, "bold")).pack(
            side="left"
        )
        search = tk.Entry(
            tools,
            textvariable=self.search_var,
            font=theme.ui(12),
            bg=theme.WHITE,
            fg=theme.INK,
            relief="flat",
            highlightthickness=1,
            highlightbackground=theme.LINE,
            highlightcolor=theme.BRASS,
            width=28,
        )
        search.pack(side="left", padx=(8, 16), ipady=4)
        self.search_var.trace_add("write", lambda *_args: self._apply_filter())
        ttk.Checkbutton(
            tools,
            text="Filled only",
            variable=self.filled_only,
            command=self._apply_filter,
        ).pack(side="left")
        self.add_line_btn = FlatButton(tools, "ADD LINE", self._ask_add, bg=theme.HEADER, padx=12, pady=5)
        self.add_line_btn.pack(side="right")
        self.add_line_btn.set_enabled(self.app.has_permission("can_add_line"))

        table = tk.Frame(self, bg=theme.PAPER)
        table.pack(fill="both", expand=True, padx=16, pady=(0, 8))
        table.grid_columnconfigure(0, weight=1)
        table.grid_rowconfigure(1, weight=1)

        header = tk.Frame(table, bg=theme.PAPER_DEEP)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(1, weight=1)
        header.grid_columnconfigure(0, minsize=64)
        header.grid_columnconfigure(2, minsize=160)
        header.grid_columnconfigure(3, minsize=88)
        tk.Label(
            header, text="NO", bg=theme.PAPER_DEEP, fg=theme.MUTED, font=theme.ui(10, "bold"), width=6, anchor="w"
        ).grid(row=0, column=0, padx=(10, 0), pady=6, sticky="w")
        tk.Label(
            header, text="DESCRIPTION", bg=theme.PAPER_DEEP, fg=theme.MUTED, font=theme.ui(10, "bold"), anchor="w"
        ).grid(row=0, column=1, padx=8, pady=6, sticky="w")
        tk.Label(
            header,
            text="AMOUNT (₹)",
            bg=theme.PAPER_DEEP,
            fg=theme.MUTED,
            font=theme.ui(10, "bold"),
            anchor="e",
            width=16,
        ).grid(row=0, column=2, padx=(0, 8), pady=6, sticky="e")
        tk.Frame(header, width=72, bg=theme.PAPER_DEEP).grid(row=0, column=3)

        self.canvas = tk.Canvas(table, bg=theme.PAPER, highlightthickness=0)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.canvas.yview)
        scroll.grid(row=1, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.body = tk.Frame(self.canvas, bg=theme.PAPER)
        self.body.grid_columnconfigure(0, weight=1)
        self.window_id = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda _event: self._sync_scroll())
        self.canvas.bind("<Configure>", self._stretch)

        self.empty_label = tk.Label(
            self.body,
            text="",
            bg=theme.PAPER,
            fg=theme.MUTED,
            font=theme.ui(12),
            justify="left",
            anchor="w",
        )

        total = tk.Frame(table, bg=theme.HEADER)
        total.grid(row=2, column=0, sticky="ew")
        total.grid_columnconfigure(1, weight=1)
        total.grid_columnconfigure(0, minsize=64)
        total.grid_columnconfigure(2, minsize=160)
        total.grid_columnconfigure(3, minsize=88)
        tk.Label(
            total, text="TOTAL", bg=theme.HEADER, fg=theme.CREAM, font=theme.ui(12, "bold"), anchor="w"
        ).grid(row=0, column=1, padx=12, pady=8, sticky="w")
        self.total_value = tk.Label(
            total,
            text="₹ 0.00",
            bg=theme.HEADER,
            fg=theme.CREAM,
            font=theme.money(14, "bold"),
            anchor="e",
            width=16,
        )
        self.total_value.grid(row=0, column=2, padx=(0, 8), pady=8, sticky="e")
        tk.Frame(total, width=72, bg=theme.HEADER).grid(row=0, column=3)

        self.bind_all("<MouseWheel>", self._wheel)
        self.bind_all("<Button-4>", self._wheel)
        self.bind_all("<Button-5>", self._wheel)

    def _stretch(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self.window_id, width=event.width)
        wrap = max(180, event.width - 340)
        for label in self.name_labels.values():
            label.configure(wraplength=wrap)
        self._sync_scroll()

    def _sync_scroll(self) -> None:
        self.canvas.coords(self.window_id, 0, 0)
        bbox = self.canvas.bbox("all")
        if bbox is not None:
            self.canvas.configure(scrollregion=bbox)
        if self.body.winfo_reqheight() <= max(1, self.canvas.winfo_height()):
            self.canvas.yview_moveto(0)

    def _refresh_title(self) -> None:
        year, month = self.app.year, self.app.month
        self.banner_labels[2].configure(text=banner_period(self.ledger.kind, year, month))
        self.date_label.configure(text=period_caption(self.ledger.kind, year, month, day=self.day, week=self.week))
        previous_ok, next_ok = self._nav_limits()
        self.prev_btn.set_enabled(previous_ok)
        self.next_btn.set_enabled(next_ok)
        self.app.set_window_title(f"{self.app.company_name} — {self.ledger.name} — {sheet_title(year, month)}")

    def _nav_limits(self) -> tuple[bool, bool]:
        kind = self.ledger.kind
        if kind == "daily":
            last = days_in_month(self.app.year, self.app.month)
            return self.day > 1, self.day < last
        if kind == "weekly":
            count = len(weeks_in_month(self.app.year, self.app.month))
            return self.week > 1, self.week < count
        return True, True

    def _clamp(self) -> None:
        if self.ledger.kind == "daily":
            self.day = min(self.day, days_in_month(self.app.year, self.app.month))
        elif self.ledger.kind == "weekly":
            self.week = min(self.week, len(weeks_in_month(self.app.year, self.app.month)))

    def _shift(self, delta: int) -> None:
        if not self.commit_edits():
            return
        kind = self.ledger.kind
        year, month = self.app.year, self.app.month
        if kind == "daily":
            nxt = self.day + delta
            if nxt < 1 or nxt > days_in_month(year, month):
                return
            self.day = nxt
        elif kind == "weekly":
            nxt = self.week + delta
            count = len(weeks_in_month(year, month))
            if nxt < 1 or nxt > count:
                return
            self.week = nxt
        elif kind == "monthly":
            self.app.set_period(*add_months(year, month, delta))
        elif kind == "quarterly":
            quarter = quarter_of(month) + delta
            new_year = year
            if quarter < 1:
                quarter, new_year = 4, year - 1
            elif quarter > 4:
                quarter, new_year = 1, year + 1
            self.app.set_period(new_year, (quarter - 1) * 3 + 1)
        elif kind == "half_yearly":
            if month <= 6:
                self.app.set_period(year - 1, 7) if delta < 0 else self.app.set_period(year, 7)
            else:
                self.app.set_period(year, 1) if delta < 0 else self.app.set_period(year + 1, 1)
        elif kind == "yearly":
            self.app.set_period(year + delta, month)
        self._clamp()
        self._refresh_title()
        self._load_values()

    def _page_key(self) -> str:
        return period_key(
            self.ledger.kind,
            self.app.year,
            self.app.month,
            day=self.day,
            week=self.week,
        )

    def reload_categories(self) -> None:
        for child in self.body.winfo_children():
            if child is not self.empty_label:
                child.destroy()
        self.entries.clear()
        self.row_frames.clear()
        self.name_labels.clear()
        self.categories = self.app.db.categories(self.ledger.id, company_id=self.company_id)
        for index, category in enumerate(self.categories):
            bg = theme.PAPER if index % 2 == 0 else theme.WHITE
            row = tk.Frame(self.body, bg=bg)
            row.grid(row=index, column=0, sticky="ew")
            row.grid_columnconfigure(1, weight=1)
            row.grid_columnconfigure(0, minsize=64)
            row.grid_columnconfigure(2, minsize=160)
            row.grid_columnconfigure(3, minsize=88)
            tk.Label(
                row,
                text=category.code,
                bg=bg,
                fg=theme.INK,
                font=theme.money(12),
                width=6,
                anchor="w",
            ).grid(row=0, column=0, padx=(10, 0), pady=5, sticky="w")
            name = tk.Label(
                row,
                text=category.name,
                bg=bg,
                fg=theme.INK,
                font=theme.ui(12),
                anchor="w",
                justify="left",
            )
            name.grid(row=0, column=1, padx=8, pady=5, sticky="ew")
            self.name_labels[category.id] = name
            entry = MoneyEntry(
                row,
                on_commit=lambda paise, category_id=category.id: self._save(category_id, paise),
                on_change=self._refresh_total,
            )
            entry.grid(row=0, column=2, padx=(0, 8), pady=4, sticky="e", ipady=3)
            entry.configure(width=14)
            if not self.app.has_permission("can_entry"):
                entry.configure(state="readonly")
            self.entries[category.id] = entry
            if category.is_custom:
                rm_btn = FlatButton(
                    row,
                    "REMOVE",
                    lambda category_id=category.id: self._remove(category_id),
                    bg=theme.PAPER_DEEP,
                    fg=theme.DANGER,
                    hover=theme.LINE,
                    font=theme.ui(9, "bold"),
                    padx=8,
                    pady=4,
                )
                rm_btn.grid(row=0, column=3, padx=(0, 8), pady=4)
                rm_btn.set_enabled(self.app.has_permission("can_delete"))
            else:
                tk.Frame(row, width=72, bg=bg).grid(row=0, column=3)
            entry.bind("<Return>", lambda _event, row_index=index: self._move(row_index, 1))
            entry.bind("<Down>", lambda _event, row_index=index: self._move(row_index, 1))
            entry.bind("<Up>", lambda _event, row_index=index: self._move(row_index, -1))
            self.row_frames[category.id] = row
        self._load_values()
        self.after_idle(self._sync_scroll)

    def _move(self, index: int, delta: int, depth: int = 0) -> str:
        if index < 0 or index >= len(self.categories) or depth > len(self.categories):
            return "break"
        current = self.entries[self.categories[index].id]
        if depth == 0 and not current.commit():
            self.app.set_status("Enter amounts as numbers, for example 250 or 250.50")
            return "break"
        nxt = index + delta
        if 0 <= nxt < len(self.categories):
            target = self.entries[self.categories[nxt].id]
            if str(self.row_frames[self.categories[nxt].id].winfo_manager()) == "grid":
                target.focus_set()
            else:
                return self._move(nxt, delta, depth + 1)
        return "break"

    def _save(self, category_id: int, paise: int | None) -> None:
        self.app.db.set_payment(
            self.ledger.id, self._page_key(), category_id, paise, company_id=self.company_id
        )
        self.app.set_status("Saved")

    def _load_values(self) -> None:
        stored = self.app.db.payment_amounts(
            self.ledger.id, self._page_key(), company_id=self.company_id
        )
        for category in self.categories:
            self.entries[category.id].set_paise(stored.get(category.id))
        self._refresh_total()
        self._apply_filter()

    def _refresh_total(self) -> None:
        total = 0
        any_bad = False
        for entry in self.entries.values():
            ok, paise = entry.read()
            if not ok:
                any_bad = True
                continue
            if paise is not None:
                total += paise
        self.total_value.configure(text=format_rupees(total, symbol=True) or "₹ 0.00")
        if any_bad:
            self.app.set_status("Enter amounts as numbers, for example 250 or 250.50")
        elif self._saw_bad:
            self.app.set_status("Saved")
        self._saw_bad = any_bad

    def _apply_filter(self) -> None:
        query = self.search_var.get().strip().lower()
        filled = self.filled_only.get()
        visible = 0
        for category in self.categories:
            entry = self.entries[category.id]
            ok, paise = entry.read()
            matches = not query or query in category.name.lower() or query in category.code.lower()
            has_amount = ok and paise is not None
            show = matches and (not filled or has_amount)
            if show:
                self.row_frames[category.id].grid()
                visible += 1
            else:
                self.row_frames[category.id].grid_remove()
        if self.categories and visible == 0:
            if query:
                message = "No line matches that search."
            else:
                message = "Nothing is filled on this page."
            self.empty_label.configure(text=message)
            self.empty_label.grid(row=len(self.categories), column=0, sticky="w", padx=12, pady=16)
        elif not self.categories:
            self.empty_label.configure(
                text="This book has no lines yet. Use Add line for each description you want to keep."
            )
            self.empty_label.grid(row=0, column=0, sticky="w", padx=12, pady=18)
        else:
            self.empty_label.grid_remove()

    def _ask_add(self) -> None:
        if not self.app.require_permission("can_add_line", "add payment lines"):
            return
        if not self.commit_edits():
            return
        name = ask_text(self, "Add line", "Description")
        if name:
            self.add_category_named(name)

    def add_category_named(self, name: str) -> bool:
        if not self.app.require_permission("can_add_line", "add payment lines"):
            return False
        try:
            self.app.db.add_category(self.ledger.id, name, company_id=self.company_id)
        except ValueError as exc:
            self.app.set_status(str(exc))
            return False
        self.reload_categories()
        self.canvas.yview_moveto(1)
        self.app.set_status("Line added")
        return True

    def _remove(self, category_id: int) -> None:
        if not self.app.require_permission("can_delete", "remove lines"):
            return
        category = next(item for item in self.categories if item.id == category_id)
        if not messagebox.askyesno(
            "Remove line",
            f"Remove {category.name} and any amounts saved on it?",
            parent=self,
        ):
            return
        self.app.db.delete_category(category_id)
        self.reload_categories()
        self.app.set_status("Line removed")

    def _wheel(self, event: tk.Event) -> None:
        if self.body.winfo_height() <= self.canvas.winfo_height():
            return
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
        self.canvas.yview_scroll(step, "units")

    def _export(self) -> None:
        if not self.app.require_permission("can_export", "export CSV files"):
            return
        if not self.commit_edits():
            return
        title = sheet_title(self.app.year, self.app.month)
        company_slug = self.app.company_name.replace(" ", "-")
        slug = self.ledger.name.replace(" | ", "-").replace(" ", "-")
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Export payments",
            defaultextension=".csv",
            initialfile=f"{company_slug}-{slug}-{title}.csv",
            filetypes=[("Excel CSV", "*.csv")],
        )
        if not path:
            return
        text = payments_csv(
            self.app.db,
            self.ledger.id,
            self.ledger.kind,
            self.app.year,
            self.app.month,
            self.ledger.name,
            company_id=self.company_id,
        )
        Path(path).write_text(text, encoding="utf-8-sig")
        scope = "the whole month" if self.ledger.kind in {"daily", "weekly"} else "this page"
        self.app.set_status(f"Exported {scope} to {path}")
