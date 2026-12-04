"""Ledger math, saved books, and the on-screen sheets."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tulsi.catalog import LEDGERS, SEED_LINES
from tulsi.database import Database
from tulsi.exporting import payments_csv, sales_csv
from tulsi.money import AmountError, format_plain, format_rupees, gst_and_gross, parse_rupees
from tulsi.periods import add_months, days_in_month, period_key, period_match, weeks_in_month


class MoneyTests(unittest.TestCase):
    def test_sample_sale_from_the_sheet(self) -> None:
        net = parse_rupees("1000")
        self.assertEqual(net, 100_000)
        gst, gross = gst_and_gross(net)
        self.assertEqual(gst, 5_000)
        self.assertEqual(gross, 105_000)
        self.assertEqual(format_rupees(gross), "1,050.00")
        self.assertEqual(format_plain(gross), "1050.00")

    def test_indian_grouping(self) -> None:
        self.assertEqual(format_rupees(10_000_000), "1,00,000.00")
        self.assertEqual(format_rupees(0), "0.00")
        self.assertEqual(format_rupees(None), "")
        self.assertEqual(format_rupees(-2500, symbol=True), "-₹ 25.00")

    def test_parse(self) -> None:
        self.assertIsNone(parse_rupees("  "))
        self.assertEqual(parse_rupees("1,050.50"), 105_050)
        self.assertEqual(parse_rupees("₹ 80.5"), 8_050)
        self.assertEqual(parse_rupees("-20"), -2_000)
        with self.assertRaises(AmountError):
            parse_rupees("abc")


class PeriodTests(unittest.TestCase):
    def test_weeks_follow_the_seven_day_pages(self) -> None:
        self.assertEqual(weeks_in_month(2026, 1), [(1, 1, 7), (2, 8, 14), (3, 15, 21), (4, 22, 28), (5, 29, 31)])
        self.assertEqual(weeks_in_month(2026, 2)[-1], (4, 22, 28))
        self.assertEqual(days_in_month(2026, 2), 28)

    def test_month_math(self) -> None:
        self.assertEqual(add_months(2026, 1, -1), (2025, 12))
        self.assertEqual(add_months(2026, 12, 1), (2027, 1))

    def test_daily_and_weekly_keys_do_not_collide(self) -> None:
        daily = period_key("daily", 2026, 1, day=1)
        weekly = period_key("weekly", 2026, 1, week=1)
        clause, value = period_match("daily", 2026, 1)
        self.assertTrue(_like(daily, value))
        self.assertFalse(_like(weekly, value))
        self.assertIn("LIKE", clause)


class DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.dir.name) / "books.db")

    def tearDown(self) -> None:
        self.db.close()
        self.dir.cleanup()

    def test_printed_lines_match_the_pages(self) -> None:
        self.assertEqual([ledger.number for ledger in LEDGERS], list(range(1, 12)))
        daily = self.db.categories("daily")
        weekly = self.db.categories("weekly")
        monthly = self.db.categories("monthly")
        quarterly = self.db.categories("quarterly")
        self.assertEqual(len(daily), len(SEED_LINES["daily"]))
        self.assertEqual(len(daily), 60)
        names = {item.code: item.name for item in daily}
        self.assertEqual(names["34"], "GAS BILL")
        self.assertEqual(names["35"], "DONATION")
        self.assertEqual(names["37"], "A/C SERVICE / REPAIR")
        self.assertNotIn("36", names)
        self.assertEqual(names["11"], "VEGETABLE MILL")
        self.assertEqual(names["61"], "DELIVERY BOY COMMISSION")
        weekly_codes = [item.code for item in weekly]
        self.assertEqual(weekly_codes, ["01", "02", "03", "04", "05", "07"])
        self.assertEqual(weekly[-1].name, "SAUCE BILL")
        self.assertEqual(len(monthly), 12)
        self.assertEqual(monthly[6].name, "GAS BILL (MGL)")
        self.assertEqual(quarterly[0].name, "MCGM | BMC (WATER BILLS)")
        self.assertEqual(self.db.categories("taxes"), [])
        self.assertEqual(self.db.categories("donation"), [])

    def test_sales_and_payments_stay_on_their_own_pages(self) -> None:
        self.db.set_sales_field(2026, 1, 1, "net_sale", 100_000)
        self.db.set_sales_field(2026, 1, 1, "zomato_dining", 10_000)
        gross, has_sales = self.db.sales_gross_total(2026, 1)
        self.assertTrue(has_sales)
        self.assertEqual(gross, 105_000)
        self.assertEqual(self.db.sales_gross_total(2026, 2), (0, False))

        temple = self.db.categories("daily")[0]
        self.db.set_payment("daily", period_key("daily", 2026, 1, day=1), temple.id, 8_050)
        self.db.set_payment("weekly", period_key("weekly", 2026, 1, week=1), self.db.categories("weekly")[0].id, 500)
        daily_total, has_daily = self.db.payment_total("daily", "daily", 2026, 1)
        self.assertEqual(daily_total, 8_050)
        self.assertTrue(has_daily)
        self.assertEqual(self.db.payment_total("daily", "daily", 2026, 2)[0], 0)
        self.assertEqual(self.db.payment_total("weekly", "weekly", 2026, 1)[0], 500)

        self.db.set_sales_field(2026, 1, 1, "net_sale", None)
        self.db.set_sales_field(2026, 1, 1, "zomato_dining", None)
        self.assertEqual(self.db.sales_month(2026, 1), {})

    def test_added_line_is_kept_and_a_printed_line_is_not_removed(self) -> None:
        added = self.db.add_category("daily", "extra snack")
        self.assertEqual(added.code, "62")
        self.assertEqual(added.name, "EXTRA SNACK")
        self.assertTrue(added.is_custom)
        with self.assertRaises(ValueError):
            self.db.add_category("daily", "Temple")
        self.db.delete_category(added.id)
        self.assertFalse(any(item.name == "EXTRA SNACK" for item in self.db.categories("daily")))
        printed = self.db.categories("daily")[0]
        with self.assertRaises(ValueError):
            self.db.delete_category(printed.id)

    def test_csv_and_backup(self) -> None:
        self.db.set_sales_field(2026, 1, 1, "net_sale", 100_000)
        text = sales_csv(self.db, 2026, 1)
        self.assertIn("NET SALE", text)
        self.assertIn("PARTY BILL", text)
        self.assertIn("1050.00", text)
        self.assertIn("01-JAN-2026", text)
        temple = next(item for item in self.db.categories("daily") if item.name == "TEMPLE")
        self.db.set_payment("daily", period_key("daily", 2026, 1, day=2), temple.id, 2_500)
        exported = payments_csv(self.db, "daily", "daily", 2026, 1, "DAILY PAYMENTS")
        self.assertIn("TEMPLE", exported)
        self.assertIn("02-JAN-2026", exported)
        self.assertIn("25.00", exported)

        dest = Path(self.dir.name) / "backup.db"
        self.db.backup_to(dest)
        copy = Database(dest)
        try:
            self.assertEqual(copy.sales_gross_total(2026, 1)[0], 105_000)
        finally:
            copy.close()


def _like(value: str, pattern: str) -> bool:
    if not pattern.endswith("%"):
        return value == pattern
    return value.startswith(pattern[:-1])


class ScreenTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            import tkinter as tk

            probe = tk.Tk()
            probe.withdraw()
            probe.update()
            probe.destroy()
        except Exception as exc:
            self.skipTest(f"no display: {exc}")
        self.dir = tempfile.TemporaryDirectory()
        from tulsi.app import TulsiApp

        self.app = TulsiApp(Path(self.dir.name) / "screen.db")
        self.app.withdraw()
        self.app.update()

    def tearDown(self) -> None:
        if hasattr(self, "app"):
            try:
                self.app.db.close()
            except Exception:
                pass
            try:
                self.app.destroy()
            except Exception:
                pass
        if hasattr(self, "dir"):
            self.dir.cleanup()

    def test_sales_sheet_calculates_the_sample_row(self) -> None:
        self.app.year = 2026
        self.app.month = 1
        self.app.open_ledger("sales")
        self.app.update()
        entry = self.app.view.entries[(1, "net_sale")]
        entry.delete(0, "end")
        entry.insert(0, "1000")
        self.assertTrue(entry.commit())
        self.assertEqual(self.app.view.gst_labels[1].cget("text"), "50.00")
        self.assertEqual(self.app.view.gross_labels[1].cget("text"), "1,050.00")
        self.assertEqual(self.app.view.total_labels["net_sale"].cget("text"), "1,000.00")
        self.assertEqual(self.app.view.total_labels["gross_sale"].cget("text"), "1,050.00")
        self.assertEqual(self.app.db.sales_month(2026, 1)[1]["net_sale"], 100_000)
        entry.delete(0, "end")
        entry.insert(0, "nope")
        self.assertFalse(self.app.view.commit_edits())
        entry.delete(0, "end")
        self.assertTrue(entry.commit())

    def test_daily_page_total_and_added_line(self) -> None:
        self.app.set_period(2026, 1)
        self.app.open_ledger("daily")
        self.app.update()
        temple = next(item for item in self.app.view.categories if item.name == "TEMPLE")
        sauce_missing = [item.code for item in self.app.view.categories]
        self.assertIn("34", sauce_missing)
        self.assertNotIn("36", sauce_missing)
        cell = self.app.view.entries[temple.id]
        cell.delete(0, "end")
        cell.insert(0, "80.5")
        self.assertTrue(cell.commit())
        self.assertEqual(self.app.view.total_value.cget("text"), "₹ 80.50")
        self.assertTrue(self.app.view.add_category_named("evening snack"))
        self.assertTrue(any(item.name == "EVENING SNACK" for item in self.app.view.categories))
        self.assertFalse(self.app.view.add_category_named("temple"))
        self.app.show_home()
        self.app.update()
        total, has_data = self.app.db.payment_total("daily", "daily", 2026, 1)
        self.assertTrue(has_data)
        self.assertEqual(total, 8_050)


if __name__ == "__main__":
    unittest.main()
