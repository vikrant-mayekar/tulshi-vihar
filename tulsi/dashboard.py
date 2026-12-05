"""Dashboard (Points 1-11): manage Companies, Ledger Types, Sales Columns, and Line Items."""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import messagebox, ttk

from tulsi import theme
from tulsi.database import PERMISSION_KEYS
from tulsi.widgets import FlatButton, ask_text, ruled_banner


PERIOD_KINDS = ("daily", "weekly", "monthly", "quarterly", "half_yearly", "yearly")


def _ask_ledger_dialog(
    master: tk.Misc,
    title: str,
    *,
    initial_name: str = "",
    initial_kind: str = "monthly",
    allow_kind: bool = True,
    button_text: str = "SAVE",
) -> tuple[str, str] | None:
    dialog = tk.Toplevel(master)
    dialog.title(title)
    dialog.configure(bg=theme.PAPER)
    dialog.transient(master.winfo_toplevel())
    dialog.resizable(False, False)
    dialog.grab_set()

    tk.Label(dialog, text="Ledger Name", bg=theme.PAPER, fg=theme.INK, font=theme.ui(12)).pack(
        anchor="w", padx=18, pady=(16, 4)
    )
    name_var = tk.StringVar(value=initial_name)
    entry = tk.Entry(
        dialog,
        textvariable=name_var,
        font=theme.ui(12),
        bg=theme.WHITE,
        fg=theme.INK,
        relief="flat",
        highlightthickness=1,
        highlightbackground=theme.LINE,
        highlightcolor=theme.BRASS,
        width=38,
    )
    entry.pack(padx=18, pady=(0, 12), ipady=5)

    kind_var = tk.StringVar(value=initial_kind)
    if allow_kind:
        tk.Label(dialog, text="Period Type", bg=theme.PAPER, fg=theme.INK, font=theme.ui(12)).pack(
            anchor="w", padx=18, pady=(0, 4)
        )
        combo = ttk.Combobox(
            dialog,
            textvariable=kind_var,
            values=PERIOD_KINDS,
            state="readonly",
            width=35,
            font=theme.ui(11),
        )
        combo.pack(padx=18, pady=(0, 14))

    result: dict[str, tuple[str, str] | None] = {"value": None}

    def accept(_event: tk.Event | None = None) -> None:
        text = name_var.get().strip()
        if not text:
            return
        result["value"] = (text, kind_var.get())
        dialog.destroy()

    def cancel(_event: tk.Event | None = None) -> None:
        dialog.destroy()

    buttons = tk.Frame(dialog, bg=theme.PAPER)
    buttons.pack(fill="x", padx=18, pady=(0, 16))
    FlatButton(buttons, "CANCEL", cancel, bg=theme.PAPER_DEEP, fg=theme.INK, hover=theme.LINE).pack(
        side="right"
    )
    FlatButton(buttons, button_text, accept, bg=theme.HEADER, fg=theme.CREAM).pack(
        side="right", padx=(0, 8)
    )
    entry.bind("<Return>", accept)
    dialog.bind("<Escape>", cancel)
    dialog.update_idletasks()
    parent = master.winfo_toplevel()
    x = parent.winfo_rootx() + max(0, (parent.winfo_width() - dialog.winfo_reqwidth()) // 2)
    y = parent.winfo_rooty() + 120
    dialog.geometry(f"+{x}+{y}")
    entry.focus_set()
    entry.select_range(0, "end")
    dialog.wait_window()
    return result["value"]


def _ask_sales_col_dialog(master: tk.Misc) -> tuple[str, bool] | None:
    dialog = tk.Toplevel(master)
    dialog.title("Add Sales Column")
    dialog.configure(bg=theme.PAPER)
    dialog.transient(master.winfo_toplevel())
    dialog.resizable(False, False)
    dialog.grab_set()

    tk.Label(dialog, text="Column Name", bg=theme.PAPER, fg=theme.INK, font=theme.ui(12)).pack(
        anchor="w", padx=18, pady=(16, 4)
    )
    name_var = tk.StringVar()
    entry = tk.Entry(
        dialog,
        textvariable=name_var,
        font=theme.ui(12),
        bg=theme.WHITE,
        fg=theme.INK,
        relief="flat",
        highlightthickness=1,
        highlightbackground=theme.LINE,
        highlightcolor=theme.BRASS,
        width=38,
    )
    entry.pack(padx=18, pady=(0, 10), ipady=5)

    counts_var = tk.BooleanVar(value=True)
    ttk.Checkbutton(
        dialog,
        text="Include in Net Sale (counts toward GST & Gross Sale)",
        variable=counts_var,
    ).pack(anchor="w", padx=18, pady=(0, 14))

    result: dict[str, tuple[str, bool] | None] = {"value": None}

    def accept(_event: tk.Event | None = None) -> None:
        text = name_var.get().strip()
        if not text:
            return
        result["value"] = (text, bool(counts_var.get()))
        dialog.destroy()

    def cancel(_event: tk.Event | None = None) -> None:
        dialog.destroy()

    buttons = tk.Frame(dialog, bg=theme.PAPER)
    buttons.pack(fill="x", padx=18, pady=(0, 16))
    FlatButton(buttons, "CANCEL", cancel, bg=theme.PAPER_DEEP, fg=theme.INK, hover=theme.LINE).pack(
        side="right"
    )
    FlatButton(buttons, "ADD COLUMN", accept, bg=theme.HEADER, fg=theme.CREAM).pack(
        side="right", padx=(0, 8)
    )
    entry.bind("<Return>", accept)
    dialog.bind("<Escape>", cancel)
    dialog.update_idletasks()
    parent = master.winfo_toplevel()
    x = parent.winfo_rootx() + max(0, (parent.winfo_width() - dialog.winfo_reqwidth()) // 2)
    y = parent.winfo_rooty() + 120
    dialog.geometry(f"+{x}+{y}")
    entry.focus_set()
    dialog.wait_window()
    return result["value"]


def _ask_user_dialog(master: tk.Misc) -> tuple[str, str, str, str] | None:
    dialog = tk.Toplevel(master)
    dialog.title("Add User Account")
    dialog.configure(bg=theme.PAPER)
    dialog.transient(master.winfo_toplevel())
    dialog.resizable(False, False)
    dialog.grab_set()

    user_var = tk.StringVar()
    name_var = tk.StringVar()
    role_var = tk.StringVar(value="staff")
    pass_var = tk.StringVar()

    for label, var, show in (
        ("Username", user_var, ""),
        ("Full Name", name_var, ""),
        ("Password (min 4 chars)", pass_var, "•"),
    ):
        tk.Label(dialog, text=label, bg=theme.PAPER, fg=theme.INK, font=theme.ui(11)).pack(
            anchor="w", padx=18, pady=(10, 3)
        )
        e = tk.Entry(
            dialog,
            textvariable=var,
            show=show,
            font=theme.ui(12),
            bg=theme.WHITE,
            fg=theme.INK,
            relief="flat",
            highlightthickness=1,
            highlightbackground=theme.LINE,
            highlightcolor=theme.BRASS,
            width=36,
        )
        e.pack(padx=18, pady=(0, 4), ipady=4)

    tk.Label(dialog, text="Role", bg=theme.PAPER, fg=theme.INK, font=theme.ui(11)).pack(
        anchor="w", padx=18, pady=(8, 3)
    )
    ttk.Combobox(
        dialog,
        textvariable=role_var,
        values=("staff", "owner"),
        state="readonly",
        width=33,
        font=theme.ui(11),
    ).pack(padx=18, pady=(0, 14))

    result: dict[str, tuple[str, str, str, str] | None] = {"value": None}

    def accept(_event: tk.Event | None = None) -> None:
        if not user_var.get().strip() or not pass_var.get():
            return
        result["value"] = (
            user_var.get().strip(),
            name_var.get().strip() or user_var.get().strip(),
            role_var.get(),
            pass_var.get(),
        )
        dialog.destroy()

    btns = tk.Frame(dialog, bg=theme.PAPER)
    btns.pack(fill="x", padx=18, pady=(0, 16))
    FlatButton(btns, "CANCEL", dialog.destroy, bg=theme.PAPER_DEEP, fg=theme.INK, hover=theme.LINE).pack(
        side="right"
    )
    FlatButton(btns, "CREATE USER", accept, bg=theme.HEADER, fg=theme.CREAM).pack(side="right", padx=(0, 8))
    dialog.bind("<Escape>", lambda _e: dialog.destroy())
    dialog.update_idletasks()
    parent = master.winfo_toplevel()
    x = parent.winfo_rootx() + max(0, (parent.winfo_width() - dialog.winfo_reqwidth()) // 2)
    y = parent.winfo_rooty() + 100
    dialog.geometry(f"+{x}+{y}")
    dialog.wait_window()
    return result["value"]


def _ask_user_permissions_dialog(master: tk.Misc, user) -> tuple[str, str, str, dict[str, bool]] | None:
    dialog = tk.Toplevel(master)
    dialog.title(f"Edit User & Permissions — {user.username}")
    dialog.configure(bg=theme.PAPER)
    dialog.transient(master.winfo_toplevel())
    dialog.resizable(False, False)
    dialog.grab_set()

    tk.Label(
        dialog,
        text=f"USER: {user.username}  ({user.role.upper()})",
        bg=theme.PAPER,
        fg=theme.INK,
        font=theme.ui(13, "bold"),
    ).pack(anchor="w", padx=18, pady=(14, 8))

    name_var = tk.StringVar(value=user.full_name)
    role_var = tk.StringVar(value=user.role)
    pass_var = tk.StringVar()

    tk.Label(dialog, text="Full Name", bg=theme.PAPER, fg=theme.INK, font=theme.ui(10, "bold")).pack(
        anchor="w", padx=18, pady=(4, 2)
    )
    tk.Entry(
        dialog,
        textvariable=name_var,
        font=theme.ui(11),
        bg=theme.WHITE,
        fg=theme.INK,
        relief="flat",
        highlightthickness=1,
        highlightbackground=theme.LINE,
        width=36,
    ).pack(padx=18, pady=(0, 8), ipady=4)

    tk.Label(dialog, text="Role", bg=theme.PAPER, fg=theme.INK, font=theme.ui(10, "bold")).pack(
        anchor="w", padx=18, pady=(2, 2)
    )
    role_combo = ttk.Combobox(
        dialog, textvariable=role_var, values=("staff", "owner"), state="readonly", width=33, font=theme.ui(11)
    )
    role_combo.pack(padx=18, pady=(0, 8))

    tk.Label(
        dialog,
        text="New Password (leave blank to keep current)",
        bg=theme.PAPER,
        fg=theme.INK,
        font=theme.ui(10, "bold"),
    ).pack(anchor="w", padx=18, pady=(2, 2))
    tk.Entry(
        dialog,
        textvariable=pass_var,
        show="•",
        font=theme.ui(11),
        bg=theme.WHITE,
        fg=theme.INK,
        relief="flat",
        highlightthickness=1,
        highlightbackground=theme.LINE,
        width=36,
    ).pack(padx=18, pady=(0, 10), ipady=4)

    tk.Label(
        dialog,
        text="PERMISSIONS (Staff role; Owner always has full access)",
        bg=theme.PAPER,
        fg=theme.MUTED,
        font=theme.ui(9, "bold"),
    ).pack(anchor="w", padx=18, pady=(4, 4))

    perm_vars: dict[str, tk.BooleanVar] = {}
    perm_checks: list[ttk.Checkbutton] = []
    for key, label in PERMISSION_KEYS:
        var = tk.BooleanVar(value=getattr(user, key))
        chk = ttk.Checkbutton(dialog, text=label, variable=var)
        chk.pack(anchor="w", padx=22, pady=2)
        perm_vars[key] = var
        perm_checks.append(chk)

    def sync_role_state(*_args) -> None:
        is_owner = role_var.get() == "owner"
        for chk in perm_checks:
            chk.configure(state="disabled" if is_owner else "normal")
        if is_owner:
            for var in perm_vars.values():
                var.set(True)

    role_combo.bind("<<ComboboxSelected>>", sync_role_state)
    sync_role_state()

    result: dict[str, tuple[str, str, str, dict[str, bool]] | None] = {"value": None}

    def accept(_event: tk.Event | None = None) -> None:
        perms = {k: bool(v.get()) for k, v in perm_vars.items()}
        result["value"] = (name_var.get().strip(), role_var.get(), pass_var.get(), perms)
        dialog.destroy()

    btns = tk.Frame(dialog, bg=theme.PAPER)
    btns.pack(fill="x", padx=18, pady=(12, 16))
    FlatButton(btns, "CANCEL", dialog.destroy, bg=theme.PAPER_DEEP, fg=theme.INK, hover=theme.LINE).pack(
        side="right"
    )
    FlatButton(btns, "SAVE", accept, bg=theme.HEADER, fg=theme.CREAM).pack(side="right", padx=(0, 8))
    dialog.bind("<Escape>", lambda _e: dialog.destroy())
    dialog.update_idletasks()
    parent = master.winfo_toplevel()
    x = parent.winfo_rootx() + max(0, (parent.winfo_width() - dialog.winfo_reqwidth()) // 2)
    y = parent.winfo_rooty() + 60
    dialog.geometry(f"+{x}+{y}")
    dialog.wait_window()
    return result["value"]


class DashboardFrame(tk.Frame):
    """Master setup dashboard (Points 1-11 from the design sheets)."""

    def __init__(self, master: tk.Misc, app, initial_section: str = "companies") -> None:
        super().__init__(master, bg=theme.PAPER)
        self.app = app
        self.section = initial_section
        self.selected_key: object | None = None
        self.row_items: list[dict] = []
        self.row_frames: dict[object, tk.Frame] = {}
        self.ledger_var = tk.StringVar()
        self.section_buttons: dict[str, FlatButton] = {}
        self._build()
        self._refresh_list()
        self.app.set_window_title(f"{self.app.company_name} — Dashboard")
        self.app.set_status("Dashboard: Add, Modify, Delete (Owner only), Save, and Update master records.")

    def destroy(self) -> None:
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")
        super().destroy()

    def commit_edits(self) -> bool:
        return True

    def _build(self) -> None:
        top = tk.Frame(self, bg=theme.PAPER)
        top.pack(fill="x", padx=16, pady=(12, 8))
        FlatButton(top, "←  BACK", self.app.show_home, bg=theme.HEADER, padx=12, pady=6).pack(side="left")

        role_frame = tk.Frame(top, bg=theme.PAPER)
        role_frame.pack(side="right")
        self.role_btn = FlatButton(
            role_frame,
            "",
            self.app.logout,
            bg=theme.BRASS,
            hover=theme.BRASS_DARK,
            padx=12,
            pady=6,
        )
        self.role_btn.pack(side="left", padx=(0, 8))
        self.clear_btn = FlatButton(
            role_frame,
            "DATA CLEAR",
            self.app.open_data_clear,
            bg=theme.DANGER,
            hover="#6E2222",
            padx=12,
            pady=6,
        )
        self.clear_btn.pack(side="left")

        self.banner, self.banner_labels = ruled_banner(
            self, [self.app.company_name, "DASHBOARD", "MASTER SETUP (POINTS 1–11)"]
        )
        self.banner.pack(fill="x", padx=16, pady=(0, 10))

        # Section selector matching Points 1, 2, 3, 4-11, plus Users & Permissions
        sec_bar = tk.Frame(self, bg=theme.PAPER)
        sec_bar.pack(fill="x", padx=16, pady=(0, 8))
        sections = [
            ("companies", "1. COMPANY NAME"),
            ("ledgers", "2. TYPES OF LEDGER"),
            ("sales_cols", "3. SALES DATA"),
            ("lines", "4–11. PAYMENT LINES"),
        ]
        if self.app.is_owner:
            sections.append(("users", "USERS & PERMISSIONS"))
        for key, label in sections:
            btn = FlatButton(
                sec_bar,
                label,
                lambda k=key: self._set_section(k),
                bg=theme.PAPER_DEEP,
                fg=theme.INK,
                hover=theme.LINE,
                padx=12,
                pady=6,
            )
            btn.pack(side="left", padx=(0, 8))
            self.section_buttons[key] = btn

        # Payment ledger picker (shown when section == "lines")
        self.ledger_picker = tk.Frame(sec_bar, bg=theme.PAPER)
        tk.Label(
            self.ledger_picker, text="LEDGER:", bg=theme.PAPER, fg=theme.MUTED, font=theme.ui(10, "bold")
        ).pack(side="left", padx=(10, 6))
        self.ledger_combo = ttk.Combobox(
            self.ledger_picker,
            textvariable=self.ledger_var,
            state="readonly",
            width=26,
            font=theme.ui(11),
        )
        self.ledger_combo.pack(side="left")
        self.ledger_combo.bind("<<ComboboxSelected>>", lambda _e: self._refresh_list())

        # CRUD Action Bar: ADD | MODIFY | DELETE | SAVE | UPDATE
        crud = tk.Frame(self, bg=theme.PAPER_DEEP, padx=12, pady=8)
        crud.pack(fill="x", padx=16, pady=(0, 8))
        FlatButton(crud, "ADD", self._action_add, bg=theme.HEADER, padx=14, pady=6).pack(
            side="left", padx=(0, 8)
        )
        FlatButton(crud, "MODIFY", self._action_modify, bg=theme.BRASS, hover=theme.BRASS_DARK, padx=14, pady=6).pack(
            side="left", padx=(0, 8)
        )
        self.delete_btn = FlatButton(
            crud, "DELETE", self._action_delete, bg=theme.DANGER, hover="#6E2222", padx=14, pady=6
        )
        self.delete_btn.pack(side="left", padx=(0, 8))
        FlatButton(crud, "SAVE", self._action_save, bg=theme.HEADER, padx=14, pady=6).pack(
            side="left", padx=(0, 8)
        )
        FlatButton(crud, "UPDATE", self._action_update, bg=theme.HEADER, padx=14, pady=6).pack(side="left")

        self.role_hint = tk.Label(
            crud,
            text="",
            bg=theme.PAPER_DEEP,
            fg=theme.MUTED,
            font=theme.ui(10),
        )
        self.role_hint.pack(side="right", padx=6)

        # Table area
        table = tk.Frame(self, bg=theme.PAPER)
        table.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        table.grid_columnconfigure(0, weight=1)
        table.grid_rowconfigure(1, weight=1)

        head = tk.Frame(table, bg=theme.PAPER_DEEP)
        head.grid(row=0, column=0, sticky="ew")
        head.grid_columnconfigure(1, weight=1)
        head.grid_columnconfigure(0, minsize=70)
        head.grid_columnconfigure(2, minsize=180)
        head.grid_columnconfigure(3, minsize=180)
        tk.Label(head, text="NO", bg=theme.PAPER_DEEP, fg=theme.MUTED, font=theme.ui(10, "bold")).grid(
            row=0, column=0, padx=12, pady=7, sticky="w"
        )
        self.col_title = tk.Label(
            head, text="NAME", bg=theme.PAPER_DEEP, fg=theme.MUTED, font=theme.ui(10, "bold")
        )
        self.col_title.grid(row=0, column=1, padx=8, pady=7, sticky="w")
        self.col_extra = tk.Label(
            head, text="DETAILS", bg=theme.PAPER_DEEP, fg=theme.MUTED, font=theme.ui(10, "bold")
        )
        self.col_extra.grid(row=0, column=2, padx=8, pady=7, sticky="w")
        tk.Label(head, text="ACTIONS", bg=theme.PAPER_DEEP, fg=theme.MUTED, font=theme.ui(10, "bold")).grid(
            row=0, column=3, padx=14, pady=7, sticky="e"
        )

        self.canvas = tk.Canvas(table, bg=theme.PAPER, highlightthickness=0)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.canvas.yview)
        scroll.grid(row=0, column=1, rowspan=2, sticky="ns")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.body = tk.Frame(self.canvas, bg=theme.PAPER)
        self.body.grid_columnconfigure(0, weight=1)
        self.window_id = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.window_id, width=e.width))

        self.bind_all("<MouseWheel>", self._wheel)
        self.bind_all("<Button-4>", self._wheel)
        self.bind_all("<Button-5>", self._wheel)
        self._sync_role_ui()
        self._sync_section_buttons()

    def _sync_role_ui(self) -> None:
        user = self.app.current_user
        uname = user.username if user else self.app.role
        self.role_btn.label.configure(text=f"{self.app.role.upper()}: {uname} (LOGOUT)")
        can_del = self.app.has_permission("can_delete")
        can_clear = self.app.has_permission("can_data_clear")
        self.delete_btn.set_enabled(can_del)
        self.clear_btn.set_enabled(can_clear)
        if self.app.is_owner:
            self.role_hint.configure(text="Owner: Full access & User Permissions enabled.", fg=theme.HEADER)
        else:
            self.role_hint.configure(text="Staff account: actions follow Owner permissions.", fg=theme.MUTED)

    def _sync_section_buttons(self) -> None:
        for key, btn in self.section_buttons.items():
            active = key == self.section
            bg = theme.BRASS if active else theme.PAPER_DEEP
            fg = theme.CREAM if active else theme.INK
            hover = theme.BRASS_DARK if active else theme.LINE
            btn._bg = bg
            btn._hover = hover
            btn.configure(bg=bg)
            btn.label.configure(bg=bg, fg=fg)

        if self.section == "lines":
            self._populate_ledger_combo()
            self.ledger_picker.pack(side="left")
        else:
            self.ledger_picker.pack_forget()

    def _populate_ledger_combo(self) -> None:
        ledgers = [l for l in self.app.db.ledger_types(self.app.company_id) if l.kind != "sales"]
        names = [f"{l.number:02d}. {l.name}" for l in ledgers]
        self._ledger_map = {f"{l.number:02d}. {l.name}": l for l in ledgers}
        self.ledger_combo.configure(values=names)
        if self.ledger_var.get() not in self._ledger_map and names:
            self.ledger_var.set(names[0])

    def _set_section(self, section: str) -> None:
        self.section = section
        self.selected_key = None
        self._sync_section_buttons()
        self._refresh_list()

    def _refresh_list(self) -> None:
        self.banner_labels[0].configure(text=self.app.company_name)
        for child in self.body.winfo_children():
            child.destroy()
        self.row_frames.clear()
        self.row_items.clear()

        cid = self.app.company_id
        if self.section == "companies":
            self.col_title.configure(text="COMPANY NAME")
            self.col_extra.configure(text="STATUS")
            for idx, comp in enumerate(self.app.db.companies()):
                letter = chr(ord("A") + idx) if idx < 26 else str(idx + 1)
                extra = "ACTIVE" if comp.id == cid else ""
                self.row_items.append({"key": comp.id, "code": letter, "name": comp.name, "extra": extra})
        elif self.section == "ledgers":
            self.col_title.configure(text="TYPE OF LEDGER")
            self.col_extra.configure(text="PERIOD KIND")
            for idx, ledger in enumerate(self.app.db.ledger_types(cid)):
                letter = chr(ord("A") + idx) if idx < 26 else str(idx + 1)
                self.row_items.append(
                    {"key": ledger.id, "code": letter, "name": ledger.name, "extra": ledger.kind.upper()}
                )
        elif self.section == "sales_cols":
            self.col_title.configure(text="SALES DATA COLUMN")
            self.col_extra.configure(text="NET SALE")
            for idx, col in enumerate(self.app.db.sales_columns(cid), start=1):
                extra = "COUNTS IN NET" if col.counts_toward_net else "PAYMENT / OTHER"
                self.row_items.append(
                    {"key": col.id, "code": f"{idx:02d}", "name": col.label, "extra": extra}
                )
        elif self.section == "users":
            self.col_title.configure(text="USER ACCOUNT")
            self.col_extra.configure(text="ROLE / PERMISSIONS")
            for idx, user in enumerate(self.app.db.users(), start=1):
                if user.role == "owner":
                    extra = "OWNER — ALL PERMISSIONS"
                else:
                    granted = sum(1 for k, _l in PERMISSION_KEYS if getattr(user, k))
                    extra = f"STAFF — {granted}/{len(PERMISSION_KEYS)} PERMISSIONS"
                self.row_items.append(
                    {"key": user.id, "code": f"{idx:02d}", "name": f"{user.username} ({user.full_name})", "extra": extra}
                )
        else:
            self._populate_ledger_combo()
            ledger = self._ledger_map.get(self.ledger_var.get())
            self.col_title.configure(text=ledger.name if ledger else "LINE ITEM")
            self.col_extra.configure(text="TYPE")
            if ledger is not None:
                for cat in self.app.db.categories(ledger.id, company_id=cid):
                    extra = "CUSTOM" if cat.is_custom else "PRINTED"
                    self.row_items.append(
                        {"key": cat.id, "code": cat.code, "name": cat.name, "extra": extra}
                    )

        can_delete = self.app.has_permission("can_delete")
        can_modify = self.app.has_permission("can_modify")
        for idx, item in enumerate(self.row_items):
            selected = item["key"] == self.selected_key
            bg = theme.TODAY if selected else (theme.PAPER if idx % 2 == 0 else theme.WHITE)
            row = tk.Frame(self.body, bg=bg)
            row.grid(row=idx, column=0, sticky="ew")
            row.grid_columnconfigure(1, weight=1)
            row.grid_columnconfigure(0, minsize=70)
            row.grid_columnconfigure(2, minsize=180)
            row.grid_columnconfigure(3, minsize=180)

            code_lbl = tk.Label(row, text=item["code"], bg=bg, fg=theme.INK, font=theme.money(11))
            code_lbl.grid(row=0, column=0, padx=12, pady=6, sticky="w")
            name_lbl = tk.Label(row, text=item["name"], bg=bg, fg=theme.INK, font=theme.ui(12, "bold"), anchor="w")
            name_lbl.grid(row=0, column=1, padx=8, pady=6, sticky="ew")
            extra_lbl = tk.Label(row, text=item["extra"], bg=bg, fg=theme.MUTED, font=theme.ui(10), anchor="w")
            extra_lbl.grid(row=0, column=2, padx=8, pady=6, sticky="w")

            actions = tk.Frame(row, bg=bg)
            actions.grid(row=0, column=3, padx=10, pady=4, sticky="e")
            mod_btn = FlatButton(
                actions,
                "MODIFY",
                lambda k=item["key"]: self._modify_key(k),
                bg=theme.PAPER_DEEP,
                fg=theme.INK,
                hover=theme.LINE,
                font=theme.ui(9, "bold"),
                padx=10,
                pady=3,
            )
            mod_btn.pack(side="left", padx=(0, 6))
            mod_btn.set_enabled(can_modify or self.section == "users")
            del_btn = FlatButton(
                actions,
                "DELETE",
                lambda k=item["key"]: self._delete_key(k),
                bg=theme.PAPER_DEEP,
                fg=theme.DANGER,
                hover=theme.DANGER_BG,
                font=theme.ui(9, "bold"),
                padx=10,
                pady=3,
            )
            del_btn.pack(side="left")
            del_btn.set_enabled(can_delete)

            for w in (row, code_lbl, name_lbl, extra_lbl):
                w.bind("<Button-1>", lambda _e, k=item["key"]: self._select(k))
            self.row_frames[item["key"]] = row

        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _select(self, key: object) -> None:
        self.selected_key = key
        if self.section == "companies" and isinstance(key, int):
            self.app.set_company(key)
        self._refresh_list()

    def _action_add(self) -> None:
        if not self.app.require_permission("can_add_line", "add items"):
            return
        cid = self.app.company_id
        try:
            if self.section == "companies":
                name = ask_text(self, "Add Company", "Company Name", button_text="ADD")
                if name:
                    comp = self.app.db.add_company(name)
                    self.selected_key = comp.id
                    self.app.set_status(f"Added company {comp.name}")
            elif self.section == "ledgers":
                res = _ask_ledger_dialog(self, "Add Ledger Type", button_text="ADD")
                if res:
                    ledger = self.app.db.add_ledger_type(res[0], res[1], company_id=cid)
                    self.selected_key = ledger.id
                    self.app.set_status(f"Added ledger {ledger.name}")
            elif self.section == "sales_cols":
                res = _ask_sales_col_dialog(self)
                if res:
                    col = self.app.db.add_sales_column(res[0], counts_toward_net=res[1], company_id=cid)
                    self.selected_key = col.id
                    self.app.set_status(f"Added sales column {col.label}")
            elif self.section == "users":
                if not self.app.require_owner("manage users"):
                    return
                res = _ask_user_dialog(self)
                if res:
                    user = self.app.db.add_user(res[0], res[1], res[2], res[3])
                    self.selected_key = user.id
                    self.app.set_status(f"Added user {user.username} ({user.role.upper()})")
            else:
                ledger = self._ledger_map.get(self.ledger_var.get())
                if ledger is None:
                    return
                name = ask_text(self, f"Add Line — {ledger.name}", "Description", button_text="ADD")
                if name:
                    cat = self.app.db.add_category(ledger.id, name, company_id=cid)
                    self.selected_key = cat.id
                    self.app.set_status(f"Added line {cat.name}")
        except ValueError as exc:
            messagebox.showerror("Dashboard", str(exc), parent=self)
            return
        self._refresh_list()

    def _action_modify(self) -> None:
        if self.selected_key is None:
            self.app.set_status("Select a row first, or click MODIFY on a row.")
            return
        self._modify_key(self.selected_key)

    def _modify_key(self, key: object) -> None:
        if self.section != "users" and not self.app.require_permission("can_modify", "modify items"):
            return
        self.selected_key = key
        cid = self.app.company_id
        try:
            if self.section == "companies":
                comp = self.app.db.get_company(int(key))
                name = ask_text(
                    self, "Modify Company", "Company Name", initial=comp.name, button_text="UPDATE"
                )
                if name:
                    updated = self.app.db.rename_company(comp.id, name)
                    if comp.id == self.app.company_id:
                        self.app.set_company(updated.id)
                    self.app.set_status(f"Updated company to {updated.name}")
            elif self.section == "ledgers":
                ledger = self.app.db.get_ledger_type(str(key), company_id=cid)
                res = _ask_ledger_dialog(
                    self,
                    "Modify Ledger Type",
                    initial_name=ledger.name,
                    initial_kind=ledger.kind,
                    allow_kind=(ledger.id != "sales"),
                    button_text="UPDATE",
                )
                if res:
                    updated = self.app.db.rename_ledger_type(
                        ledger.id, res[0], res[1] if ledger.id != "sales" else None, company_id=cid
                    )
                    self.app.set_status(f"Updated ledger to {updated.name}")
            elif self.section == "sales_cols":
                cols = {c.id: c for c in self.app.db.sales_columns(cid)}
                col = cols[int(key)]
                name = ask_text(
                    self, "Modify Sales Column", "Column Name", initial=col.label, button_text="UPDATE"
                )
                if name:
                    self.app.db.rename_sales_column(col.id, name)
                    self.app.set_status("Updated sales column")
            elif self.section == "users":
                if not self.app.require_owner("edit user permissions"):
                    return
                user = self.app.db.get_user(int(key))
                res = _ask_user_permissions_dialog(self, user)
                if res:
                    full_name, new_role, new_pass, perms = res
                    updated = self.app.db.update_user_permissions(
                        user.id, perms, full_name=full_name, role=new_role
                    )
                    if new_pass:
                        self.app.db.set_user_password(user.id, new_pass)
                    if self.app.current_user and self.app.current_user.id == updated.id:
                        self.app.current_user = updated
                    self.app.set_status(f"Updated permissions for {updated.username}")
            else:
                ledger = self._ledger_map.get(self.ledger_var.get())
                if ledger is None:
                    return
                cats = {c.id: c for c in self.app.db.categories(ledger.id, company_id=cid)}
                cat = cats[int(key)]
                name = ask_text(
                    self, f"Modify Line — {ledger.name}", "Description", initial=cat.name, button_text="UPDATE"
                )
                if name:
                    self.app.db.rename_category(cat.id, name)
                    self.app.set_status("Updated line item")
        except ValueError as exc:
            messagebox.showerror("Dashboard", str(exc), parent=self)
            return
        self._refresh_list()

    def _action_delete(self) -> None:
        if self.selected_key is None:
            self.app.set_status("Select a row first, or click DELETE on a row.")
            return
        self._delete_key(self.selected_key)

    def _delete_key(self, key: object) -> None:
        if not self.app.require_permission("can_delete", "delete items in Dashboard"):
            return
        cid = self.app.company_id
        try:
            if self.section == "companies":
                comp = self.app.db.get_company(int(key))
                if not messagebox.askyesno(
                    "Delete Company",
                    f"Delete {comp.name} and ALL its ledgers and entries?",
                    parent=self,
                ):
                    return
                self.app.db.delete_company(comp.id)
                remaining = self.app.db.companies()
                self.app.set_company(remaining[0].id)
                self.selected_key = None
                self.app.set_status(f"Deleted company {comp.name}")
            elif self.section == "ledgers":
                ledger = self.app.db.get_ledger_type(str(key), company_id=cid)
                if not messagebox.askyesno(
                    "Delete Ledger",
                    f"Delete {ledger.name} and all its saved entries for {self.app.company_name}?",
                    parent=self,
                ):
                    return
                self.app.db.delete_ledger_type(ledger.id, company_id=cid)
                self.selected_key = None
                self.app.set_status(f"Deleted ledger {ledger.name}")
            elif self.section == "sales_cols":
                cols = {c.id: c for c in self.app.db.sales_columns(cid)}
                col = cols[int(key)]
                if not messagebox.askyesno(
                    "Delete Sales Column",
                    f"Delete sales column {col.label}?",
                    parent=self,
                ):
                    return
                self.app.db.delete_sales_column(col.id)
                self.selected_key = None
                self.app.set_status(f"Deleted sales column {col.label}")
            elif self.section == "users":
                if not self.app.require_owner("delete user accounts"):
                    return
                user = self.app.db.get_user(int(key))
                if self.app.current_user and user.id == self.app.current_user.id:
                    messagebox.showerror("Dashboard", "Cannot delete the currently logged-in user.", parent=self)
                    return
                if not messagebox.askyesno(
                    "Delete User",
                    f"Delete user {user.username}?",
                    parent=self,
                ):
                    return
                self.app.db.delete_user(user.id)
                self.selected_key = None
                self.app.set_status(f"Deleted user {user.username}")
            else:
                ledger = self._ledger_map.get(self.ledger_var.get())
                if ledger is None:
                    return
                cats = {c.id: c for c in self.app.db.categories(ledger.id, company_id=cid)}
                cat = cats[int(key)]
                if not messagebox.askyesno(
                    "Delete Line Item",
                    f"Delete {cat.name} and any saved amounts for it?",
                    parent=self,
                ):
                    return
                self.app.db.delete_category(cat.id, allow_printed=True)
                self.selected_key = None
                self.app.set_status(f"Deleted line {cat.name}")
        except ValueError as exc:
            messagebox.showerror("Dashboard", str(exc), parent=self)
            return
        self._refresh_list()

    def _action_save(self) -> None:
        self.app.db.conn.commit()
        self.app.set_status("Dashboard changes saved.")

    def _action_update(self) -> None:
        self.app.db.conn.commit()
        self._refresh_list()
        self.app.set_status("Dashboard updated.")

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
        self.canvas.yview_scroll(step, "units")
