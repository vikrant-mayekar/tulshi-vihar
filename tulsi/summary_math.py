"""Summary Report (1) and Online Sheets (2), (3), (4) calculations."""

from __future__ import annotations

from dataclasses import dataclass

from tulsi.database import Database
from tulsi.money import GST_PERCENT, gst_and_gross
from tulsi.periods import days_in_month


# (code, field_key, header_label, editable)
SUMMARY_COLUMNS: tuple[tuple[str, str, str, bool], ...] = (
    ("B", "ac", "B\nAC", True),
    ("C", "non_ac", "C\nNON AC", True),
    ("D", "take_away", "D\nTAKE AWAY", True),
    ("E", "home_delivery", "E\nHOME DEL.", True),
    ("F", "pick_up", "F\nPICK UP", True),
    ("G", "rest_app", "G\nREST APP", True),
    ("H", "party_bill", "H\nPARTY BILL", True),
    ("I", "net_sale", "I\nNET SALE", False),
    ("J", "gst", f"J\nGST {GST_PERCENT}%", False),
    ("K", "gross_sale", "K\nGROSS SALE", False),
    ("L", "bill_cancel", "L\nBILL CANCEL", True),
    ("M", "delivery_commission", "M\nDEL. COMM.", True),
    ("N", "daily_expenses", "N\nDAILY EXP.", False),
    ("O", "balance_o", "O\nBALANCE", False),
    ("P", "paytm", "P\nPAYTM", True),
    ("Q", "cards", "Q\nCREDIT CARD", True),
    ("R", "pluxee", "R\nPLUXEE", True),
    ("S", "other", "S\nOTHER APP", True),
    ("T", "swiggy_dineout", "T\nSWIGGY DINE", True),
    ("U", "zomato_dining", "U\nZOMATO DINE", True),
    ("V", "app_dining", "V\nRESTO APP", True),
    ("W", "other_dining", "W\nOTHER APP", True),
    ("X", "balance_x", "X\nBALANCE", False),
    ("Y", "swiggy_delivery", "Y\nSWIGGY DEL.", True),
    ("Z", "zomato_delivery", "Z\nZOMATO DEL.", True),
    ("AA", "app_delivery", "AA\nRESTO APP", True),
    ("AB", "other_delivery", "AB\nOTHER APP", True),
)

# GST Report Download (A to K) + (P to AB), excluding internal L..O and X balance columns.
GST_REPORT_COLUMNS: tuple[tuple[str, str, str, bool], ...] = tuple(
    col for col in SUMMARY_COLUMNS if col[0] not in {"L", "M", "N", "O", "X"}
)

DIGITAL_DEDUCTION_KEYS: tuple[str, ...] = (
    "paytm_deduction",
    "cards_deduction",
    "pluxee_deduction",
    "other_deduction",
)
DINE_IN_DEDUCTION_KEYS: tuple[str, ...] = (
    "swiggy_dineout_deduction",
    "zomato_dining_deduction",
    "app_dining_deduction",
    "other_dining_deduction",
)
DELIVERY_DEDUCTION_KEYS: tuple[str, ...] = (
    "swiggy_delivery_deduction",
    "zomato_delivery_deduction",
    "app_delivery_deduction",
    "other_delivery_deduction",
)
DELIVERY_SALE_KEYS: tuple[str, ...] = (
    "swiggy_delivery",
    "zomato_delivery",
    "app_delivery",
    "other_delivery",
)

DEDUCTION_LINK_MAP: dict[str, str] = {
    "paytm": "paytm_deduction",
    "cards": "cards_deduction",
    "pluxee": "pluxee_deduction",
    "other": "other_deduction",
    "swiggy_dineout": "swiggy_dineout_deduction",
    "zomato_dining": "zomato_dining_deduction",
    "app_dining": "app_dining_deduction",
    "other_dining": "other_dining_deduction",
    "swiggy_delivery": "swiggy_delivery_deduction",
    "zomato_delivery": "zomato_delivery_deduction",
    "app_delivery": "app_delivery_deduction",
    "other_delivery": "other_delivery_deduction",
}

BREAKDOWN_KEYS = ("ac", "non_ac", "take_away", "home_delivery", "pick_up", "rest_app")


@dataclass(frozen=True)
class SummaryReportData:
    rows: dict[int, dict[str, int | None]]
    totals: dict[str, int]
    deductions: dict[str, int]
    balances: dict[str, int]
    bottom_amount: int
    o_balance: int
    delivery_bank_total: int
    digital_dine_bank_total: int


