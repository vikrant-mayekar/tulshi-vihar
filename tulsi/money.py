"""Rupee amounts stored as paise, and the sales GST calculation."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

GST_PERCENT = 5
# A restaurant day will not honestly exceed this. It catches a stuck key.
MAX_RUPEES = Decimal("100000000")
_HUNDRED = Decimal("100")
_ONE_PAISA = Decimal("0.01")


class AmountError(ValueError):
    """The typed text is not a rupee amount."""


def paise_percent(paise: int, percent: int = GST_PERCENT) -> int:
    """percent of a paise amount, rounded half up to the nearest paisa."""
    rupees = Decimal(paise) / _HUNDRED
    share = (rupees * Decimal(percent) / _HUNDRED).quantize(_ONE_PAISA, rounding=ROUND_HALF_UP)
    return int((share * _HUNDRED).to_integral_value(rounding=ROUND_HALF_UP))


def gst_and_gross(net_paise: int | None) -> tuple[int | None, int | None]:
    """GST at the sales-sheet rate, then gross = net + GST."""
    if net_paise is None:
        return None, None
    gst = paise_percent(net_paise, GST_PERCENT)
    return gst, net_paise + gst


def parse_rupees(text: str) -> int | None:
    """Parse a typed amount to paise. Blank is None. Raises AmountError."""
    raw = text.strip().replace("₹", "").replace(",", "").replace(" ", "")
    if raw == "":
        return None
    negative = raw.startswith("-")
    if negative:
        raw = raw[1:]
    if raw in {"", ".", "-"}:
        raise AmountError(text)
    try:
        value = Decimal(raw)
    except Exception as exc:
        raise AmountError(text) from exc
    if value.copy_abs() > MAX_RUPEES:
        raise AmountError(text)
    quantized = value.quantize(_ONE_PAISA, rounding=ROUND_HALF_UP)
    paise = int((quantized * _HUNDRED).to_integral_value(rounding=ROUND_HALF_UP))
    return -paise if negative else paise


def _indian_group(rupees: int) -> str:
    text = str(rupees)
    if len(text) <= 3:
        return text
    head, tail = text[:-3], text[-3:]
    parts: list[str] = []
    while head:
        parts.append(head[-2:])
        head = head[:-2]
    return ",".join(reversed(parts)) + "," + tail


def format_rupees(paise: int | None, *, symbol: bool = False) -> str:
    """Screen format, with Indian digit grouping. Blank stays blank."""
    if paise is None:
        return ""
    sign = "-" if paise < 0 else ""
    rupees, paisa = divmod(abs(paise), 100)
    body = f"{_indian_group(rupees)}.{paisa:02d}"
    if symbol:
        return f"{sign}₹ {body}" if sign else f"₹ {body}"
    return f"{sign}{body}"


def format_plain(paise: int | None) -> str:
    """CSV / Excel number, no grouping, so a spreadsheet can add the column."""
    if paise is None:
        return ""
    sign = "-" if paise < 0 else ""
    rupees, paisa = divmod(abs(paise), 100)
    return f"{sign}{rupees}.{paisa:02d}"
