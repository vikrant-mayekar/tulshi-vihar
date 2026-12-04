"""SQLite storage for sales days and payment lines."""

from __future__ import annotations

import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

from tulsi.catalog import SEED_LINES
from tulsi.periods import period_match


SALES_FIELDS = (
    "net_sale",
    "zomato_dining",
    "swiggy_dineout",
    "app_dining",
    "zomato_delivery",
    "swiggy_delivery",
    "app_delivery",
    "paytm",
    "cards",
    "pluxee",
    "other",
    "party_bill",
)


@dataclass(frozen=True)
class Category:
    id: int
    ledger_id: str
    code: str
    name: str
    sort_order: int
    is_custom: bool


def default_db_path() -> Path:
    if getattr(sys, "frozen", False):
        root = Path(sys.executable).resolve().parent
    else:
        root = Path(__file__).resolve().parent.parent
    return root / "data" / "tulsi_vihar.db"


class Database:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA journal_mode = WAL")
        self._create()
        self.seed()

    def close(self) -> None:
        self.conn.close()

    def _create(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY,
                ledger_id TEXT NOT NULL,
                code TEXT NOT NULL,
                name TEXT NOT NULL,
                sort_order INTEGER NOT NULL,
                is_custom INTEGER NOT NULL DEFAULT 0,
                UNIQUE (ledger_id, code)
            );

            CREATE TABLE IF NOT EXISTS payments (
                ledger_id TEXT NOT NULL,
                period_key TEXT NOT NULL,
                category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
                amount_paise INTEGER NOT NULL,
                PRIMARY KEY (ledger_id, period_key, category_id)
            );

            CREATE TABLE IF NOT EXISTS sales (
                year INTEGER NOT NULL,
                month INTEGER NOT NULL,
                day INTEGER NOT NULL,
                net_sale INTEGER,
                zomato_dining INTEGER,
                swiggy_dineout INTEGER,
                app_dining INTEGER,
                zomato_delivery INTEGER,
                swiggy_delivery INTEGER,
                app_delivery INTEGER,
                paytm INTEGER,
                cards INTEGER,
                pluxee INTEGER,
                other INTEGER,
                party_bill INTEGER,
                PRIMARY KEY (year, month, day)
            );
            """
        )
        self.conn.commit()

    def seed(self) -> None:
        for ledger_id, lines in SEED_LINES.items():
            for sort_order, code, name in lines:
                row = self.conn.execute(
                    "SELECT id, is_custom FROM categories WHERE ledger_id = ? AND code = ?",
                    (ledger_id, code),
                ).fetchone()
                if row is None:
                    self.conn.execute(
                        """
                        INSERT INTO categories (ledger_id, code, name, sort_order, is_custom)
                        VALUES (?, ?, ?, ?, 0)
                        """,
                        (ledger_id, code, name, sort_order),
                    )
                elif row["is_custom"] == 0:
                    self.conn.execute(
                        "UPDATE categories SET name = ?, sort_order = ? WHERE id = ?",
                        (name, sort_order, row["id"]),
                    )
        self.conn.commit()

    def get_meta(self, key: str) -> str | None:
        row = self.conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return None if row is None else str(row["value"])

    def set_meta(self, key: str, value: str) -> None:
        self.conn.execute(
            """
            INSERT INTO meta (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, value),
        )
        self.conn.commit()

    def categories(self, ledger_id: str) -> list[Category]:
        rows = self.conn.execute(
            """
            SELECT id, ledger_id, code, name, sort_order, is_custom
            FROM categories
            WHERE ledger_id = ?
            ORDER BY sort_order, id
            """,
            (ledger_id,),
        )
        return [
            Category(
                id=row["id"],
                ledger_id=row["ledger_id"],
                code=row["code"],
                name=row["name"],
                sort_order=row["sort_order"],
                is_custom=bool(row["is_custom"]),
            )
            for row in rows
        ]

    def category_name_taken(self, ledger_id: str, name: str) -> bool:
        row = self.conn.execute(
            """
            SELECT 1 FROM categories
            WHERE ledger_id = ? AND lower(name) = lower(?)
            """,
            (ledger_id, name.strip()),
        ).fetchone()
        return row is not None

    def add_category(self, ledger_id: str, name: str) -> Category:
        clean = " ".join(name.strip().split())
        if not clean:
            raise ValueError("A line needs a description")
        if self.category_name_taken(ledger_id, clean):
            raise ValueError("That line is already on this page")
        current = self.conn.execute(
            "SELECT code FROM categories WHERE ledger_id = ?",
            (ledger_id,),
        ).fetchall()
        numbers = []
        for row in current:
            try:
                numbers.append(int(row["code"]))
            except ValueError:
                continue
        number = (max(numbers) if numbers else 0) + 1
        code = f"{number:02d}"
        cursor = self.conn.execute(
            """
            INSERT INTO categories (ledger_id, code, name, sort_order, is_custom)
            VALUES (?, ?, ?, ?, 1)
            """,
            (ledger_id, code, clean.upper(), number),
        )
        self.conn.commit()
        return Category(
            id=int(cursor.lastrowid),
            ledger_id=ledger_id,
            code=code,
            name=clean.upper(),
            sort_order=number,
            is_custom=True,
        )

    def delete_category(self, category_id: int) -> None:
        row = self.conn.execute(
            "SELECT is_custom FROM categories WHERE id = ?",
            (category_id,),
        ).fetchone()
        if row is None:
            return
        if row["is_custom"] == 0:
            raise ValueError("Printed lines stay on the page")
        self.conn.execute("DELETE FROM payments WHERE category_id = ?", (category_id,))
        self.conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        self.conn.commit()

    def payment_amounts(self, ledger_id: str, period_key: str) -> dict[int, int]:
        rows = self.conn.execute(
            """
            SELECT category_id, amount_paise
            FROM payments
            WHERE ledger_id = ? AND period_key = ?
            """,
            (ledger_id, period_key),
        )
        return {row["category_id"]: row["amount_paise"] for row in rows}

    def set_payment(
        self,
        ledger_id: str,
        period_key: str,
        category_id: int,
        paise: int | None,
    ) -> None:
        if paise is None:
            self.conn.execute(
                """
                DELETE FROM payments
                WHERE ledger_id = ? AND period_key = ? AND category_id = ?
                """,
                (ledger_id, period_key, category_id),
            )
        else:
            self.conn.execute(
                """
                INSERT INTO payments (ledger_id, period_key, category_id, amount_paise)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(ledger_id, period_key, category_id)
                DO UPDATE SET amount_paise = excluded.amount_paise
                """,
                (ledger_id, period_key, category_id, paise),
            )
        self.conn.commit()

    def payment_total(self, ledger_id: str, kind: str, year: int, month: int) -> tuple[int, bool]:
        """Return (paise, whether any amount has been saved)."""
        clause, value = period_match(kind, year, month)
        row = self.conn.execute(
            f"""
            SELECT COALESCE(SUM(amount_paise), 0) AS total, COUNT(*) AS n
            FROM payments
            WHERE ledger_id = ? AND {clause}
            """,
            (ledger_id, value),
        ).fetchone()
        return int(row["total"]), int(row["n"]) > 0

    def sales_month(self, year: int, month: int) -> dict[int, dict[str, int | None]]:
        columns = ", ".join(SALES_FIELDS)
        rows = self.conn.execute(
            f"""
            SELECT day, {columns}
            FROM sales
            WHERE year = ? AND month = ?
            """,
            (year, month),
        )
        found: dict[int, dict[str, int | None]] = {}
        for row in rows:
            found[row["day"]] = {field: row[field] for field in SALES_FIELDS}
        return found

    def set_sales_field(
        self,
        year: int,
        month: int,
        day: int,
        field: str,
        paise: int | None,
    ) -> None:
        if field not in SALES_FIELDS:
            raise ValueError(field)
        self.conn.execute(
            "INSERT OR IGNORE INTO sales (year, month, day) VALUES (?, ?, ?)",
            (year, month, day),
        )
        self.conn.execute(
            f"UPDATE sales SET {field} = ? WHERE year = ? AND month = ? AND day = ?",
            (paise, year, month, day),
        )
        columns = " AND ".join(f"{name} IS NULL" for name in SALES_FIELDS)
        self.conn.execute(
            f"DELETE FROM sales WHERE year = ? AND month = ? AND day = ? AND {columns}",
            (year, month, day),
        )
        self.conn.commit()

    def sales_gross_total(self, year: int, month: int) -> tuple[int, bool]:
        from tulsi.money import gst_and_gross

        rows = self.sales_month(year, month)
        if not rows:
            return 0, False
        total = 0
        any_net = False
        for fields in rows.values():
            _gst, gross = gst_and_gross(fields["net_sale"])
            if gross is not None:
                total += gross
                any_net = True
            elif any(value is not None for value in fields.values()):
                any_net = True
        return total, any_net

    def backup_to(self, dest: Path) -> None:
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        self.conn.commit()
        target = sqlite3.connect(dest)
        try:
            with target:
                self.conn.backup(target)
        finally:
            target.close()
