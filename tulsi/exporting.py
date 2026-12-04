"""CSV exports that open in Excel. Amounts are plain numbers."""

from __future__ import annotations

import csv
import io

from tulsi.database import Database
from tulsi.money import format_plain, gst_and_gross
from tulsi.periods import days_in_month, format_date, weeks_in_month


SALES_EXPORT = (
    ("net_sale", "NET SALE"),
    ("gst", "GST 5%"),
    ("gross_sale", "GROSS SALE"),
    ("zomato_dining", "ZOMATO DINING"),
    ("swiggy_dineout", "SWIGGY DINEOUT"),
    ("app_dining", "APP DINING"),
    ("zomato_delivery", "ZOMATO DELIVERY"),
    ("swiggy_delivery", "SWIGGY DELIVERY"),
    ("app_delivery", "APP DELIVERY"),
    ("paytm", "PAYTM"),
    ("cards", "CARD'S"),
    ("pluxee", "PLUXEE"),
    ("other", "OTHER"),
    ("party_bill", "PARTY BILL"),
)


def _write(rows: list[list[str]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerows(rows)
    return buffer.getvalue()


def sales_csv(db: Database, year: int, month: int) -> str:
    stored = db.sales_month(year, month)
    header = ["NO", "DATE", *[label for _key, label in SALES_EXPORT]]
    table = [header]
    totals = {key: 0 for key, _label in SALES_EXPORT}
    for day in range(1, days_in_month(year, month) + 1):
        fields = stored.get(day, {})
        net = fields.get("net_sale")
        gst, gross = gst_and_gross(net)
        values = {
            "net_sale": net,
            "gst": gst,
            "gross_sale": gross,
        }
        for key, _label in SALES_EXPORT:
            if key not in values:
                values[key] = fields.get(key)
        row = [f"{day:02d}", format_date(year, month, day)]
        for key, _label in SALES_EXPORT:
            amount = values[key]
            row.append(format_plain(amount))
            if amount is not None:
                totals[key] += amount
        table.append(row)
    total_row = ["", "TOTAL"]
    for key, _label in SALES_EXPORT:
        total_row.append(format_plain(totals[key]))
    table.append(total_row)
    return _write(table)


def payments_csv(
    db: Database,
    ledger_id: str,
    kind: str,
    year: int,
    month: int,
    ledger_name: str,
) -> str:
    """One row per description. Daily and weekly books get a column per page."""
    categories = db.categories(ledger_id)
    if kind == "daily":
        columns = [
            (f"{year}-{month:02d}-D{day:02d}", format_date(year, month, day))
            for day in range(1, days_in_month(year, month) + 1)
        ]
    elif kind == "weekly":
        columns = []
        for number, start, end in weeks_in_month(year, month):
            key = f"{year}-{month:02d}-W{number:02d}"
            label = f"WEEK {number} ({format_date(year, month, start)} TO {format_date(year, month, end)})"
            columns.append((key, label))
    else:
        from tulsi.periods import period_key

        columns = [(period_key(kind, year, month), ledger_name)]

    amounts = {
        key: db.payment_amounts(ledger_id, key)
        for key, _label in columns
    }
    header = ["NO", "DESCRIPTION", *[label for _key, label in columns], "TOTAL"]
    table = [header]
    column_totals = {key: 0 for key, _label in columns}
    grand = 0
    for category in categories:
        row_total = 0
        row = [category.code, category.name]
        any_value = False
        for key, _label in columns:
            amount = amounts[key].get(category.id)
            row.append(format_plain(amount))
            if amount is not None:
                row_total += amount
                column_totals[key] += amount
                any_value = True
        row.append(format_plain(row_total if any_value else None))
        grand += row_total
        table.append(row)
    footer = ["", "TOTAL"]
    for key, _label in columns:
        footer.append(format_plain(column_totals[key]))
    footer.append(format_plain(grand))
    table.append(footer)
    return _write(table)
