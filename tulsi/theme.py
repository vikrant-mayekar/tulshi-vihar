"""Colours and fonts. The books are paper; the window is a dark green register."""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont

INK = "#1C1915"
MUTED = "#6B6258"
PAPER = "#F7F1E6"
PAPER_DEEP = "#EFE6D6"
SUNDAY = "#F3E4D0"
TODAY = "#E5F0EA"
WHITE = "#FFFcf7"
LINE = "#D9CDB8"
HEADER = "#1E3A34"
HEADER_DEEP = "#16302B"
BRASS = "#A6843D"
BRASS_DARK = "#7C6228"
CREAM = "#F4EFE4"
DANGER = "#8C3030"
DANGER_BG = "#F8E4E0"
ROW_LINE = "#E4D8C6"

FONT_UI = "TkDefaultFont"
FONT_TITLE = "TkDefaultFont"
FONT_MONEY = "TkDefaultFont"


def init_fonts(root: tk.Misc) -> None:
    global FONT_UI, FONT_TITLE, FONT_MONEY
    families = set(tkfont.families(root))

    def pick(options: tuple[str, ...]) -> str:
        for name in options:
            if name in families:
                return name
        return "TkDefaultFont"

    FONT_UI = pick(("Segoe UI", "Helvetica Neue", "Helvetica", "Arial"))
    FONT_TITLE = pick(("Georgia", "Times New Roman", "Times", "Palatino"))
    FONT_MONEY = pick(("Consolas", "Cascadia Mono", "Menlo", "SF Mono", "Courier New"))


def ui(size: int, weight: str = "normal") -> tuple:
    if weight == "normal":
        return (FONT_UI, size)
    return (FONT_UI, size, weight)


def title(size: int, weight: str = "bold") -> tuple:
    if weight == "normal":
        return (FONT_TITLE, size)
    return (FONT_TITLE, size, weight)


def money(size: int, weight: str = "normal") -> tuple:
    if weight == "normal":
        return (FONT_MONEY, size)
    return (FONT_MONEY, size, weight)
