"""Shared window pieces: buttons, money cells, and the ruled page banner."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable

from tulsi import theme
from tulsi.money import AmountError, format_rupees, parse_rupees


class FlatButton(tk.Frame):
    """A coloured button that looks the same on Windows and macOS."""

    def __init__(
        self,
        master: tk.Misc,
        text: str,
        command: Callable[[], None],
        *,
        bg: str = theme.HEADER,
        fg: str = theme.CREAM,
        hover: str | None = None,
        font: tuple | None = None,
        padx: int = 16,
        pady: int = 8,
    ) -> None:
        super().__init__(master, bg=bg, cursor="hand2")
        self._command = command
        self._bg = bg
        self._hover = hover or theme.HEADER_DEEP
        self._enabled = True
        self.label = tk.Label(
            self,
            text=text,
            bg=bg,
            fg=fg,
            font=font or theme.ui(11, "bold"),
            padx=padx,
            pady=pady,
            cursor="hand2",
        )
        self.label.pack()
        for widget in (self, self.label):
            widget.bind("<Button-1>", self._click)
            widget.bind("<Enter>", self._enter)
            widget.bind("<Leave>", self._leave)

    def _click(self, _event: tk.Event) -> None:
        if self._enabled:
            self._command()

    def _enter(self, _event: tk.Event) -> None:
        if self._enabled:
            self.configure(bg=self._hover)
            self.label.configure(bg=self._hover)

    def _leave(self, _event: tk.Event) -> None:
        self.configure(bg=self._bg)
        self.label.configure(bg=self._bg)

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        color = self._bg if enabled else theme.LINE
        ink = theme.CREAM if enabled else theme.MUTED
        cursor = "hand2" if enabled else "arrow"
        self.configure(bg=color, cursor=cursor)
        self.label.configure(bg=color, fg=ink, cursor=cursor)


class MoneyEntry(tk.Entry):
    """A rupee cell. Blank means no figure. Saving happens when the cell is left."""

    def __init__(
        self,
        master: tk.Misc,
        *,
        on_commit: Callable[[int | None], None],
        on_change: Callable[[], None] | None = None,
        width_px: int = 110,
    ) -> None:
        super().__init__(
            master,
            font=theme.money(12),
            bg=theme.WHITE,
            fg=theme.INK,
            insertbackground=theme.INK,
            relief="flat",
            justify="right",
            highlightthickness=1,
            highlightbackground=theme.LINE,
            highlightcolor=theme.BRASS,
        )
        self.on_commit = on_commit
        self.on_change = on_change
        self._loading = False
        self._committing = False
        self._last_good: int | None = None
        self._width_px = width_px
        self.bind("<KeyRelease>", self._typed)
        self.bind("<FocusOut>", lambda _event: self.commit())
        self.bind("<FocusIn>", self._select_all)

    def _select_all(self, _event: tk.Event) -> None:
        def select() -> None:
            try:
                self.select_range(0, "end")
            except tk.TclError:
                return

        self.after(1, select)

    def _typed(self, _event: tk.Event) -> None:
        if self._loading:
            return
        self._paint_sign()
        if self.on_change is not None:
            self.on_change()

    def _paint_sign(self) -> None:
        ok, paise = self.read()
        if not ok:
            self.configure(bg=theme.DANGER_BG, fg=theme.DANGER)
            return
        self.configure(bg=theme.WHITE, fg=theme.DANGER if paise is not None and paise < 0 else theme.INK)

    def read(self) -> tuple[bool, int | None]:
        try:
            return True, parse_rupees(self.get())
        except AmountError:
            return False, None

    def set_paise(self, paise: int | None) -> None:
        self._loading = True
        self.delete(0, "end")
        if paise is not None:
            self.insert(0, format_rupees(paise))
        self._last_good = paise
        self._loading = False
        self._paint_sign()

    def commit(self) -> bool:
        if self._loading or self._committing:
            return True
        self._committing = True
        try:
            ok, paise = self.read()
            if not ok:
                self._paint_sign()
                return False
            self._loading = True
            self.delete(0, "end")
            if paise is not None:
                self.insert(0, format_rupees(paise))
            self._loading = False
            self._paint_sign()
            if paise != self._last_good:
                self._last_good = paise
                self.on_commit(paise)
            if self.on_change is not None:
                self.on_change()
            return True
        finally:
            self._committing = False


def ruled_banner(parent: tk.Misc, parts: list[str]) -> tuple[tk.Frame, list[tk.Label]]:
    """The three-cell title drawn at the top of each sheet."""
    outer = tk.Frame(parent, bg=theme.INK, padx=1, pady=1)
    inner = tk.Frame(outer, bg=theme.PAPER)
    inner.pack(fill="x")
    columns = len(parts) * 2 - 1
    for index in range(columns):
        inner.grid_columnconfigure(index, weight=1 if index % 2 == 0 else 0)
    labels: list[tk.Label] = []
    for index, text in enumerate(parts):
        label = tk.Label(
            inner,
            text=text,
            bg=theme.PAPER,
            fg=theme.INK,
            font=theme.ui(13, "bold"),
            padx=12,
            pady=10,
        )
        label.grid(row=0, column=index * 2, sticky="nsew")
        labels.append(label)
        if index < len(parts) - 1:
            tk.Frame(inner, bg=theme.INK, width=1).grid(row=0, column=index * 2 + 1, sticky="ns")
    return outer, labels


def bind_mousewheel(widget: tk.Canvas, canvas: tk.Canvas) -> None:
    """Scroll the canvas while the pointer is over it."""

    def on_wheel(event: tk.Event) -> None:
        if getattr(event, "delta", 0):
            step = -1 if event.delta > 0 else 1
            if abs(event.delta) >= 120:
                step = int(-event.delta / 120)
            canvas.yview_scroll(step, "units")
        elif getattr(event, "num", None) == 4:
            canvas.yview_scroll(-1, "units")
        elif getattr(event, "num", None) == 5:
            canvas.yview_scroll(1, "units")

    def bind(_event: tk.Event) -> None:
        widget.bind_all("<MouseWheel>", on_wheel)
        widget.bind_all("<Button-4>", on_wheel)
        widget.bind_all("<Button-5>", on_wheel)

    def unbind(_event: tk.Event) -> None:
        widget.unbind_all("<MouseWheel>")
        widget.unbind_all("<Button-4>")
        widget.unbind_all("<Button-5>")

    widget.bind("<Enter>", bind)
    widget.bind("<Leave>", unbind)


def ask_text(master: tk.Misc, title: str, label: str) -> str | None:
    """Small modal for a new payment-line description. None if cancelled."""
    dialog = tk.Toplevel(master)
    dialog.title(title)
    dialog.configure(bg=theme.PAPER)
    dialog.transient(master.winfo_toplevel())
    dialog.resizable(False, False)
    dialog.grab_set()

    tk.Label(dialog, text=label, bg=theme.PAPER, fg=theme.INK, font=theme.ui(12)).pack(
        anchor="w", padx=18, pady=(16, 6)
    )
    value = tk.StringVar()
    entry = tk.Entry(
        dialog,
        textvariable=value,
        font=theme.ui(13),
        bg=theme.WHITE,
        fg=theme.INK,
        relief="flat",
        highlightthickness=1,
        highlightbackground=theme.LINE,
        highlightcolor=theme.BRASS,
        width=42,
    )
    entry.pack(padx=18, pady=(0, 14), ipady=6)
    chosen: dict[str, str | None] = {"text": None}

    def accept(_event: tk.Event | None = None) -> None:
        text = value.get().strip()
        if not text:
            return
        chosen["text"] = text
        dialog.destroy()

    def cancel(_event: tk.Event | None = None) -> None:
        dialog.destroy()

    buttons = tk.Frame(dialog, bg=theme.PAPER)
    buttons.pack(fill="x", padx=18, pady=(0, 16))
    FlatButton(buttons, "CANCEL", cancel, bg=theme.PAPER_DEEP, fg=theme.INK, hover=theme.LINE).pack(
        side="right"
    )
    FlatButton(buttons, "ADD LINE", accept, bg=theme.HEADER, fg=theme.CREAM).pack(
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
    return chosen["text"]
