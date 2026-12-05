"""Tulsi Vihar window: login, roles & permissions, menus, home, ledgers, summary, dashboard & reports."""

from __future__ import annotations

import sys
import traceback
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from tulsi.dashboard import DashboardFrame
from tulsi.database import Database, User
from tulsi.gst_report import GstReportFrame
from tulsi.home import HomeFrame
from tulsi.login import LoginFrame
from tulsi.online import OnlineBusinessFrame
from tulsi.payments import PaymentFrame
from tulsi.periods import MONTHS
from tulsi.reports import ReportsFrame
from tulsi.sales import SalesFrame
from tulsi.summary import SummaryFrame
from tulsi import theme
from tulsi.widgets import FlatButton


class TulsiApp(tk.Tk):
    def __init__(self, db_path: Path | None = None, *, require_login: bool = True) -> None:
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
        self.current_user: User | None = None
        if not require_login:
            # Default auto-login as owner for headless/unit test convenience
            owners = [u for u in self.db.users() if u.role == "owner"]
            self.current_user = owners[0] if owners else self.db.users()[0]
        self.role = self.current_user.role if self.current_user else "staff"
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
        if self.current_user is None:
            self.show_login()
        else:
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
        return self.current_user is not None and self.current_user.role == "owner"

    def has_permission(self, perm_key: str) -> bool:
        if self.current_user is None:
            return False
        return self.current_user.has_permission(perm_key)

    def require_permission(self, perm_key: str, action_desc: str) -> bool:
        if self.current_user is None:
            self.show_login()
            return False
        if self.current_user.has_permission(perm_key):
            return True
        self.set_status(f"Permission denied: {self.current_user.username} cannot {action_desc}.")
        messagebox.showwarning(
            "Permission Denied",
            f"Your account ({self.current_user.username} — {self.current_user.role.upper()}) "
            f"does not have permission to {action_desc}.\n\nAsk the Owner to grant access.",
            parent=self,
        )
        return False

    def require_owner(self, action_desc: str = "perform this Owner-only action") -> bool:
        if self.is_owner:
            return True
        role_lbl = self.current_user.role.upper() if self.current_user else "GUEST"
        self.set_status(f"Owner login required to {action_desc}.")
        messagebox.showwarning(
            "Owner Permission Required",
            f"Current role ({role_lbl}) cannot {action_desc}.\n\nLog in as Owner to continue.",
            parent=self,
        )
        return False

    def login(self, username: str, password: str) -> bool:
        user = self.db.authenticate(username, password)
        if user is None:
            return False
        self.current_user = user
        self.role = user.role
        self._build_menu()
        self.show_home()
        self.set_status(f"Logged in as {user.username} ({user.role.upper()})")
        return True

    def logout(self) -> None:
        if self.view is not None:
            commit = getattr(self.view, "commit_edits", None)
            if commit is not None and not commit():
                return
        self.current_user = None
        self.role = "staff"
        self._build_menu()
        self.show_login()

    def set_role(self, role: str) -> None:
        """Switch active user to the first matching role (used by tests)."""
        if role not in {"owner", "staff", "operator"}:
            raise ValueError(role)
        target_role = "staff" if role == "operator" else role
        matches = [u for u in self.db.users() if u.role == target_role]
        if matches:
            self.current_user = matches[0]
        self.role = target_role
        self._build_menu()

    def set_company(self, company_id: int) -> None:
        self.company_id = company_id
        self.db.set_meta("company_id", str(company_id))
        self._build_menu()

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

    def show_login(self) -> None:
        self._show(LoginFrame)

    def show_home(self) -> None:
        if self.current_user is None:
            self.show_login()
            return
        self.set_window_title()
        self._show(HomeFrame)

    def open_ledger(self, ledger_id: str) -> None:
        if self.current_user is None:
            self.show_login()
            return
        ledger = self.db.get_ledger_type(ledger_id, self.company_id)
        if ledger.kind == "sales":
            self._show(SalesFrame)
        else:
            self._show(PaymentFrame, ledger)

    def open_summary(self) -> None:
        if self.current_user is None:
            self.show_login()
            return
        self._show(SummaryFrame)

    def open_online(self, sheet_id: str) -> None:
        if self.current_user is None:
            self.show_login()
            return
        self._show(OnlineBusinessFrame, sheet_id)

    def open_gst_report(self) -> None:
        if self.current_user is None:
            self.show_login()
            return
        self._show(GstReportFrame)

    def open_dashboard(self, section: str = "companies") -> None:
        if section == "users":
            if not self.require_owner("manage Users & Permissions"):
                return
        elif not self.require_permission("can_dashboard", "open Dashboard"):
            return
        self._show(DashboardFrame, section)

    def open_reports(self, tab: str = "table") -> None:
        if not self.require_permission("can_reports", "view Business Reports"):
            return
        self._show(ReportsFrame, tab)

    def open_data_clear(self) -> None:
        if not self.require_permission("can_data_clear", "clear data"):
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
            text=f"DATA CLEAR  ({self.company_name})",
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
                if isinstance(self.view, HomeFrame):
                    self.show_home()
                elif isinstance(self.view, SalesFrame):
                    self.open_ledger("sales")
                elif isinstance(self.view, SummaryFrame):
                    self.open_summary()
                elif isinstance(self.view, OnlineBusinessFrame):
                    self.open_online(self.view.sheet.id)
                elif isinstance(self.view, GstReportFrame):
                    self.open_gst_report()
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
        if not self.require_permission("can_backup", "backup the database"):
            return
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
        logged_in = self.current_user is not None

        file_menu = tk.Menu(menu, tearoff=0)
        file_menu.add_command(label="Home", command=self.show_home, state="normal" if logged_in else "disabled")
        file_menu.add_command(
            label="Backup database…",
            command=self.backup,
            state="normal" if (logged_in and self.has_permission("can_backup")) else "disabled",
        )
        file_menu.add_command(
            label="Logout / Switch User",
            command=self.logout,
            state="normal" if logged_in else "disabled",
        )
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_close)
        menu.add_cascade(label="File", menu=file_menu)

        if logged_in:
            ledgers_menu = tk.Menu(menu, tearoff=0)
            for ledger in self.db.ledger_types(self.company_id):
                ledgers_menu.add_command(
                    label=f"{ledger.number:02d}. {ledger.name}",
                    command=lambda lid=ledger.id: self.open_ledger(lid),
                )
            menu.add_cascade(label="Ledgers", menu=ledgers_menu)

            online_menu = tk.Menu(menu, tearoff=0)
            online_menu.add_command(label="(1) Summary Report", command=self.open_summary)
            online_menu.add_command(
                label="(2) Online Digital Payment", command=lambda: self.open_online("digital")
            )
            online_menu.add_command(
                label="(3) Online Dine In Business", command=lambda: self.open_online("dine_in")
            )
            online_menu.add_command(
                label="(4) Online Delivery Business", command=lambda: self.open_online("delivery")
            )
            online_menu.add_separator()
            online_menu.add_command(
                label="GST Report Download (A–K + P–AB)", command=self.open_gst_report
            )
            menu.add_cascade(label="Summary & Online", menu=online_menu)

            reports_menu = tk.Menu(menu, tearoff=0)
            rep_state = "normal" if self.has_permission("can_reports") else "disabled"
            reports_menu.add_command(
                label="Business Reports (Table)",
                command=lambda: self.open_reports("table"),
                state=rep_state,
            )
            reports_menu.add_command(
                label="Graphics / Trend (Charts)",
                command=lambda: self.open_reports("chart"),
                state=rep_state,
            )
            reports_menu.add_separator()
            reports_menu.add_command(
                label="GST Report Download (A–K + P–AB)",
                command=self.open_gst_report,
            )
            menu.add_cascade(label="Reports", menu=reports_menu)

            manage_menu = tk.Menu(menu, tearoff=0)
            manage_menu.add_command(
                label="Dashboard (Master Setup)…",
                command=lambda: self.open_dashboard("companies"),
                state="normal" if self.has_permission("can_dashboard") else "disabled",
            )
            manage_menu.add_command(
                label="Users & Permissions (Owner)…",
                command=lambda: self.open_dashboard("users"),
                state="normal" if self.is_owner else "disabled",
            )
            manage_menu.add_separator()
            manage_menu.add_command(
                label="Data Clear…",
                command=self.open_data_clear,
                state="normal" if self.has_permission("can_data_clear") else "disabled",
            )
            menu.add_cascade(label="Manage", menu=manage_menu)

        self.config(menu=menu)
