"""Tulsi Vihar ledger.

Windows desktop books for sales and payments, taken from the handwritten sheets.
Run this file, or double-click "Tulsi Vihar.bat" on Windows.
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path


def _windows_dpi() -> None:
    if sys.platform != "win32":
        return
    try:
        from ctypes import windll

        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            from ctypes import windll

            windll.user32.SetProcessDPIAware()
        except Exception:
            return


def main(db_path: Path | None = None) -> None:
    _windows_dpi()
    from tulsi.app import TulsiApp

    app = TulsiApp(db_path)
    app.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log = Path(__file__).resolve().parent / "data" / "error.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as handle:
            traceback.print_exc(file=handle)
        raise
