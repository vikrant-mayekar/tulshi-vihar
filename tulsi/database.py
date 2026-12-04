"""SQLite storage for companies, ledgers, sales days, summary/online business, and payments."""

from __future__ import annotations

import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

from tulsi.catalog import (
    DEFAULT_COMPANIES,
    DEFAULT_SALES_COLUMNS,
    LEDGERS,
    Ledger,
    SEED_LINES,
)
from tulsi.money import gst_and_gross
from tulsi.periods import period_match, year_match


SALES_FIELDS = (
    "net_sale",
    "ac",
    "non_ac",
    "take_away",
    "home_delivery",
    "pick_up",
    "rest_app",
    "bill_cancel",
    "delivery_commission",
    "zomato_dining",
    "swiggy_dineout",
    "app_dining",
    "other_dining",
    "zomato_delivery",
    "swiggy_delivery",
    "app_delivery",
    "other_delivery",
    "paytm",
    "cards",
    "pluxee",
    "other",
    "party_bill",
    "paytm_deduction",
    "cards_deduction",
    "pluxee_deduction",
    "other_deduction",
    "swiggy_dineout_deduction",
    "zomato_dining_deduction",
    "app_dining_deduction",
    "other_dining_deduction",
    "swiggy_delivery_deduction",
    "zomato_delivery_deduction",
    "app_delivery_deduction",
    "other_delivery_deduction",
)

SUMMARY_BREAKDOWN_FIELDS = (
    "ac",
    "non_ac",
    "take_away",
    "home_delivery",
    "pick_up",
    "rest_app",
    "party_bill",
)


@dataclass(frozen=True)
class Company:
    id: int
    name: str
    sort_order: int
    is_default: bool


@dataclass(frozen=True)
class Category:
    id: int
    ledger_id: str
    code: str
    name: str
    sort_order: int
    is_custom: bool
    company_id: int = 1


