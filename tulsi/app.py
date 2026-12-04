"""Tulsi Vihar window: home, sales sheet, and payment books."""

from __future__ import annotations

import sys
import traceback
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from tulsi.catalog import get_ledger
from tulsi.database import Database
from tulsi.home import HomeFrame
from tulsi.payments import PaymentFrame
from tulsi.sales import SalesFrame
from tulsi import theme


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

    def set_period(self, year: int, month: int) -> None:
        self.year = year
        self.month = month
        self.db.set_meta("year", str(year))
        self.db.set_meta("month", str(month))

    def set_status(self, text: str) -> None:
        self.status.configure(text=text)

    def set_window_title(self, extra: str | None = None) -> None:
        self.title("Tulsi Vihar" if not extra else f"Tulsi Vihar — {extra}")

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
        ledger = get_ledger(ledger_id)
        if ledger.kind == "sales":
            self._show(SalesFrame)
        else:
            self._show(PaymentFrame, ledger)

    def backup(self) -> None:
        if self.view is not None:
            commit = getattr(self.view, "commit_edits", None)
            if commit is not None and not commit():
                return
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Backup the ledger",
            defaultextension=".db",
            initialfile=f"Tulsi-Vihar-backup-{date.today().isoformat()}.db",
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
        file_menu.add_command(label="Backup database…", command=self.backup)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_close)
        menu.add_cascade(label="File", menu=file_menu)
        self.config(menu=menu)
