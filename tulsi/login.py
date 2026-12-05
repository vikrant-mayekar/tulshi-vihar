"""Login screen for Owner and Staff roles."""

from __future__ import annotations

import tkinter as tk

from tulsi import theme
from tulsi.widgets import FlatButton


class LoginFrame(tk.Frame):
    def __init__(self, master: tk.Misc, app) -> None:
        super().__init__(master, bg=theme.PAPER)
        self.app = app
        self.username_var = tk.StringVar(value="owner")
        self.password_var = tk.StringVar()
        self.role_hint_var = tk.StringVar(value="owner")
        self._build()
        self.app.set_window_title("Login")
        self.app.set_status("Sign in as Owner or Staff to access ledgers and reports.")

    def commit_edits(self) -> bool:
        return True

    def _build(self) -> None:
        header = tk.Frame(self, bg=theme.HEADER)
        header.pack(fill="x")
        tk.Label(
            header,
            text=self.app.company_name,
            bg=theme.HEADER,
            fg=theme.CREAM,
            font=theme.title(30),
        ).pack(pady=(20, 2))
        tk.Label(
            header,
            text="SALES, SUMMARY & PAYMENT LEDGERS — USER LOGIN",
            bg=theme.HEADER,
            fg=theme.BRASS,
            font=theme.ui(10, "bold"),
        ).pack(pady=(0, 18))

        center = tk.Frame(self, bg=theme.PAPER)
        center.pack(fill="both", expand=True)

        border = tk.Frame(center, bg=theme.INK, padx=1, pady=1)
        border.place(relx=0.5, rely=0.45, anchor="center")

        card = tk.Frame(border, bg=theme.WHITE, padx=36, pady=28)
        card.pack()

        tk.Label(
            card,
            text="SIGN IN",
            bg=theme.WHITE,
            fg=theme.INK,
            font=theme.ui(18, "bold"),
        ).pack(anchor="w")
        tk.Label(
            card,
            text="Choose Owner or Staff account and enter your password.",
            bg=theme.WHITE,
            fg=theme.MUTED,
            font=theme.ui(10),
        ).pack(anchor="w", pady=(2, 16))

        # Quick role selector tabs
        role_row = tk.Frame(card, bg=theme.WHITE)
        role_row.pack(fill="x", pady=(0, 14))
        self.owner_tab = FlatButton(
            role_row,
            "OWNER LOGIN",
            lambda: self._pick_role("owner"),
            bg=theme.HEADER,
            fg=theme.CREAM,
            padx=16,
            pady=6,
        )
        self.owner_tab.pack(side="left", padx=(0, 8))
        self.staff_tab = FlatButton(
            role_row,
            "STAFF LOGIN",
            lambda: self._pick_role("staff"),
            bg=theme.PAPER_DEEP,
            fg=theme.INK,
            hover=theme.LINE,
            padx=16,
            pady=6,
        )
        self.staff_tab.pack(side="left")

        tk.Label(card, text="USERNAME", bg=theme.WHITE, fg=theme.MUTED, font=theme.ui(10, "bold")).pack(
            anchor="w", pady=(4, 3)
        )
        self.user_entry = tk.Entry(
            card,
            textvariable=self.username_var,
            font=theme.ui(13),
            bg=theme.PAPER,
            fg=theme.INK,
            relief="flat",
            highlightthickness=1,
            highlightbackground=theme.LINE,
            highlightcolor=theme.BRASS,
            width=32,
        )
        self.user_entry.pack(fill="x", ipady=6, pady=(0, 12))

        tk.Label(card, text="PASSWORD", bg=theme.WHITE, fg=theme.MUTED, font=theme.ui(10, "bold")).pack(
            anchor="w", pady=(0, 3)
        )
        self.pass_entry = tk.Entry(
            card,
            textvariable=self.password_var,
            show="•",
            font=theme.ui(13),
            bg=theme.PAPER,
            fg=theme.INK,
            relief="flat",
            highlightthickness=1,
            highlightbackground=theme.LINE,
            highlightcolor=theme.BRASS,
            width=32,
        )
        self.pass_entry.pack(fill="x", ipady=6, pady=(0, 8))

        self.error_lbl = tk.Label(
            card,
            text="",
            bg=theme.WHITE,
            fg=theme.DANGER,
            font=theme.ui(10, "bold"),
        )
        self.error_lbl.pack(anchor="w", pady=(0, 10))

        FlatButton(card, "LOGIN", self._submit, bg=theme.HEADER, padx=28, pady=8).pack(fill="x")

        if self.app.db.has_default_credentials():
            tk.Label(
                card,
                text="Default accounts:  owner / owner123   |   staff / staff123\n(Change passwords in Dashboard -> Users & Permissions)",
                bg=theme.WHITE,
                fg=theme.MUTED,
                font=theme.ui(9),
                justify="left",
            ).pack(anchor="w", pady=(14, 0))

        self.user_entry.bind("<Return>", lambda _e: self.pass_entry.focus_set())
        self.pass_entry.bind("<Return>", lambda _e: self._submit())
        self._focus_job = self.after(50, self._focus_password)

    def destroy(self) -> None:
        if getattr(self, "_focus_job", None) is not None:
            try:
                self.after_cancel(self._focus_job)
            except tk.TclError:
                pass
            self._focus_job = None
        super().destroy()

    def _focus_password(self) -> None:
        self._focus_job = None
        if self.pass_entry.winfo_exists():
            self.pass_entry.focus_set()

    def _pick_role(self, role: str) -> None:
        self.role_hint_var.set(role)
        self.username_var.set(role)
        self.password_var.set("")
        self.error_lbl.configure(text="")
        if role == "owner":
            self.owner_tab._bg = theme.HEADER
            self.owner_tab._hover = theme.HEADER_DEEP
            self.owner_tab.configure(bg=theme.HEADER)
            self.owner_tab.label.configure(bg=theme.HEADER, fg=theme.CREAM)
            self.staff_tab._bg = theme.PAPER_DEEP
            self.staff_tab._hover = theme.LINE
            self.staff_tab.configure(bg=theme.PAPER_DEEP)
            self.staff_tab.label.configure(bg=theme.PAPER_DEEP, fg=theme.INK)
        else:
            self.staff_tab._bg = theme.HEADER
            self.staff_tab._hover = theme.HEADER_DEEP
            self.staff_tab.configure(bg=theme.HEADER)
            self.staff_tab.label.configure(bg=theme.HEADER, fg=theme.CREAM)
            self.owner_tab._bg = theme.PAPER_DEEP
            self.owner_tab._hover = theme.LINE
            self.owner_tab.configure(bg=theme.PAPER_DEEP)
            self.owner_tab.label.configure(bg=theme.PAPER_DEEP, fg=theme.INK)
        self.pass_entry.focus_set()

    def _submit(self) -> None:
        username = self.username_var.get().strip()
        password = self.password_var.get()
        if not username or not password:
            self.error_lbl.configure(text="Enter both username and password.")
            return
        if not self.app.login(username, password):
            self.error_lbl.configure(text="Invalid username or password.")
            self.password_var.set("")
            self.pass_entry.focus_set()