@dataclass(frozen=True)
class SalesColumn:
    id: int
    company_id: int
    field_key: str
    label: str
    sort_order: int
    is_custom: bool
    counts_toward_net: bool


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
        self._create_and_migrate()
        self.seed()

    def close(self) -> None:
        self.conn.close()

    def _table_columns(self, table: str) -> set[str]:
        rows = self.conn.execute(f"PRAGMA table_info({table})").fetchall()
        return {row["name"] for row in rows}

    def _create_and_migrate(self) -> None:
        cat_cols = self._table_columns("categories")
        needs_v2_migration = bool(cat_cols) and "company_id" not in cat_cols

        if needs_v2_migration:
            self.conn.execute("PRAGMA foreign_keys = OFF")
            self.conn.executescript(
                """
                ALTER TABLE categories RENAME TO categories_v1;
                ALTER TABLE payments RENAME TO payments_v1;
                ALTER TABLE sales RENAME TO sales_v1;
                """
            )

        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS companies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                sort_order INTEGER NOT NULL,
                is_default INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS ledger_types (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
                ledger_id TEXT NOT NULL,
                number INTEGER NOT NULL,
                name TEXT NOT NULL,
                kind TEXT NOT NULL,
                is_default INTEGER NOT NULL DEFAULT 0,
                UNIQUE (company_id, ledger_id)
            );

            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_id INTEGER NOT NULL DEFAULT 1 REFERENCES companies(id) ON DELETE CASCADE,
                ledger_id TEXT NOT NULL,
                code TEXT NOT NULL,
                name TEXT NOT NULL,
                sort_order INTEGER NOT NULL,
                is_custom INTEGER NOT NULL DEFAULT 0,
                UNIQUE (company_id, ledger_id, code)
            );

            CREATE TABLE IF NOT EXISTS payments (
                company_id INTEGER NOT NULL DEFAULT 1 REFERENCES companies(id) ON DELETE CASCADE,
                ledger_id TEXT NOT NULL,
                period_key TEXT NOT NULL,
                category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
                amount_paise INTEGER NOT NULL,
                PRIMARY KEY (company_id, ledger_id, period_key, category_id)
            );

            CREATE TABLE IF NOT EXISTS sales (
                company_id INTEGER NOT NULL DEFAULT 1 REFERENCES companies(id) ON DELETE CASCADE,
                year INTEGER NOT NULL,
                month INTEGER NOT NULL,
                day INTEGER NOT NULL,
                net_sale INTEGER,
                ac INTEGER,
                non_ac INTEGER,
                take_away INTEGER,
                home_delivery INTEGER,
                pick_up INTEGER,
                rest_app INTEGER,
                bill_cancel INTEGER,
                delivery_commission INTEGER,
                zomato_dining INTEGER,
                swiggy_dineout INTEGER,
                app_dining INTEGER,
                other_dining INTEGER,
                zomato_delivery INTEGER,
                swiggy_delivery INTEGER,
                app_delivery INTEGER,
                other_delivery INTEGER,
                paytm INTEGER,
                cards INTEGER,
                pluxee INTEGER,
                other INTEGER,
                party_bill INTEGER,
                paytm_deduction INTEGER,
                cards_deduction INTEGER,
                pluxee_deduction INTEGER,
                other_deduction INTEGER,
                swiggy_dineout_deduction INTEGER,
                zomato_dining_deduction INTEGER,
                app_dining_deduction INTEGER,
                other_dining_deduction INTEGER,
                swiggy_delivery_deduction INTEGER,
                zomato_delivery_deduction INTEGER,
                app_delivery_deduction INTEGER,
                other_delivery_deduction INTEGER,
                PRIMARY KEY (company_id, year, month, day)
            );

            CREATE TABLE IF NOT EXISTS sales_columns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
                field_key TEXT NOT NULL,
                label TEXT NOT NULL,
                sort_order INTEGER NOT NULL,
                is_custom INTEGER NOT NULL DEFAULT 0,
                counts_toward_net INTEGER NOT NULL DEFAULT 1,
                UNIQUE (company_id, field_key)
            );

            CREATE TABLE IF NOT EXISTS sales_custom_values (
                company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
                year INTEGER NOT NULL,
                month INTEGER NOT NULL,
                day INTEGER NOT NULL,
                column_id INTEGER NOT NULL REFERENCES sales_columns(id) ON DELETE CASCADE,
                amount_paise INTEGER NOT NULL,
                PRIMARY KEY (company_id, year, month, day, column_id)
            );
            """
        )

        # Ensure any future columns on sales exist even if table existed earlier.
        existing_sales_cols = self._table_columns("sales")
        for field in SALES_FIELDS:
            if field not in existing_sales_cols:
                self.conn.execute(f"ALTER TABLE sales ADD COLUMN {field} INTEGER")

        if needs_v2_migration:
            self.conn.execute(
                "INSERT OR IGNORE INTO companies (id, name, sort_order, is_default) VALUES (1, ?, 1, 1)",
                (DEFAULT_COMPANIES[0],),
            )
            self.conn.executescript(
                """
                INSERT INTO categories (id, company_id, ledger_id, code, name, sort_order, is_custom)
                SELECT id, 1, ledger_id, code, name, sort_order, is_custom FROM categories_v1;

                INSERT INTO payments (company_id, ledger_id, period_key, category_id, amount_paise)
                SELECT 1, ledger_id, period_key, category_id, amount_paise FROM payments_v1;

                INSERT INTO sales (
                    company_id, year, month, day, net_sale,
                    zomato_dining, swiggy_dineout, app_dining,
                    zomato_delivery, swiggy_delivery, app_delivery,
                    paytm, cards, pluxee, other, party_bill
                )
                SELECT
                    1, year, month, day, net_sale,
                    zomato_dining, swiggy_dineout, app_dining,
                    zomato_delivery, swiggy_delivery, app_delivery,
                    paytm, cards, pluxee, other, party_bill
                FROM sales_v1;

                DROP TABLE payments_v1;
                DROP TABLE categories_v1;
                DROP TABLE sales_v1;
                """
            )
            self.conn.execute("PRAGMA foreign_keys = ON")

        self.conn.commit()

    def seed(self) -> None:
        has_companies = self.conn.execute("SELECT COUNT(*) AS n FROM companies").fetchone()["n"] > 0
        if not has_companies:
            for index, name in enumerate(DEFAULT_COMPANIES, start=1):
                self.conn.execute(
                    "INSERT INTO companies (name, sort_order, is_default) VALUES (?, ?, 1)",
                    (name, index),
                )
        elif self.get_meta("companies_v2_seeded") != "1":
            max_order = self.conn.execute("SELECT COALESCE(MAX(sort_order), 0) AS m FROM companies").fetchone()["m"]
            for name in DEFAULT_COMPANIES:
                exists = self.conn.execute("SELECT 1 FROM companies WHERE upper(name) = upper(?)", (name,)).fetchone()
                if exists is None:
                    max_order += 1
                    self.conn.execute(
                        "INSERT INTO companies (name, sort_order, is_default) VALUES (?, ?, 1)",
                        (name, max_order),
                    )
        self.conn.execute(
            "INSERT OR IGNORE INTO meta (key, value) VALUES ('companies_v2_seeded', '1')"
        )

        company_rows = self.conn.execute("SELECT id FROM companies ORDER BY sort_order, id").fetchall()
        for row in company_rows:
            self._seed_company_defaults(int(row["id"]))
        self.conn.commit()

    def _seed_company_defaults(self, company_id: int) -> None:
        if self.get_meta(f"company_ledgers_seeded_{company_id}") != "1":
            for ledger in LEDGERS:
                self.conn.execute(
                    """
                    INSERT OR IGNORE INTO ledger_types (company_id, ledger_id, number, name, kind, is_default)
                    VALUES (?, ?, ?, ?, ?, 1)
                    """,
                    (company_id, ledger.id, ledger.number, ledger.name, ledger.kind),
                )
            self.conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, '1')",
                (f"company_ledgers_seeded_{company_id}",),
            )

        if self.get_meta(f"company_sales_cols_seeded_{company_id}") != "1":
            for index, (field_key, label, counts) in enumerate(DEFAULT_SALES_COLUMNS, start=1):
                self.conn.execute(
                    """
                    INSERT OR IGNORE INTO sales_columns (company_id, field_key, label, sort_order, is_custom, counts_toward_net)
                    VALUES (?, ?, ?, ?, 0, ?)
                    """,
                    (company_id, field_key, label, index, 1 if counts else 0),
                )
            self.conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, '1')",
                (f"company_sales_cols_seeded_{company_id}",),
            )

        if self.get_meta(f"company_lines_v2_seeded_{company_id}") != "1":
            for ledger_id, lines in SEED_LINES.items():
                for sort_order, code, name in lines:
                    row = self.conn.execute(
                        "SELECT id, is_custom FROM categories WHERE company_id = ? AND ledger_id = ? AND code = ?",
                        (company_id, ledger_id, code),
                    ).fetchone()
                    if row is None:
                        self.conn.execute(
                            """
                            INSERT INTO categories (company_id, ledger_id, code, name, sort_order, is_custom)
                            VALUES (?, ?, ?, ?, ?, 0)
                            """,
                            (company_id, ledger_id, code, name, sort_order),
                        )
                    elif row["is_custom"] == 0:
                        self.conn.execute(
                            "UPDATE categories SET name = ?, sort_order = ? WHERE id = ?",
                            (name, sort_order, row["id"]),
                        )
            self.conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, '1')",
                (f"company_lines_v2_seeded_{company_id}",),
            )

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

    # --- Companies (Dashboard Point 1) ---

    def companies(self) -> list[Company]:
        rows = self.conn.execute(
            "SELECT id, name, sort_order, is_default FROM companies ORDER BY sort_order, id"
        ).fetchall()
        return [
            Company(
                id=int(row["id"]),
                name=row["name"],
                sort_order=int(row["sort_order"]),
                is_default=bool(row["is_default"]),
            )
            for row in rows
        ]

    def get_company(self, company_id: int) -> Company:
        row = self.conn.execute(
            "SELECT id, name, sort_order, is_default FROM companies WHERE id = ?",
            (company_id,),
        ).fetchone()
        if row is None:
            raise KeyError(company_id)
        return Company(
            id=int(row["id"]),
            name=row["name"],
            sort_order=int(row["sort_order"]),
            is_default=bool(row["is_default"]),
        )

    def add_company(self, name: str) -> Company:
        clean = " ".join(name.strip().split()).upper()
        if not clean:
            raise ValueError("Company name cannot be blank")
        exists = self.conn.execute(
            "SELECT 1 FROM companies WHERE upper(name) = upper(?)", (clean,)
        ).fetchone()
        if exists is not None:
            raise ValueError("That company already exists")
        max_order = self.conn.execute("SELECT COALESCE(MAX(sort_order), 0) AS m FROM companies").fetchone()["m"]
        cursor = self.conn.execute(
            "INSERT INTO companies (name, sort_order, is_default) VALUES (?, ?, 0)",
            (clean, int(max_order) + 1),
        )
        company_id = int(cursor.lastrowid)
        self._seed_company_defaults(company_id)
        self.conn.commit()
        return self.get_company(company_id)

    def rename_company(self, company_id: int, new_name: str) -> Company:
        clean = " ".join(new_name.strip().split()).upper()
        if not clean:
            raise ValueError("Company name cannot be blank")
        exists = self.conn.execute(
            "SELECT 1 FROM companies WHERE upper(name) = upper(?) AND id != ?",
            (clean, company_id),
        ).fetchone()
        if exists is not None:
            raise ValueError("That company already exists")
        self.conn.execute("UPDATE companies SET name = ? WHERE id = ?", (clean, company_id))
        self.conn.commit()
        return self.get_company(company_id)

    def delete_company(self, company_id: int) -> None:
        count = self.conn.execute("SELECT COUNT(*) AS n FROM companies").fetchone()["n"]
        if count <= 1:
            raise ValueError("At least one company must remain")
        self.conn.execute("DELETE FROM companies WHERE id = ?", (company_id,))
        self.conn.commit()

    # --- Ledger Types (Dashboard Point 2) ---

    def ledger_types(self, company_id: int = 1) -> list[Ledger]:
        rows = self.conn.execute(
            """
            SELECT ledger_id, number, name, kind
            FROM ledger_types
            WHERE company_id = ?
            ORDER BY number, id
            """,
            (company_id,),
        ).fetchall()
        return [
            Ledger(
                id=row["ledger_id"],
                number=int(row["number"]),
                name=row["name"],
                kind=row["kind"],
            )
            for row in rows
        ]

    def get_ledger_type(self, ledger_id: str, company_id: int = 1) -> Ledger:
        row = self.conn.execute(
            """
            SELECT ledger_id, number, name, kind
            FROM ledger_types
            WHERE company_id = ? AND ledger_id = ?
            """,
            (company_id, ledger_id),
        ).fetchone()
        if row is None:
            raise KeyError(ledger_id)
        return Ledger(
            id=row["ledger_id"],
            number=int(row["number"]),
            name=row["name"],
            kind=row["kind"],
        )

    def add_ledger_type(self, name: str, kind: str = "monthly", company_id: int = 1) -> Ledger:
        if kind not in {"daily", "weekly", "monthly", "quarterly", "half_yearly", "yearly"}:
            raise ValueError(f"Invalid ledger period kind: {kind}")
        clean = " ".join(name.strip().split()).upper()
        if not clean:
            raise ValueError("Ledger name cannot be blank")
        exists = self.conn.execute(
            "SELECT 1 FROM ledger_types WHERE company_id = ? AND upper(name) = upper(?)",
            (company_id, clean),
        ).fetchone()
        if exists is not None:
            raise ValueError("That ledger type already exists")
        max_num = self.conn.execute(
            "SELECT COALESCE(MAX(number), 0) AS m FROM ledger_types WHERE company_id = ?",
            (company_id,),
        ).fetchone()["m"]
        number = int(max_num) + 1
        slug_base = "".join(ch.lower() if ch.isalnum() else "_" for ch in clean).strip("_") or "ledger"
        ledger_id = f"custom_{number}_{slug_base[:20]}"
        self.conn.execute(
            """
            INSERT INTO ledger_types (company_id, ledger_id, number, name, kind, is_default)
            VALUES (?, ?, ?, ?, ?, 0)
            """,
            (company_id, ledger_id, number, clean, kind),
        )
        self.conn.commit()
        return Ledger(id=ledger_id, number=number, name=clean, kind=kind)

    def rename_ledger_type(
        self,
        ledger_id: str,
        new_name: str,
        kind: str | None = None,
        company_id: int = 1,
    ) -> Ledger:
        clean = " ".join(new_name.strip().split()).upper()
        if not clean:
            raise ValueError("Ledger name cannot be blank")
        exists = self.conn.execute(
            "SELECT 1 FROM ledger_types WHERE company_id = ? AND upper(name) = upper(?) AND ledger_id != ?",
            (company_id, clean, ledger_id),
        ).fetchone()
        if exists is not None:
            raise ValueError("That ledger type already exists")
        if kind is not None and ledger_id != "sales":
            if kind not in {"daily", "weekly", "monthly", "quarterly", "half_yearly", "yearly"}:
                raise ValueError(f"Invalid ledger period kind: {kind}")
            self.conn.execute(
                "UPDATE ledger_types SET name = ?, kind = ? WHERE company_id = ? AND ledger_id = ?",
                (clean, kind, company_id, ledger_id),
            )
        else:
            self.conn.execute(
                "UPDATE ledger_types SET name = ? WHERE company_id = ? AND ledger_id = ?",
                (clean, company_id, ledger_id),
            )
        self.conn.commit()
        return self.get_ledger_type(ledger_id, company_id)

    def delete_ledger_type(self, ledger_id: str, company_id: int = 1) -> None:
        if ledger_id == "sales":
            raise ValueError("The Sales ledger cannot be deleted")
        self.conn.execute(
            "DELETE FROM payments WHERE company_id = ? AND ledger_id = ?",
            (company_id, ledger_id),
        )
        self.conn.execute(
            "DELETE FROM categories WHERE company_id = ? AND ledger_id = ?",
            (company_id, ledger_id),
        )
        self.conn.execute(
            "DELETE FROM ledger_types WHERE company_id = ? AND ledger_id = ?",
            (company_id, ledger_id),
        )
        self.conn.commit()

    # --- Sales Columns (Dashboard Point 3) ---

    def sales_columns(self, company_id: int = 1) -> list[SalesColumn]:
        rows = self.conn.execute(
            """
            SELECT id, company_id, field_key, label, sort_order, is_custom, counts_toward_net
            FROM sales_columns
            WHERE company_id = ?
            ORDER BY sort_order, id
            """,
            (company_id,),
        ).fetchall()
        return [
            SalesColumn(
                id=int(row["id"]),
                company_id=int(row["company_id"]),
                field_key=row["field_key"],
                label=row["label"],
                sort_order=int(row["sort_order"]),
                is_custom=bool(row["is_custom"]),
                counts_toward_net=bool(row["counts_toward_net"]),
            )
            for row in rows
        ]

    def add_sales_column(
        self,
        label: str,
        *,
        counts_toward_net: bool = True,
        company_id: int = 1,
    ) -> SalesColumn:
        clean = " ".join(label.strip().split()).upper()
        if not clean:
            raise ValueError("Column name cannot be blank")
        exists = self.conn.execute(
            "SELECT 1 FROM sales_columns WHERE company_id = ? AND upper(label) = upper(?)",
            (company_id, clean),
        ).fetchone()
        if exists is not None:
            raise ValueError("That sales column already exists")
        max_order = self.conn.execute(
            "SELECT COALESCE(MAX(sort_order), 0) AS m FROM sales_columns WHERE company_id = ?",
            (company_id,),
        ).fetchone()["m"]
        next_order = int(max_order) + 1
        temp_key = f"custom_{next_order}"
        cursor = self.conn.execute(
            """
            INSERT INTO sales_columns (company_id, field_key, label, sort_order, is_custom, counts_toward_net)
            VALUES (?, ?, ?, ?, 1, ?)
            """,
            (company_id, temp_key, clean, next_order, 1 if counts_toward_net else 0),
        )
        col_id = int(cursor.lastrowid)
        field_key = f"custom_{col_id}"
        self.conn.execute(
            "UPDATE sales_columns SET field_key = ? WHERE id = ?",
            (field_key, col_id),
        )
        self.conn.commit()
        return SalesColumn(
            id=col_id,
            company_id=company_id,
            field_key=field_key,
            label=clean,
            sort_order=next_order,
            is_custom=True,
            counts_toward_net=counts_toward_net,
        )

    def rename_sales_column(self, column_id: int, new_label: str) -> None:
        clean = " ".join(new_label.strip().split()).upper()
        if not clean:
            raise ValueError("Column name cannot be blank")
        row = self.conn.execute("SELECT company_id FROM sales_columns WHERE id = ?", (column_id,)).fetchone()
        if row is None:
            return
        exists = self.conn.execute(
            "SELECT 1 FROM sales_columns WHERE company_id = ? AND upper(label) = upper(?) AND id != ?",
            (row["company_id"], clean, column_id),
        ).fetchone()
        if exists is not None:
            raise ValueError("That sales column already exists")
        self.conn.execute("UPDATE sales_columns SET label = ? WHERE id = ?", (clean, column_id))
        self.conn.commit()

    def delete_sales_column(self, column_id: int) -> None:
        row = self.conn.execute("SELECT is_custom FROM sales_columns WHERE id = ?", (column_id,)).fetchone()
        if row is None:
            return
        self.conn.execute("DELETE FROM sales_custom_values WHERE column_id = ?", (column_id,))
        self.conn.execute("DELETE FROM sales_columns WHERE id = ?", (column_id,))
        self.conn.commit()

    def sales_custom_month(
        self, year: int, month: int, company_id: int = 1
    ) -> dict[tuple[int, int], int]:
        rows = self.conn.execute(
            """
            SELECT day, column_id, amount_paise
            FROM sales_custom_values
            WHERE company_id = ? AND year = ? AND month = ?
            """,
            (company_id, year, month),
        ).fetchall()
        return {(int(row["day"]), int(row["column_id"])): int(row["amount_paise"]) for row in rows}

    def set_sales_custom_value(
        self,
        year: int,
        month: int,
        day: int,
        column_id: int,
        paise: int | None,
        company_id: int = 1,
    ) -> None:
        if paise is None:
            self.conn.execute(
                """
                DELETE FROM sales_custom_values
                WHERE company_id = ? AND year = ? AND month = ? AND day = ? AND column_id = ?
                """,
                (company_id, year, month, day, column_id),
            )
        else:
            self.conn.execute(
                """
                INSERT INTO sales_custom_values (company_id, year, month, day, column_id, amount_paise)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(company_id, year, month, day, column_id)
                DO UPDATE SET amount_paise = excluded.amount_paise
                """,
                (company_id, year, month, day, column_id, paise),
            )
        self.conn.commit()

    # --- Categories / Payment Lines (Dashboard Points 4-11) ---

    def categories(self, ledger_id: str, company_id: int = 1) -> list[Category]:
        rows = self.conn.execute(
            """
            SELECT id, company_id, ledger_id, code, name, sort_order, is_custom
            FROM categories
            WHERE company_id = ? AND ledger_id = ?
            ORDER BY sort_order, id
            """,
            (company_id, ledger_id),
        )
        return [
            Category(
                id=int(row["id"]),
                ledger_id=row["ledger_id"],
                code=row["code"],
                name=row["name"],
                sort_order=int(row["sort_order"]),
                is_custom=bool(row["is_custom"]),
                company_id=int(row["company_id"]),
            )
            for row in rows
        ]

    def category_name_taken(
        self, ledger_id: str, name: str, company_id: int = 1, exclude_id: int | None = None
    ) -> bool:
        if exclude_id is None:
            row = self.conn.execute(
                """
                SELECT 1 FROM categories
                WHERE company_id = ? AND ledger_id = ? AND lower(name) = lower(?)
                """,
                (company_id, ledger_id, name.strip()),
            ).fetchone()
        else:
            row = self.conn.execute(
                """
                SELECT 1 FROM categories
                WHERE company_id = ? AND ledger_id = ? AND lower(name) = lower(?) AND id != ?
                """,
                (company_id, ledger_id, name.strip(), exclude_id),
            ).fetchone()
        return row is not None

    def add_category(self, ledger_id: str, name: str, company_id: int = 1) -> Category:
        clean = " ".join(name.strip().split())
        if not clean:
            raise ValueError("A line needs a description")
        if self.category_name_taken(ledger_id, clean, company_id=company_id):
            raise ValueError("That line is already on this page")
        current = self.conn.execute(
            "SELECT code FROM categories WHERE company_id = ? AND ledger_id = ?",
            (company_id, ledger_id),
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
            INSERT INTO categories (company_id, ledger_id, code, name, sort_order, is_custom)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            (company_id, ledger_id, code, clean.upper(), number),
        )
        self.conn.commit()
        return Category(
            id=int(cursor.lastrowid),
            ledger_id=ledger_id,
            code=code,
            name=clean.upper(),
            sort_order=number,
            is_custom=True,
            company_id=company_id,
        )

    def rename_category(self, category_id: int, new_name: str) -> Category:
        row = self.conn.execute(
            "SELECT id, company_id, ledger_id, code, sort_order, is_custom FROM categories WHERE id = ?",
            (category_id,),
        ).fetchone()
        if row is None:
            raise KeyError(category_id)
        clean = " ".join(new_name.strip().split())
        if not clean:
            raise ValueError("A line needs a description")
        if self.category_name_taken(
            row["ledger_id"], clean, company_id=int(row["company_id"]), exclude_id=category_id
        ):
            raise ValueError("That line is already on this page")
        upper_name = clean.upper()
        self.conn.execute("UPDATE categories SET name = ? WHERE id = ?", (upper_name, category_id))
        self.conn.commit()
        return Category(
            id=int(row["id"]),
            ledger_id=row["ledger_id"],
            code=row["code"],
            name=upper_name,
            sort_order=int(row["sort_order"]),
            is_custom=bool(row["is_custom"]),
            company_id=int(row["company_id"]),
        )

    def delete_category(self, category_id: int, *, allow_printed: bool = False) -> None:
        row = self.conn.execute(
            "SELECT is_custom FROM categories WHERE id = ?",
            (category_id,),
        ).fetchone()
        if row is None:
            return
        if row["is_custom"] == 0 and not allow_printed:
            raise ValueError("Printed lines stay on the page")
        self.conn.execute("DELETE FROM payments WHERE category_id = ?", (category_id,))
        self.conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        self.conn.commit()

    # --- Payments ---

    def payment_amounts(
        self, ledger_id: str, period_key: str, company_id: int = 1
    ) -> dict[int, int]:
        rows = self.conn.execute(
            """
            SELECT category_id, amount_paise
            FROM payments
            WHERE company_id = ? AND ledger_id = ? AND period_key = ?
            """,
            (company_id, ledger_id, period_key),
        )
        return {int(row["category_id"]): int(row["amount_paise"]) for row in rows}

    def set_payment(
        self,
        ledger_id: str,
        period_key: str,
        category_id: int,
        paise: int | None,
        company_id: int = 1,
    ) -> None:
        if paise is None:
            self.conn.execute(
                """
                DELETE FROM payments
                WHERE company_id = ? AND ledger_id = ? AND period_key = ? AND category_id = ?
                """,
                (company_id, ledger_id, period_key, category_id),
            )
        else:
            self.conn.execute(
                """
                INSERT INTO payments (company_id, ledger_id, period_key, category_id, amount_paise)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(company_id, ledger_id, period_key, category_id)
                DO UPDATE SET amount_paise = excluded.amount_paise
                """,
                (company_id, ledger_id, period_key, category_id, paise),
            )
        self.conn.commit()

    def payment_total(
        self, ledger_id: str, kind: str, year: int, month: int, company_id: int = 1
    ) -> tuple[int, bool]:
        """Return (paise, whether any amount has been saved)."""
        clause, value = period_match(kind, year, month)
        row = self.conn.execute(
            f"""
            SELECT COALESCE(SUM(amount_paise), 0) AS total, COUNT(*) AS n
            FROM payments
            WHERE company_id = ? AND ledger_id = ? AND {clause}
            """,
            (company_id, ledger_id, value),
        ).fetchone()
        return int(row["total"]), int(row["n"]) > 0

    def payment_year_total(
        self, ledger_id: str, kind: str, year: int, company_id: int = 1
    ) -> tuple[int, bool]:
        """Return (paise, whether any amount has been saved) across an entire year."""
        clause, value = year_match(kind, year)
        row = self.conn.execute(
            f"""
            SELECT COALESCE(SUM(amount_paise), 0) AS total, COUNT(*) AS n
            FROM payments
            WHERE company_id = ? AND ledger_id = ? AND {clause}
            """,
            (company_id, ledger_id, value),
        ).fetchone()
        return int(row["total"]), int(row["n"]) > 0

    def daily_expenses_by_day(
        self, year: int, month: int, company_id: int = 1
    ) -> dict[int, int]:
        """Return {day: total_daily_paise} from the Daily Payments ledger for that month."""
        prefix = f"{year}-{month:02d}-D"
        rows = self.conn.execute(
            """
            SELECT period_key, COALESCE(SUM(amount_paise), 0) AS total
            FROM payments
            WHERE company_id = ? AND ledger_id = 'daily' AND period_key LIKE ?
            GROUP BY period_key
            """,
            (company_id, f"{prefix}%"),
        ).fetchall()
        result: dict[int, int] = {}
        for row in rows:
            key = str(row["period_key"])
            if key.startswith(prefix):
                try:
                    day = int(key[len(prefix) :])
                except ValueError:
                    continue
                total = int(row["total"])
                if total != 0:
                    result[day] = total
        return result

    # --- Sales & Summary ---

    def sales_month(
        self, year: int, month: int, company_id: int = 1
    ) -> dict[int, dict[str, int | None]]:
        columns = ", ".join(SALES_FIELDS)
        rows = self.conn.execute(
            f"""
            SELECT day, {columns}
            FROM sales
            WHERE company_id = ? AND year = ? AND month = ?
            """,
            (company_id, year, month),
        )
        found: dict[int, dict[str, int | None]] = {}
        for row in rows:
            found[int(row["day"])] = {field: row[field] for field in SALES_FIELDS}
        return found

    def set_sales_field(
        self,
        year: int,
        month: int,
        day: int,
        field: str,
        paise: int | None,
        company_id: int = 1,
    ) -> None:
        if field not in SALES_FIELDS:
            raise ValueError(field)
        self.conn.execute(
            "INSERT OR IGNORE INTO sales (company_id, year, month, day) VALUES (?, ?, ?, ?)",
            (company_id, year, month, day),
        )
        self.conn.execute(
            f"UPDATE sales SET {field} = ? WHERE company_id = ? AND year = ? AND month = ? AND day = ?",
            (paise, company_id, year, month, day),
        )
        columns = " AND ".join(f"{name} IS NULL" for name in SALES_FIELDS)
        self.conn.execute(
            f"DELETE FROM sales WHERE company_id = ? AND year = ? AND month = ? AND day = ? AND {columns}",
            (company_id, year, month, day),
        )
        self.conn.commit()

    def sales_gross_total(self, year: int, month: int, company_id: int = 1) -> tuple[int, bool]:
        rows = self.sales_month(year, month, company_id=company_id)
        if not rows:
            return 0, False
        total = 0
        any_data = False
        for fields in rows.values():
            _gst, gross = gst_and_gross(fields["net_sale"])
            if gross is not None:
                total += gross
                any_data = True
            elif any(value is not None for value in fields.values()):
                any_data = True
        return total, any_data

    def sales_year_commission(self, year: int, company_id: int = 1) -> int:
        row = self.conn.execute(
            """
            SELECT COALESCE(SUM(delivery_commission), 0) AS total
            FROM sales
            WHERE company_id = ? AND year = ?
            """,
            (company_id, year),
        ).fetchone()
        return int(row["total"])

    def sales_month_commission(self, year: int, month: int, company_id: int = 1) -> int:
        row = self.conn.execute(
            """
            SELECT COALESCE(SUM(delivery_commission), 0) AS total
            FROM sales
            WHERE company_id = ? AND year = ? AND month = ?
            """,
            (company_id, year, month),
        ).fetchone()
        return int(row["total"])

    # --- Business Reports (Document 2 Pages 22-23) ---

    def business_report(
        self,
        mode: str,
        year: int,
        month: int = 1,
        company_id: int = 1,
    ) -> dict:
        """Build P&L rows (01..12 + custom ledgers) for MONTHLY or YEARLY mode."""
        ledgers = self.ledger_types(company_id)
        if mode == "monthly":
            gross_sale, _has_sales = self.sales_gross_total(year, month, company_id=company_id)
            commission = self.sales_month_commission(year, month, company_id=company_id)
        elif mode == "yearly":
            gross_sale = 0
            for m in range(1, 13):
                m_gross, _ = self.sales_gross_total(year, m, company_id=company_id)
                gross_sale += m_gross
            commission = self.sales_year_commission(year, company_id=company_id)
        else:
            raise ValueError(mode)

        rows: list[dict] = []
        total_expenses = 0
        max_num = 0
        for ledger in ledgers:
            max_num = max(max_num, ledger.number)
            if ledger.kind == "sales":
                rows.append(
                    {
                        "no": f"{ledger.number:02d}",
                        "name": ledger.name,
                        "expense": None,
                        "income": gross_sale,
                        "ledger_id": ledger.id,
                    }
                )
            else:
                if mode == "monthly":
                    amount, _ = self.payment_total(ledger.id, ledger.kind, year, month, company_id=company_id)
                else:
                    amount, _ = self.payment_year_total(ledger.id, ledger.kind, year, company_id=company_id)
                total_expenses += amount
                rows.append(
                    {
                        "no": f"{ledger.number:02d}",
                        "name": ledger.name,
                        "expense": amount,
                        "income": None,
                        "ledger_id": ledger.id,
                    }
                )

        # Row 12: COMMISSION (from Summary Report column M: Delivery Commission)
        comm_no = max(12, max_num + 1)
        total_expenses += commission
        rows.append(
            {
                "no": f"{comm_no:02d}",
                "name": "COMMISSION",
                "expense": commission,
                "income": None,
                "ledger_id": "__commission__",
            }
        )

        profit_loss = gross_sale - total_expenses
        return {
            "mode": mode,
            "year": year,
            "month": month,
            "rows": rows,
            "sales_total": gross_sale,
            "total_expenses": total_expenses,
            "profit_loss": profit_loss,
        }

    # --- Data Clear (Document 2 Page 2: Owner only in UI) ---

    def clear_data(
        self,
        scope: str,
        *,
        company_id: int = 1,
        year: int | None = None,
        month: int | None = None,
        ledger_id: str | None = None,
    ) -> int:
        """Delete transaction data within the requested scope. Returns affected rows."""
        deleted = 0
        if scope == "sales_month":
            if year is None or month is None:
                raise ValueError("Year and month are required")
            c1 = self.conn.execute(
                "DELETE FROM sales WHERE company_id = ? AND year = ? AND month = ?",
                (company_id, year, month),
            )
            c2 = self.conn.execute(
                "DELETE FROM sales_custom_values WHERE company_id = ? AND year = ? AND month = ?",
                (company_id, year, month),
            )
            deleted = c1.rowcount + c2.rowcount
        elif scope == "sales_year":
            if year is None:
                raise ValueError("Year is required")
            c1 = self.conn.execute(
                "DELETE FROM sales WHERE company_id = ? AND year = ?",
                (company_id, year),
            )
            c2 = self.conn.execute(
                "DELETE FROM sales_custom_values WHERE company_id = ? AND year = ?",
                (company_id, year),
            )
            deleted = c1.rowcount + c2.rowcount
        elif scope == "ledger_month":
            if year is None or month is None or ledger_id is None:
                raise ValueError("Ledger, year, and month are required")
            ledger = self.get_ledger_type(ledger_id, company_id)
            clause, value = period_match(ledger.kind, year, month)
            c1 = self.conn.execute(
                f"DELETE FROM payments WHERE company_id = ? AND ledger_id = ? AND {clause}",
                (company_id, ledger_id, value),
            )
            deleted = c1.rowcount
        elif scope == "ledger_all":
            if ledger_id is None:
                raise ValueError("Ledger is required")
            c1 = self.conn.execute(
                "DELETE FROM payments WHERE company_id = ? AND ledger_id = ?",
                (company_id, ledger_id),
            )
            deleted = c1.rowcount
        elif scope == "company_transactions":
            c1 = self.conn.execute("DELETE FROM sales WHERE company_id = ?", (company_id,))
            c2 = self.conn.execute("DELETE FROM sales_custom_values WHERE company_id = ?", (company_id,))
            c3 = self.conn.execute("DELETE FROM payments WHERE company_id = ?", (company_id,))
            deleted = c1.rowcount + c2.rowcount + c3.rowcount
        else:
            raise ValueError(f"Unknown clear scope: {scope}")
        self.conn.commit()
        return deleted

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