def compute_day_summary(
    fields: dict[str, int | None],
    daily_expense: int | None,
    custom_net_paise: int = 0,
    *,
    has_custom_net: bool = False,
) -> dict[str, int | None]:
    """Compute one day's Summary Report columns (B..AB) using the Page 5 formulas."""
    values: dict[str, int | None] = {}
    for _code, key, _label, editable in SUMMARY_COLUMNS:
        if editable:
            values[key] = fields.get(key)

    has_breakdown = has_custom_net or any(fields.get(k) is not None for k in BREAKDOWN_KEYS)
    if has_breakdown:
        net = sum((fields.get(k) or 0) for k in (*BREAKDOWN_KEYS, "party_bill")) + custom_net_paise
    else:
        net = fields.get("net_sale")

    gst, gross = gst_and_gross(net)
    values["net_sale"] = net
    values["gst"] = gst
    values["gross_sale"] = gross
    values["daily_expenses"] = daily_expense

    l_val = fields.get("bill_cancel")
    m_val = fields.get("delivery_commission")
    if any(v is not None for v in (gross, l_val, m_val, daily_expense)):
        o_val: int | None = (gross or 0) - (l_val or 0) - (m_val or 0) - (daily_expense or 0)
    else:
        o_val = None
    values["balance_o"] = o_val

    pw_keys = ("paytm", "cards", "pluxee", "other", "swiggy_dineout", "zomato_dining", "app_dining", "other_dining")
    if o_val is not None or any(fields.get(k) is not None for k in pw_keys):
        pw_sum = sum((fields.get(k) or 0) for k in pw_keys)
        x_val: int | None = (o_val or 0) - pw_sum
    else:
        x_val = None
    values["balance_x"] = x_val
    return values


def compute_summary_report(
    db: Database, year: int, month: int, company_id: int = 1
) -> SummaryReportData:
    """Compute the full month's Summary Report (1) including TOTAL, DEDUCTION, BALANCE, BOTTOM AMOUNT."""
    stored = db.sales_month(year, month, company_id=company_id)
    daily_expenses = db.daily_expenses_by_day(year, month, company_id=company_id)
    cols = db.sales_columns(company_id=company_id)
    custom_net_ids = {c.id for c in cols if c.is_custom and c.counts_toward_net}
    custom_vals = db.sales_custom_month(year, month, company_id=company_id)

    rows: dict[int, dict[str, int | None]] = {}
    totals = {key: 0 for _code, key, _label, _ed in SUMMARY_COLUMNS}
    deductions = {key: 0 for _code, key, _label, _ed in SUMMARY_COLUMNS}

    for day in range(1, days_in_month(year, month) + 1):
        fields = stored.get(day, {})
        c_net = 0
        has_c_net = False
        for col_id in custom_net_ids:
            if (day, col_id) in custom_vals:
                c_net += custom_vals[(day, col_id)]
                has_c_net = True
        row = compute_day_summary(
            fields,
            daily_expenses.get(day),
            custom_net_paise=c_net,
            has_custom_net=has_c_net,
        )
        rows[day] = row
        for _code, key, _label, _ed in SUMMARY_COLUMNS:
            val = row.get(key)
            if val is not None:
                totals[key] += val
            ded_field = DEDUCTION_LINK_MAP.get(key)
            if ded_field is not None:
                ded_val = fields.get(ded_field)
                if ded_val is not None:
                    deductions[key] += ded_val

    balances = {
        key: totals[key] - deductions[key]
        for _code, key, _label, _ed in SUMMARY_COLUMNS
    }

    o_bal = balances["balance_o"]
    delivery_bank = (
        balances["swiggy_delivery"]
        + balances["zomato_delivery"]
        + balances["app_delivery"]
        + balances["other_delivery"]
    )
    digital_dine_bank = (
        balances["paytm"]
        + balances["cards"]
        + balances["pluxee"]
        + balances["other"]
        + balances["swiggy_dineout"]
        + balances["zomato_dining"]
        + balances["app_dining"]
        + balances["other_dining"]
    )
    bottom_amount = (o_bal + delivery_bank) - digital_dine_bank

    return SummaryReportData(
        rows=rows,
        totals=totals,
        deductions=deductions,
        balances=balances,
        bottom_amount=bottom_amount,
        o_balance=o_bal,
        delivery_bank_total=delivery_bank,
        digital_dine_bank_total=digital_dine_bank,
    )
