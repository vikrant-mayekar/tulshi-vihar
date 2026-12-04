"""Ledger index, companies, sales/summary columns, and printed line items.

Names follow the handwritten sheets. A few spellings that were clearly the
same word (plumber, bills, assessment) are written in the ordinary way. Number 06
is missing on the weekly page, and number 36 on the daily page is the note
"6.NO", not a payment line, so those numbers are skipped on purpose.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Ledger:
    id: str
    number: int
    name: str
    kind: str


LEDGERS: tuple[Ledger, ...] = (
    Ledger("sales", 1, "SALES", "sales"),
    Ledger("daily", 2, "DAILY PAYMENTS", "daily"),
    Ledger("weekly", 3, "WEEKLY PAYMENTS", "weekly"),
    Ledger("monthly", 4, "MONTHLY PAYMENTS", "monthly"),
    Ledger("quarterly", 5, "QUARTERLY PAYMENTS", "quarterly"),
    Ledger("half_yearly", 6, "HALF YEARLY PAYMENTS", "half_yearly"),
    Ledger("yearly", 7, "YEARLY PAYMENTS", "yearly"),
    Ledger("mcgm", 8, "MCGM | BMC PAYMENTS", "monthly"),
    Ledger("taxes", 9, "TAXES", "monthly"),
    Ledger("advances", 10, "ADVANCES", "monthly"),
    Ledger("donation", 11, "DONATION", "monthly"),
)

DEFAULT_COMPANIES: tuple[str, ...] = (
    "TULSI VIHAR",
    "GRAND ROYAL KITCHEN",
    "TULSI CAFE",
    "GRAND SPICY",
    "TULSI DINE INN",
)

# Default editable columns shown on the Sales Data sheet & Dashboard Point 3.
# (field_key, label, counts_toward_net)
DEFAULT_SALES_COLUMNS: tuple[tuple[str, str, bool], ...] = (
    ("ac", "A/C", True),
    ("non_ac", "NON A/C", True),
    ("take_away", "TAKE AWAY", True),
    ("home_delivery", "HOME DELIVERY", True),
    ("pick_up", "PICK UP", True),
    ("rest_app", "REST APP", True),
    ("party_bill", "PARTY BILL", True),
    ("zomato_dining", "ZOMATO DINING", False),
    ("swiggy_dineout", "SWIGGY DINEOUT", False),
    ("app_dining", "APP DINING", False),
    ("zomato_delivery", "ZOMATO DELIVERY", False),
    ("swiggy_delivery", "SWIGGY DELIVERY", False),
    ("app_delivery", "APP DELIVERY", False),
    ("paytm", "PAYTM", False),
    ("cards", "CARD'S", False),
    ("pluxee", "PLUXEE", False),
    ("other", "OTHER", False),
)


@dataclass(frozen=True)
class OnlineChannel:
    amount_key: str
    deduction_key: str
    label: str
    summary_code: str


@dataclass(frozen=True)
class OnlineSheet:
    id: str
    number: int
    title: str
    channels: tuple[OnlineChannel, ...]


ONLINE_SHEETS: tuple[OnlineSheet, ...] = (
    OnlineSheet(
        id="digital",
        number=2,
        title="(2) ONLINE - DIGITAL - PAYMENT (2)",
        channels=(
            OnlineChannel("paytm", "paytm_deduction", "PAYTM", "P"),
            OnlineChannel("cards", "cards_deduction", "CREDIT CARD", "Q"),
            OnlineChannel("pluxee", "pluxee_deduction", "PLUXEE", "R"),
            OnlineChannel("other", "other_deduction", "OTHER APP", "S"),
        ),
    ),
    OnlineSheet(
        id="dine_in",
        number=3,
        title="(3) ONLINE DINE IN BUSINESS (3)",
        channels=(
            OnlineChannel("swiggy_dineout", "swiggy_dineout_deduction", "SWIGGY DINE-OUT", "T"),
            OnlineChannel("zomato_dining", "zomato_dining_deduction", "ZOMATO DINE-IN", "U"),
            OnlineChannel("app_dining", "app_dining_deduction", "RESTO APP", "V"),
            OnlineChannel("other_dining", "other_dining_deduction", "OTHER APP", "W"),
        ),
    ),
    OnlineSheet(
        id="delivery",
        number=4,
        title="(4) ONLINE DELIVERY BUSINESS (4)",
        channels=(
            OnlineChannel("swiggy_delivery", "swiggy_delivery_deduction", "SWIGGY DELIVERY", "Y"),
            OnlineChannel("zomato_delivery", "zomato_delivery_deduction", "ZOMATO DELIVERY", "Z"),
            OnlineChannel("app_delivery", "app_delivery_deduction", "RESTO APP", "AA"),
            OnlineChannel("other_delivery", "other_delivery_deduction", "OTHER APP", "AB"),
        ),
    ),
)


def get_online_sheet(sheet_id: str) -> OnlineSheet:
    for sheet in ONLINE_SHEETS:
        if sheet.id == sheet_id:
            return sheet
    raise KeyError(sheet_id)


def get_ledger(ledger_id: str) -> Ledger:
    for ledger in LEDGERS:
        if ledger.id == ledger_id:
            return ledger
    raise KeyError(ledger_id)


def _lines(items: list[tuple[int, str]]) -> tuple[tuple[int, str, str], ...]:
    """(sort order, code, name). The code keeps the number written in the book."""
    return tuple((number, f"{number:02d}", name) for number, name in items)


DAILY_LINES = _lines(
    [
        (1, "TEMPLE"),
        (2, "BREAD"),
        (3, "HAR | FLOWER"),
        (4, "GULAB JAMUN"),
        (5, "GREEN PEAS"),
        (6, "ICE CREAM BILL"),
        (7, "MILK / CURD"),
        (8, "MILK"),
        (9, "CURD"),
        (10, "VEGETABLE BILL"),
        (11, "VEGETABLE MILL"),
        (12, "BUTTER / CHEESE"),
        (13, "GARLIC"),
        (14, "BANANA"),
        (15, "KITCHEN (O.T)"),
        (16, "COMMISSION"),
        (17, "PANEER"),
        (18, "BILL MISTAKE"),
        (19, "BILL CANCELLATION (ORDER)"),
        (20, "PETROL"),
        (21, "PAVWALA"),
        (22, "BILL DISCOUNT"),
        (23, "AGAR BATHI"),
        (24, "PAPAD BILL"),
        (25, "HARDWARE BILL"),
        (26, "ELECTRICIAN LABOUR"),
        (27, "PLUMBER LABOUR"),
        (28, "WELDING WORK"),
        (29, "KULFI"),
        (30, "NOODLES | ROLL"),
        (31, "FRUITS BILL"),
        (32, "STATIONERY BILL"),
        (33, "SEV | FARSAN"),
        (34, "GAS BILL"),
        (35, "DONATION"),
        (37, "A/C SERVICE / REPAIR"),
        (38, "COMPUTER ROLL"),
        (39, "ICEWALA"),
        (40, "PICKLE BILL"),
        (41, "ONION BILL"),
        (42, "POTATO BILL"),
        (43, "AIR FRESHNER"),
        (44, "COKE | THUMS UP BILL"),
        (45, "BISLERI WATER BILL"),
        (46, "MINERAL WATER BILL"),
        (47, "MANGO | SEETAFAL"),
        (48, "LEAVE ENCASHMENT"),
        (49, "CHAKU DHAR (KNIFE SHARP)"),
        (50, "HAND WASH (LIQUID)"),
        (51, "PHENYL (LIQUID)"),
        (52, "BIKE INSURANCE"),
        (53, "BIKE PUC"),
        (54, "BIKE SERVICE"),
        (55, "SALT BILL"),
        (56, "PLASTIC CONTAINER"),
        (57, "SINGDANA (PEANUTS)"),
        (58, "PIZZA BREAD"),
        (59, "CARPENTER LABOUR"),
        (60, "MOUTH FRESHNER (MUKHWAS)"),
        (61, "DELIVERY BOY COMMISSION"),
    ]
)

WEEKLY_LINES = _lines(
    [
        (1, "LEAVE ENCASHMENT"),
        (2, "STAFF (O.T)"),
        (3, "CHAPATI BILL"),
        (4, "PANEER BILL"),
        (5, "BHAKRI BILL"),
        (7, "SAUCE BILL"),
    ]
)

MONTHLY_LINES = _lines(
    [
        (1, "RENT"),
        (2, "BANK EMI"),
        (3, "VASHI MARKET"),
        (4, "EPFO | ESIC"),
        (5, "GST (TAX)"),
        (6, "WAGES"),
        (7, "GAS BILL (MGL)"),
        (8, "ELECTRICITY BILL"),
        (9, "MOBILE POST PAID BILL'S"),
        (10, "MOBILE PREPAID BILL'S"),
        (11, "WI-FI BILL"),
        (12, "STAFF ROOM RENT"),
    ]
)

QUARTERLY_LINES = _lines(
    [
        (1, "MCGM | BMC (WATER BILLS)"),
        (2, "MCGM (STAFF ROOM WATER BILL)"),
        (3, "ADVANCE TAX"),
        (4, "TDS (TAX)"),
        (5, "SOCIETY MAINTENANCE BILL"),
    ]
)

HALF_YEARLY_LINES = _lines(
    [
        (1, "FIRE 'A' FORM RENEWAL"),
        (2, "FIRE 'B' FORM RENEWAL"),
        (3, "TDS PAYMENT"),
        (4, "LICENSE RENEWAL"),
    ]
)

YEARLY_LINES = _lines(
    [
        (1, "MCGM LICENSE RENEWAL"),
        (2, "ASSESSMENT TAX"),
        (3, "FOOD LICENSE RENEWAL"),
        (4, "BOARD LICENSE RENEWAL"),
        (5, "DONATION"),
    ]
)

MCGM_LINES = _lines(
    [
        (1, "WATER BILL (1)"),
        (2, "WATER BILL (2)"),
        (3, "HEALTH LICENSE (RENEWAL)"),
        (4, "PROFESSIONAL FEE"),
        (5, "FOOD LICENSE RENEWAL"),
        (6, "FIRE LICENSE RENEWAL"),
    ]
)

TAXES_LINES = _lines(
    [
        (1, "INCOME TAX"),
        (2, "ADVANCE TAX"),
        (3, "TDS"),
        (4, "PROFESSIONAL TAX"),
        (5, "GST (PAYMENT)"),
    ]
)

ADVANCES_LINES = _lines(
    [
        (1, "KIRAN"),
        (2, "SANTOSH"),
        (3, "RAM"),
        (4, "MANOJE"),
        (5, "KISHOR"),
        (6, "MAHESH"),
        (7, "ASHISH"),
    ]
)

DONATION_LINES = _lines(
    [
        (1, "GANAPATI"),
        (2, "NAVARATRI"),
        (3, "HOLI"),
        (4, "BILLAVA SANGHA"),
        (5, "KANNADA SANGHA"),
        (6, "DEEPAWALI"),
    ]
)

SEED_LINES: dict[str, tuple[tuple[int, str, str], ...]] = {
    "daily": DAILY_LINES,
    "weekly": WEEKLY_LINES,
    "monthly": MONTHLY_LINES,
    "quarterly": QUARTERLY_LINES,
    "half_yearly": HALF_YEARLY_LINES,
    "yearly": YEARLY_LINES,
    "mcgm": MCGM_LINES,
    "taxes": TAXES_LINES,
    "advances": ADVANCES_LINES,
    "donation": DONATION_LINES,
}
