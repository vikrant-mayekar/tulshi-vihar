"""Ledger math, saved books, summary report, online sheets, dashboard, and reports."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tulsi.catalog import DEFAULT_COMPANIES, LEDGERS, SEED_LINES
from tulsi.database import Database
from tulsi.exporting import (
    business_report_csv,
    gst_report_csv,
    online_sheet_csv,
    payments_csv,
    sales_csv,
    summary_csv,
)
from tulsi.money import AmountError, format_plain, format_rupees, gst_and_gross, parse_rupees
from tulsi.periods import add_months, days_in_month, period_key, period_match, weeks_in_month, year_match
from tulsi.summary_math import compute_summary_report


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

    def test_year_match_patterns(self) -> None:
        self.assertEqual(year_match("daily", 2026)[1], "2026-%-D%")
        self.assertEqual(year_match("weekly", 2026)[1], "2026-%-W%")
        self.assertIn("length(period_key) = 7", year_match("monthly", 2026)[0])
        self.assertEqual(year_match("quarterly", 2026)[1], "2026-Q%")
        self.assertEqual(year_match("half_yearly", 2026)[1], "2026-H%")
        self.assertEqual(year_match("yearly", 2026)[1], "2026-Y")


class DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.dir.name) / "books.db")

    def tearDown(self) -> None:
        self.db.close()
        self.dir.cleanup()

    def test_printed_lines_match_all_eleven_ledgers(self) -> None:
        self.assertEqual([ledger.number for ledger in LEDGERS], list(range(1, 12)))
        daily = self.db.categories("daily")
        weekly = self.db.categories("weekly")
        monthly = self.db.categories("monthly")
        quarterly = self.db.categories("quarterly")
        half_yearly = self.db.categories("half_yearly")
        yearly = self.db.categories("yearly")
        mcgm = self.db.categories("mcgm")
        taxes = self.db.categories("taxes")
        advances = self.db.categories("advances")
        donation = self.db.categories("donation")

        self.assertEqual(len(daily), len(SEED_LINES["daily"]))
        self.assertEqual(len(daily), 60)
        names = {item.code: item.name for item in daily}
        self.assertEqual(names["34"], "GAS BILL")
        self.assertEqual(names["35"], "DONATION")
        self.assertEqual(names["37"], "A/C SERVICE / REPAIR")
        self.assertNotIn("36", names)
        self.assertEqual(names["11"], "VEGETABLE MILL")
        self.assertEqual(names["61"], "DELIVERY BOY COMMISSION")
        self.assertEqual([item.code for item in weekly], ["01", "02", "03", "04", "05", "07"])
        self.assertEqual(weekly[-1].name, "SAUCE BILL")
        self.assertEqual(len(monthly), 12)
        self.assertEqual(monthly[6].name, "GAS BILL (MGL)")
        self.assertEqual(quarterly[0].name, "MCGM | BMC (WATER BILLS)")

        # Ledgers 06-11 (Pages 10-15)
        self.assertEqual([c.name for c in half_yearly], [
            "FIRE 'A' FORM RENEWAL",
            "FIRE 'B' FORM RENEWAL",
            "TDS PAYMENT",
            "LICENSE RENEWAL",
        ])
        self.assertEqual([c.name for c in yearly], [
            "MCGM LICENSE RENEWAL",
            "ASSESSMENT TAX",
            "FOOD LICENSE RENEWAL",
            "BOARD LICENSE RENEWAL",
            "DONATION",
        ])
        self.assertEqual([c.name for c in mcgm], [
            "WATER BILL (1)",
            "WATER BILL (2)",
            "HEALTH LICENSE (RENEWAL)",
            "PROFESSIONAL FEE",
            "FOOD LICENSE RENEWAL",
            "FIRE LICENSE RENEWAL",
        ])
        self.assertEqual([c.name for c in taxes], [
            "INCOME TAX",
            "ADVANCE TAX",
            "TDS",
            "PROFESSIONAL TAX",
            "GST (PAYMENT)",
        ])
        self.assertEqual([c.name for c in advances], [
            "KIRAN",
            "SANTOSH",
            "RAM",
            "MANOJE",
            "KISHOR",
            "MAHESH",
            "ASHISH",
        ])
        self.assertEqual([c.name for c in donation], [
            "GANAPATI",
            "NAVARATRI",
            "HOLI",
            "BILLAVA SANGHA",
            "KANNADA SANGHA",
            "DEEPAWALI",
        ])

    def test_companies_seeded_and_isolated(self) -> None:
        companies = self.db.companies()
        self.assertEqual(tuple(c.name for c in companies), DEFAULT_COMPANIES)
        c1, c2 = companies[0], companies[1]
        self.db.set_sales_field(2026, 1, 1, "net_sale", 100_000, company_id=c1.id)
        self.db.set_sales_field(2026, 1, 1, "net_sale", 200_000, company_id=c2.id)
        self.assertEqual(self.db.sales_gross_total(2026, 1, company_id=c1.id)[0], 105_000)
        self.assertEqual(self.db.sales_gross_total(2026, 1, company_id=c2.id)[0], 210_000)

        added = self.db.add_company("New Branch")
        self.assertEqual(added.name, "NEW BRANCH")
        self.assertEqual(len(self.db.categories("daily", company_id=added.id)), 60)
        renamed = self.db.rename_company(added.id, "Tulsi Annex")
        self.assertEqual(renamed.name, "TULSI ANNEX")
        self.db.delete_company(added.id)
        self.assertFalse(any(c.id == added.id for c in self.db.companies()))

    def test_dashboard_ledger_types_sales_columns_and_category_modify(self) -> None:
        custom_ledger = self.db.add_ledger_type("Staff Bonus", "monthly", company_id=1)
        self.assertEqual(custom_ledger.name, "STAFF BONUS")
        self.db.rename_ledger_type(custom_ledger.id, "Festival Bonus", "yearly", company_id=1)
        self.assertEqual(self.db.get_ledger_type(custom_ledger.id, 1).kind, "yearly")
        self.db.delete_ledger_type(custom_ledger.id, company_id=1)
        with self.assertRaises(ValueError):
            self.db.delete_ledger_type("sales", company_id=1)

        col = self.db.add_sales_column("CATERING", counts_toward_net=True, company_id=1)
        self.db.rename_sales_column(col.id, "EVENT CATERING")
        self.db.set_sales_custom_value(2026, 1, 1, col.id, 50_000, company_id=1)
        self.assertEqual(self.db.sales_custom_month(2026, 1, company_id=1)[(1, col.id)], 50_000)
        self.db.delete_sales_column(col.id)

        cat = self.db.categories("daily")[0]
        renamed = self.db.rename_category(cat.id, "MAIN TEMPLE")
        self.assertEqual(renamed.name, "MAIN TEMPLE")

    def test_v1_database_migration_preserves_data(self) -> None:
        v1_path = Path(self.dir.name) / "v1.db"
        conn = sqlite3.connect(v1_path)
        conn.executescript(
            """
            CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE categories (
                id INTEGER PRIMARY KEY, ledger_id TEXT NOT NULL, code TEXT NOT NULL,
                name TEXT NOT NULL, sort_order INTEGER NOT NULL, is_custom INTEGER NOT NULL DEFAULT 0,
                UNIQUE (ledger_id, code)
            );
            CREATE TABLE payments (
                ledger_id TEXT NOT NULL, period_key TEXT NOT NULL,
                category_id INTEGER NOT NULL, amount_paise INTEGER NOT NULL,
                PRIMARY KEY (ledger_id, period_key, category_id)
            );
            CREATE TABLE sales (
                year INTEGER NOT NULL, month INTEGER NOT NULL, day INTEGER NOT NULL,
                net_sale INTEGER, zomato_dining INTEGER, swiggy_dineout INTEGER, app_dining INTEGER,
                zomato_delivery INTEGER, swiggy_delivery INTEGER, app_delivery INTEGER,
                paytm INTEGER, cards INTEGER, pluxee INTEGER, other INTEGER, party_bill INTEGER,
                PRIMARY KEY (year, month, day)
            );
            INSERT INTO categories (id, ledger_id, code, name, sort_order, is_custom)
            VALUES (1, 'daily', '01', 'TEMPLE', 1, 0);
            INSERT INTO payments (ledger_id, period_key, category_id, amount_paise)
            VALUES ('daily', '2026-01-D01', 1, 5000);
            INSERT INTO sales (year, month, day, net_sale) VALUES (2026, 1, 1, 100000);
            """
        )
        conn.commit()
        conn.close()

        migrated = Database(v1_path)
        try:
            self.assertEqual(migrated.sales_gross_total(2026, 1, company_id=1)[0], 105_000)
            self.assertEqual(migrated.payment_total("daily", "daily", 2026, 1, company_id=1)[0], 5_000)
            self.assertEqual(len(migrated.categories("taxes", company_id=1)), 5)
            self.assertEqual(len(migrated.companies()), 5)
        finally:
            migrated.close()

    def test_summary_report_and_online_sheets_formulas(self) -> None:
        # Day 1: B..H = 100+100+100+100+50+0+600 = 1050 (105_000 paise)
        self.db.set_sales_field(2026, 1, 1, "ac", 10_000)
        self.db.set_sales_field(2026, 1, 1, "non_ac", 10_000)
        self.db.set_sales_field(2026, 1, 1, "take_away", 10_000)
        self.db.set_sales_field(2026, 1, 1, "home_delivery", 10_000)
        self.db.set_sales_field(2026, 1, 1, "pick_up", 5_000)
        self.db.set_sales_field(2026, 1, 1, "party_bill", 60_000)
        self.db.set_sales_field(2026, 1, 1, "bill_cancel", 10_000)
        self.db.set_sales_field(2026, 1, 1, "delivery_commission", 10_000)
        # Daily expense N = 500 (50_000 paise)
        temple = self.db.categories("daily")[0]
        self.db.set_payment("daily", period_key("daily", 2026, 1, day=1), temple.id, 50_000)

        # Digital & Dine-In (P..W) and Delivery (Y..AB) with deductions
        self.db.set_sales_field(2026, 1, 1, "paytm", 20_000)
        self.db.set_sales_field(2026, 1, 1, "paytm_deduction", 500)
        self.db.set_sales_field(2026, 1, 1, "swiggy_dineout", 10_000)
        self.db.set_sales_field(2026, 1, 1, "swiggy_dineout_deduction", 1_000)
        self.db.set_sales_field(2026, 1, 1, "swiggy_delivery", 30_000)
        self.db.set_sales_field(2026, 1, 1, "swiggy_delivery_deduction", 2_000)

        report = compute_summary_report(self.db, 2026, 1, company_id=1)
        day1 = report.rows[1]
        self.assertEqual(day1["net_sale"], 105_000)
        self.assertEqual(day1["gst"], 5_250)
        self.assertEqual(day1["gross_sale"], 110_250)
        self.assertEqual(day1["daily_expenses"], 50_000)
        # O = 110_250 - 10_000 - 10_000 - 50_000 = 40_250
        self.assertEqual(day1["balance_o"], 40_250)
        # X = 40_250 - (20_000 + 10_000) = 10_250
        self.assertEqual(day1["balance_x"], 10_250)

        # Balances after deductions: paytm = 19_500, swiggy_dineout = 9_000, swiggy_delivery = 28_000
        self.assertEqual(report.balances["paytm"], 19_500)
        self.assertEqual(report.balances["swiggy_dineout"], 9_000)
        self.assertEqual(report.balances["swiggy_delivery"], 28_000)
        # Bottom Amount = (O + Y..AB) - (P..W) = (40_250 + 28_000) - (19_500 + 9_000) = 39_750
        self.assertEqual(report.bottom_amount, 39_750)

        # Exports
        self.assertIn("BOTTOM AMOUNT", summary_csv(self.db, 2026, 1))
        self.assertIn("BANK", online_sheet_csv(self.db, "digital", 2026, 1))
        self.assertIn("195.00", online_sheet_csv(self.db, "digital", 2026, 1))

        # GST Report Download (A to K) + (P to AB): omits L..O and X
        gst_text = gst_report_csv(self.db, 2026, 1)
        self.assertIn("GROSS SALE", gst_text)
        self.assertIn("PAYTM", gst_text)
        self.assertIn("SWIGGY DEL.", gst_text)
        self.assertNotIn("BILL CANCEL", gst_text)
        self.assertNotIn("DAILY EXP.", gst_text)
        self.assertNotIn("BOTTOM AMOUNT", gst_text)
        self.assertIn("195.00", gst_text)

    def test_gst_report_deduction_balance_table_from_sheet(self) -> None:
        # Matches handwritten sheet: PAYTM 1000-50=950, CC 500-25=475, PLUXEE 350-25=325, OTHER 900-50=850
        self.db.set_sales_field(2026, 1, 1, "paytm", 100_000)
        self.db.set_sales_field(2026, 1, 1, "paytm_deduction", 5_000)
        self.db.set_sales_field(2026, 1, 1, "cards", 50_000)
        self.db.set_sales_field(2026, 1, 1, "cards_deduction", 2_500)
        self.db.set_sales_field(2026, 1, 1, "pluxee", 35_000)
        self.db.set_sales_field(2026, 1, 1, "pluxee_deduction", 2_500)
        self.db.set_sales_field(2026, 1, 1, "other", 90_000)
        self.db.set_sales_field(2026, 1, 1, "other_deduction", 5_000)

        rep = compute_summary_report(self.db, 2026, 1, company_id=1)
        self.assertEqual(rep.balances["paytm"], 95_000)
        self.assertEqual(rep.balances["cards"], 47_500)
        self.assertEqual(rep.balances["pluxee"], 32_500)
        self.assertEqual(rep.balances["other"], 85_000)

        csv_text = gst_report_csv(self.db, 2026, 1)
        self.assertIn("950.00", csv_text)
        self.assertIn("475.00", csv_text)
        self.assertIn("325.00", csv_text)
        self.assertIn("850.00", csv_text)

    def test_business_report_and_data_clear(self) -> None:
        self.db.set_sales_field(2026, 1, 1, "net_sale", 100_000)  # offline gross 105_000
        self.db.set_sales_field(2026, 1, 1, "swiggy_delivery", 50_000)  # online delivery sale 50_000
        self.db.set_sales_field(2026, 1, 1, "paytm_deduction", 2_000)
        self.db.set_sales_field(2026, 1, 1, "zomato_dining_deduction", 1_000)
        self.db.set_sales_field(2026, 1, 1, "swiggy_delivery_deduction", 3_000)
        temple = self.db.categories("daily")[0]
        self.db.set_payment("daily", period_key("daily", 2026, 1, day=1), temple.id, 20_000)
        tax_cat = self.db.categories("taxes")[0]
        self.db.set_payment("taxes", period_key("monthly", 2026, 1), tax_cat.id, 10_000)

        rep_m = self.db.business_report("monthly", 2026, 1, company_id=1)
        self.assertEqual(rep_m["offline_sale"], 105_000)
        self.assertEqual(rep_m["online_delivery_sale"], 50_000)
        self.assertEqual(rep_m["sales_total"], 155_000)
        self.assertEqual(rep_m["deductions_total"], 6_000)
        self.assertEqual(rep_m["payments_total"], 30_000)
        # Total (-) = 6_000 (deductions) + 30_000 (payments) = 36_000
        self.assertEqual(rep_m["total_expenses"], 36_000)
        self.assertEqual(rep_m["final_amount"], 119_000)
        self.assertEqual(rep_m["profit_loss"], 119_000)

        csv_text = business_report_csv(self.db, "monthly", 2026, 1)
        self.assertIn("OFF LINE SALE", csv_text)
        self.assertIn("ONLINE DELIVERY SALE", csv_text)
        self.assertIn("DIGITAL PAYMENT DEDUCTION", csv_text)
        self.assertIn("ONLINE DINE IN DEDUCTION", csv_text)
        self.assertIn("ONLINE DELIVERY DEDUCTION", csv_text)
        self.assertIn("Total (-)", csv_text)
        self.assertIn("Final Amount", csv_text)

        rep_y = self.db.business_report("yearly", 2026, company_id=1)
        self.assertEqual(rep_y["final_amount"], 119_000)

        self.db.clear_data("sales_month", company_id=1, year=2026, month=1)
        self.assertEqual(self.db.sales_month(2026, 1), {})
        self.db.clear_data("company_transactions", company_id=1)
        self.assertEqual(self.db.payment_total("daily", "daily", 2026, 1)[0], 0)

    def test_users_roles_and_permissions(self) -> None:
        users = self.db.users()
        self.assertEqual([u.username for u in users], ["owner", "staff"])
        owner = self.db.authenticate("owner", "owner123")
        self.assertIsNotNone(owner)
        self.assertTrue(owner.has_permission("can_delete"))
        self.assertTrue(owner.has_permission("can_data_clear"))

        staff = self.db.authenticate("staff", "staff123")
        self.assertIsNotNone(staff)
        self.assertTrue(staff.has_permission("can_entry"))
        self.assertFalse(staff.has_permission("can_delete"))
        self.assertFalse(staff.has_permission("can_data_clear"))
        self.assertFalse(staff.has_permission("can_dashboard"))
        self.assertIsNone(self.db.authenticate("staff", "wrongpass"))

        # Add custom staff user and toggle permission
        cashier = self.db.add_user("cashier", "Cashier One", "staff", "pass1234", {"can_delete": False})
        self.assertFalse(cashier.has_permission("can_delete"))
        updated = self.db.update_user_permissions(cashier.id, {"can_delete": True, "can_dashboard": True})
        self.assertTrue(updated.has_permission("can_delete"))
        self.assertTrue(updated.has_permission("can_dashboard"))
        self.db.set_user_password(cashier.id, "newpass9")
        self.assertIsNotNone(self.db.authenticate("cashier", "newpass9"))
        self.db.delete_user(cashier.id)
        with self.assertRaises(ValueError):
            self.db.delete_user(owner.id)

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
        # Dashboard Owner delete passes allow_printed=True
        self.db.delete_category(printed.id, allow_printed=True)
        self.assertFalse(any(item.id == printed.id for item in self.db.categories("daily")))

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

        self.app = TulsiApp(Path(self.dir.name) / "screen.db", require_login=False)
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

    def test_summary_online_dashboard_reports_and_role_views(self) -> None:
        self.app.set_period(2026, 1)
        # Summary Report (1)
        self.app.open_summary()
        self.app.update()
        self.app.view.entries[(1, "ac")].insert(0, "1000")
        self.assertTrue(self.app.view.entries[(1, "ac")].commit())
        self.assertEqual(self.app.view.calc_labels[(1, "net_sale")].cget("text"), "1,000.00")
        self.assertEqual(self.app.view.calc_labels[(1, "gross_sale")].cget("text"), "1,050.00")

        # Online Sheet (2) Digital Payment
        self.app.open_online("digital")
        self.app.update()
        self.app.view.entries[(1, "paytm")].insert(0, "500")
        self.app.view.entries[(1, "paytm")].commit()
        self.app.view.entries[(1, "paytm_deduction")].insert(0, "25")
        self.app.view.entries[(1, "paytm_deduction")].commit()
        self.assertEqual(self.app.view.bank_labels[(1, "paytm_bank")].cget("text"), "475.00")

        # GST Report Download screen
        self.app.open_gst_report()
        self.app.update()
        self.assertEqual(self.app.view.total_labels["gross_sale"].cget("text"), "1,050.00")
        self.assertEqual(self.app.view.bal_labels["paytm"].cget("text"), "475.00")

        # Dashboard & Role restriction
        self.app.open_dashboard("companies")
        self.app.update()
        self.app.set_role("operator")
        with patch("tulsi.app.messagebox.showwarning") as warn:
            self.assertFalse(self.app.require_owner("delete"))
            warn.assert_called_once()
        self.app.set_role("owner")
        self.assertTrue(self.app.require_owner("delete"))

        # Reports Table & Graphics/Trend (1050.00 sales - 25.00 paytm deduction = 1025.00)
        self.app.open_reports("table")
        self.app.update()
        self.assertEqual(self.app.view.tot_inc_lbl.cget("text"), "₹ 1,050.00")
        self.assertEqual(self.app.view.tot_exp_lbl.cget("text"), "₹ 25.00")
        self.assertEqual(self.app.view.pl_lbl.cget("text"), "₹ 1,025.00")
        self.app.open_reports("chart")
        self.app.update()
        self.app.view.mode_var.set("YEARLY")
        self.app.view._refresh()
        self.app.update()
        self.assertGreater(len(self.app.view._chart_hitboxes), 0)

    def test_login_roles_permissions_and_all_menus(self) -> None:
        from tulsi.app import TulsiApp
        from tulsi.home import HomeFrame
        from tulsi.login import LoginFrame

        login_dir = tempfile.TemporaryDirectory()
        try:
            app = TulsiApp(Path(login_dir.name) / "auth.db", require_login=True)
            app.withdraw()
            app.update()
            self.assertIsInstance(app.view, LoginFrame)
            self.assertFalse(app.login("staff", "bad"))
            self.assertTrue(app.login("staff", "staff123"))
            self.assertIsInstance(app.view, HomeFrame)
            self.assertFalse(app.is_owner)

            # Staff cannot open Dashboard or Delete
            with patch("tulsi.app.messagebox.showwarning") as warn:
                app.open_dashboard("companies")
                warn.assert_called_once()
            self.assertIsInstance(app.view, HomeFrame)

            # Logout and log in as Owner
            app.logout()
            self.assertIsInstance(app.view, LoginFrame)
            self.assertTrue(app.login("owner", "owner123"))
            self.assertTrue(app.is_owner)

            # Verify all menus exist in menubar
            menubar = app.nametowidget(app["menu"])
            labels = [
                menubar.entrycget(i, "label")
                for i in range(menubar.index("end") + 1)
                if menubar.type(i) != "tearoff"
            ]
            self.assertEqual(labels, ["File", "Ledgers", "Summary & Online", "Reports", "Manage"])

            # Verify all 11 ledgers and Users & Permissions open cleanly
            for ledger in app.db.ledger_types(app.company_id):
                app.open_ledger(ledger.id)
                app.update()
                if ledger.kind != "sales":
                    first_id = app.view.categories[0].id
                    self.assertEqual(app.view.row_frames[first_id].winfo_y(), 0)
            app.open_dashboard("users")
            app.update()
            self.assertGreaterEqual(len(app.view.row_items), 2)
        finally:
            try:
                app.db.close()
                app.destroy()
            except Exception:
                pass
            login_dir.cleanup()


if __name__ == "__main__":
    unittest.main()
