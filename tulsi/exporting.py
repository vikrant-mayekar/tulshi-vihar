"""CSV exports that open in Excel. Amounts are plain numbers."""

from __future__ import annotations

import csv
import io

from tulsi.catalog import get_online_sheet
from tulsi.database import Database
from tulsi.money import format_plain, gst_and_gross
from tulsi.periods import days_in_month, format_date, period_key, weeks_in_month
from tulsi.summary_math import (
    DEDUCTION_LINK_MAP,
    GST_REPORT_COLUMNS,
    SUMMARY_COLUMNS,
    compute_summary_report,
)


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


def sales_csv(db: Database, year: int, month: int, company_id: int = 1) -> str:
    stored = db.sales_month(year, month, company_id=company_id)
    custom_cols = [c for c in db.sales_columns(company_id) if c.is_custom]
    custom_vals = db.sales_custom_month(year, month, company_id=company_id)

    header = ["NO", "DATE", *[label for _key, label in SALES_EXPORT], *[c.label for c in custom_cols]]
    table = [header]
    totals = {key: 0 for key, _label in SALES_EXPORT}
    custom_totals = {c.id: 0 for c in custom_cols}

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
        for col in custom_cols:
            amount = custom_vals.get((day, col.id))
            row.append(format_plain(amount))
            if amount is not None:
                custom_totals[col.id] += amount
        table.append(row)

    total_row = ["", "TOTAL"]
    for key, _label in SALES_EXPORT:
        total_row.append(format_plain(totals[key]))
    for col in custom_cols:
        total_row.append(format_plain(custom_totals[col.id]))
    table.append(total_row)
    return _write(table)


def _summary_columns_csv(
    db: Database,
    year: int,
    month: int,
    columns: tuple[tuple[str, str, str, bool], ...],
    *,
    company_id: int = 1,
    include_bottom: bool = False,
) -> str:
    data = compute_summary_report(db, year, month, company_id=company_id)
    header = ["NO", "A: DATE", *[label.replace("\n", " ") for _c, _k, label, _e in columns]]
    table = [header]
    for day in range(1, days_in_month(year, month) + 1):
        row_data = data.rows[day]
        row = [f"{day:02d}", format_date(year, month, day)]
        for _code, key, _label, _ed in columns:
            row.append(format_plain(row_data.get(key)))
        table.append(row)

    total_row = ["", "TOTAL"]
    ded_row = ["", "DEDUCTION"]
    bal_row = ["", "BALANCE"]
    for _code, key, _label, _ed in columns:
        total_row.append(format_plain(data.totals[key]))
        if key in DEDUCTION_LINK_MAP:
            ded_row.append(format_plain(data.deductions[key]))
        else:
            ded_row.append("NIL")
        bal_row.append(format_plain(data.balances[key]))

    table.append(total_row)
    table.append(ded_row)
    table.append(bal_row)
    if include_bottom:
        table.append(["", "BOTTOM AMOUNT", format_plain(data.bottom_amount)])
    return _write(table)


def summary_csv(db: Database, year: int, month: int, company_id: int = 1) -> str:
    return _summary_columns_csv(
        db, year, month, SUMMARY_COLUMNS, company_id=company_id, include_bottom=True
    )


def gst_report_csv(db: Database, year: int, month: int, company_id: int = 1) -> str:
    """Export GST Report Download (A to K) + (P to AB) with TOTAL, DEDUCTION, BALANCE."""
    return _summary_columns_csv(
        db, year, month, GST_REPORT_COLUMNS, company_id=company_id, include_bottom=False
    )


def online_sheet_csv(
    db: Database, sheet_id: str, year: int, month: int, company_id: int = 1
) -> str:
    sheet = get_online_sheet(sheet_id)
    stored = db.sales_month(year, month, company_id=company_id)
    header = ["NO", "DATE"]
    for ch in sheet.channels:
        header.extend([ch.label, "DEDUCTION", "BANK"])
    table = [header]
    totals = {ch.amount_key: 0 for ch in sheet.channels}
    ded_totals = {ch.deduction_key: 0 for ch in sheet.channels}
    bank_totals = {ch.amount_key: 0 for ch in sheet.channels}

    for day in range(1, days_in_month(year, month) + 1):
        fields = stored.get(day, {})
        row = [f"{day:02d}", format_date(year, month, day)]
        for ch in sheet.channels:
            amt = fields.get(ch.amount_key)
            ded = fields.get(ch.deduction_key)
            if amt is not None or ded is not None:
                bank: int | None = (amt or 0) - (ded or 0)
            else:
                bank = None
            row.extend([format_plain(amt), format_plain(ded), format_plain(bank)])
            if amt is not None:
                totals[ch.amount_key] += amt
            if ded is not None:
                ded_totals[ch.deduction_key] += ded
            if bank is not None:
                bank_totals[ch.amount_key] += bank
        table.append(row)

    total_row = ["", "TOTAL"]
    for ch in sheet.channels:
        total_row.extend(
            [
                format_plain(totals[ch.amount_key]),
                format_plain(ded_totals[ch.deduction_key]),
                format_plain(bank_totals[ch.amount_key]),
            ]
        )
    table.append(total_row)
    return _write(table)


def payments_csv(
    db: Database,
    ledger_id: str,
    kind: str,
    year: int,
    month: int,
    ledger_name: str,
    company_id: int = 1,
) -> str:
    """One row per description. Daily and weekly books get a column per page."""
    categories = db.categories(ledger_id, company_id=company_id)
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
        columns = [(period_key(kind, year, month), ledger_name)]

    amounts = {
        key: db.payment_amounts(ledger_id, key, company_id=company_id)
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


def business_report_csv(
    db: Database,
    mode: str,
    year: int,
    month: int = 1,
    company_id: int = 1,
) -> str:
    report = db.business_report(mode, year, month, company_id=company_id)
    table = [["NO", "LEDGER", "(₹)", "(₹)"]]
    for row in report["rows"]:
        table.append(
            [
                row["no"],
                row["name"],
                format_plain(row["inner"]),
                format_plain(row["outer"]),
            ]
        )
    table.append(["", "Total", "", format_plain(report["sales_total"])])
    table.append(["", "Total (-)", "", format_plain(report["total_expenses"])])
    table.append(["", "Final Amount", "", format_plain(report["final_amount"])])
    return _write(table)
