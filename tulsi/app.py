"""Tulsi Vihar window: home, sales, summary, online sheets, payment books, dashboard & reports."""

from __future__ import annotations

import sys
import traceback
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from tulsi.dashboard import DashboardFrame
from tulsi.database import Database
from tulsi.home import HomeFrame
from tulsi.online import OnlineBusinessFrame
from tulsi.payments import PaymentFrame
from tulsi.periods import MONTHS
from tulsi.reports import ReportsFrame
from tulsi.sales import SalesFrame
from tulsi.summary import SummaryFrame
from tulsi import theme
from tulsi.widgets import FlatButton


class TulsiApp(tk.Tk):
    def __init__(self, db_path: Path | None = None) -> None:
        super().__init__()
        self.db = Database(db_path)
        theme.init_fonts(self)
        self.title("Tulsi Vihar")
        self.configure(bg=theme.PAPER)
        self.minsize(1100, 700)
        self.geometry("1280x820")
        if sys.platform == "win32":
            try:
                self.state("zoomed")
            except tk.TclError:
                pass
        self._install_style()
        self.year, self.month = self._load_period()
        self.company_id = self._load_company()
        self.role = self._load_role()
        self.view: tk.Frame | None = None

        self.status = tk.Label(
            self,
            text="",
            anchor="w",
            bg=theme.HEADER_DEEP,
            fg=theme.CREAM,
            font=theme.ui(10),
            padx=14,
            pady=5,
        )
        self.status.pack(side="bottom", fill="x")
        self.container = tk.Frame(self, bg=theme.PAPER)
        self.container.pack(fill="both", expand=True)

        self._build_menu()
        self.show_home()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind_all("<Control-s>", self._save_shortcut)
        self.bind_all("<Command-s>", self._save_shortcut)

    def _install_style(self) -> None:
        style = ttk.Style(self)
        if sys.platform == "win32" and "vista" in style.theme_names():
            style.theme_use("vista")
        elif "clam" in style.theme_names() and sys.platform != "darwin":
            style.theme_use("clam")

    def _load_period(self) -> tuple[int, int]:
        today = date.today()
        try:
            year = int(self.db.get_meta("year") or "")
            month = int(self.db.get_meta("month") or "")
        except ValueError:
            return today.year, today.month
        if not 1 <= month <= 12:
            return today.year, today.month
        return year, month

    def _load_company(self) -> int:
        companies = self.db.companies()
        try:
            cid = int(self.db.get_meta("company_id") or "")
        except ValueError:
            cid = companies[0].id
        if not any(c.id == cid for c in companies):
            cid = companies[0].id
        return cid

    def _load_role(self) -> str:
        saved = (self.db.get_meta("role") or "owner").lower()
        return saved if saved in {"owner", "operator"} else "owner"

    @property
    def company_name(self) -> str:
        try:
            return self.db.get_company(self.company_id).name
        except KeyError:
            companies = self.db.companies()
            self.company_id = companies[0].id
            return companies[0].name

    @property
    def is_owner(self) -> bool:
        return self.role == "owner"

    def set_company(self, company_id: int) -> None:
        self.company_id = company_id
        self.db.set_meta("company_id", str(company_id))

    def set_role(self, role: str) -> None:
        if role not in {"owner", "operator"}:
            raise ValueError(role)
        self.role = role
        self.db.set_meta("role", role)
        self.set_status(
            f"Switched role to {role.upper()}"
            + (" (Delete & Data Clear enabled)" if role == "owner" else " (Delete & Data Clear locked)")
        )

    def toggle_role(self) -> None:
        self.set_role("operator" if self.is_owner else "owner")

    def require_owner(self, action_desc: str = "delete or clear data") -> bool:
        if self.is_owner:
            return True
        self.set_status(f"Operator role cannot {action_desc}. Switch Role to OWNER first.")
        messagebox.showwarning(
            "Operator Role Restricted",
            f"Operator role cannot {action_desc}.\n\nSwitch Role to OWNER to perform delete or data-clear actions.",
            parent=self,
        )
        return False

    def set_period(self, year: int, month: int) -> None:
        self.year = year
        self.month = month
        self.db.set_meta("year", str(year))
        self.db.set_meta("month", str(month))

    def set_status(self, text: str) -> None:
        self.status.configure(text=text)

    def set_window_title(self, extra: str | None = None) -> None:
        base = self.company_name
        self.title(base if not extra else (extra if extra.startswith(base) else f"{base} — {extra}"))

    def _show(self, frame_type: type, *args) -> None:
        if self.view is not None:
            commit = getattr(self.view, "commit_edits", None)
            if commit is not None and not commit():
                return
            self.view.destroy()
            self.view = None
        self.view = frame_type(self.container, self, *args)
        self.view.pack(fill="both", expand=True)

    def show_home(self) -> None:
        self.set_window_title()
        self._show(HomeFrame)

    def open_ledger(self, ledger_id: str) -> None:
        ledger = self.db.get_ledger_type(ledger_id, self.company_id)
        if ledger.kind == "sales":
            self._show(SalesFrame)
        else:
            self._show(PaymentFrame, ledger)

    def open_summary(self) -> None:
        self._show(SummaryFrame)

    def open_online(self, sheet_id: str) -> None:
        self._show(OnlineBusinessFrame, sheet_id)

    def open_dashboard(self, section: str = "companies") -> None:
        self._show(DashboardFrame, section)

    def open_reports(self, tab: str = "table") -> None:
        self._show(ReportsFrame, tab)

    def open_data_clear(self) -> None:
        if not self.require_owner("clear data"):
            return
        if self.view is not None:
            commit = getattr(self.view, "commit_edits", None)
            if commit is not None and not commit():
                return

        dialog = tk.Toplevel(self)
        dialog.title(f"Data Clear — {self.company_name}")
        dialog.configure(bg=theme.PAPER)
        dialog.transient(self)
        dialog.resizable(False, False)
        dialog.grab_set()

        tk.Label(
            dialog,
            text=f"DATA CLEAR  ({self.company_name} — OWNER ONLY)",
            bg=theme.PAPER,
            fg=theme.DANGER,
            font=theme.ui(13, "bold"),
        ).pack(anchor="w", padx=18, pady=(16, 4))
        tk.Label(
            dialog,
            text=f"Current period: {MONTHS[self.month - 1]} {self.year}",
            bg=theme.PAPER,
            fg=theme.MUTED,
            font=theme.ui(10),
        ).pack(anchor="w", padx=18, pady=(0, 10))

        scope_var = tk.StringVar(value="sales_month")
        scopes = (
            ("sales_month", f"Clear Sales & Online Business for {MONTHS[self.month - 1]} {self.year}"),
            ("sales_year", f"Clear Sales & Online Business for all of {self.year}"),
            ("ledger_month", f"Clear selected Payment Ledger for {MONTHS[self.month - 1]} {self.year}"),
            ("ledger_all", "Clear selected Payment Ledger for ALL dates"),
            ("company_transactions", f"Clear ALL Sales & Payment entries for {self.company_name}"),
        )
        for val, label in scopes:
            ttk.Radiobutton(dialog, text=label, value=val, variable=scope_var).pack(
                anchor="w", padx=22, pady=3
            )

        ledgers = [l for l in self.db.ledger_types(self.company_id) if l.kind != "sales"]
        ledger_map = {f"{l.number:02d}. {l.name}": l.id for l in ledgers}
        ledger_names = list(ledger_map.keys())
        ledger_var = tk.StringVar(value=ledger_names[0] if ledger_names else "")
        lrow = tk.Frame(dialog, bg=theme.PAPER)
        lrow.pack(fill="x", padx=22, pady=(8, 14))
        tk.Label(lrow, text="Payment Ledger:", bg=theme.PAPER, fg=theme.INK, font=theme.ui(10, "bold")).pack(
            side="left"
        )
        ttk.Combobox(
            lrow, textvariable=ledger_var, values=ledger_names, state="readonly", width=28, font=theme.ui(10)
        ).pack(side="left", padx=(8, 0))

        def do_clear() -> None:
            scope = scope_var.get()
            lid = ledger_map.get(ledger_var.get())
            if not messagebox.askyesno(
                "Confirm Data Clear",
                f"Are you sure you want to permanently clear this data for {self.company_name}?\nThis cannot be undone.",
                parent=dialog,
            ):
                return
            count = self.db.clear_data(
                scope,
                company_id=self.company_id,
                year=self.year,
                month=self.month,
                ledger_id=lid,
            )
            dialog.destroy()
            self.set_status(f"Data cleared ({count} records removed)")
            if self.view is not None:
                # Reload active view cleanly
                if isinstance(self.view, HomeFrame):
                    self.show_home()
                elif isinstance(self.view, SalesFrame):
                    self.open_ledger("sales")
                elif isinstance(self.view, SummaryFrame):
                    self.open_summary()
                elif isinstance(self.view, OnlineBusinessFrame):
                    self.open_online(self.view.sheet.id)
                elif isinstance(self.view, PaymentFrame):
                    self.open_ledger(self.view.ledger.id)
                elif isinstance(self.view, ReportsFrame):
                    self.open_reports(self.view.tab)

        btns = tk.Frame(dialog, bg=theme.PAPER)
        btns.pack(fill="x", padx=18, pady=(0, 16))
        FlatButton(btns, "CANCEL", dialog.destroy, bg=theme.PAPER_DEEP, fg=theme.INK, hover=theme.LINE).pack(
            side="right"
        )
        FlatButton(btns, "CLEAR DATA", do_clear, bg=theme.DANGER, hover="#6E2222").pack(
            side="right", padx=(0, 8)
        )

        dialog.update_idletasks()
        x = self.winfo_rootx() + max(0, (self.winfo_width() - dialog.winfo_reqwidth()) // 2)
        y = self.winfo_rooty() + 120
        dialog.geometry(f"+{x}+{y}")
        dialog.wait_window()

    def backup(self) -> None:
        if self.view is not None:
            commit = getattr(self.view, "commit_edits", None)
            if commit is not None and not commit():
                return
        company_slug = self.company_name.replace(" ", "-")
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Backup the ledger",
            defaultextension=".db",
            initialfile=f"{company_slug}-backup-{date.today().isoformat()}.db",
            filetypes=[("Tulsi Vihar ledger", "*.db")],
        )
        if not path:
            return
        self.db.backup_to(Path(path))
        self.set_status(f"Backup saved to {path}")

    def _save_shortcut(self, _event: tk.Event) -> str:
        if self.view is not None:
            commit = getattr(self.view, "commit_edits", None)
            if commit is not None and commit():
                self.set_status("Saved")
        return "break"

    def _on_close(self) -> None:
        if self.view is not None:
            commit = getattr(self.view, "commit_edits", None)
            if commit is not None and not commit():
                return
        self.db.close()
        self.destroy()

    def report_callback_exception(self, exc, val, tb) -> None:
        log = self.db.path.parent / "error.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as handle:
            traceback.print_exception(exc, val, tb, file=handle)
        messagebox.showerror(
            "Tulsi Vihar",
            f"Something went wrong.\n\n{val}\n\nDetails were saved to:\n{log}",
            parent=self,
        )

    def _build_menu(self) -> None:
        menu = tk.Menu(self)
        file_menu = tk.Menu(menu, tearoff=0)
        file_menu.add_command(label="Home", command=self.show_home)
        file_menu.add_command(label="Dashboard (Setup)…", command=lambda: self.open_dashboard("companies"))
        file_menu.add_command(label="Summary Report (1)", command=self.open_summary)
        file_menu.add_command(label="Business Reports", command=lambda: self.open_reports("table"))
        file_menu.add_command(label="Graphics / Trend", command=lambda: self.open_reports("chart"))
        file_menu.add_separator()
        file_menu.add_command(label="Switch Role (Owner / Operator)", command=self.toggle_role)
        file_menu.add_command(label="Data Clear (Owner only)…", command=self.open_data_clear)
        file_menu.add_command(label="Backup database…", command=self.backup)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_close)
        menu.add_cascade(label="File", menu=file_menu)
        self.config(menu=menu)
