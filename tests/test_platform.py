"""
Phase 7: Automated Unit & Data Quality Tests
Tests Kimball Data Warehouse integrity, non-negative solar radiation,
energy balance consistency, and financial calculation correctness.
"""

import os
import sqlite3
import sys
import unittest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)

from analytics.bi_engine import detect_exceptions, forecast_monthly_revenue_baseline, get_executive_kpis
from analytics.cost_optimization.optimizer import get_tariff_for_disco, simulate_solar_system
from analytics.report_generator import REPORT_TYPES, export_report_csv, generate_pdf_report
from ingestion.nepra.extract_nepra_generation import excel_serial_to_iso

DB_PATH = os.path.join(BASE_DIR, "warehouse", "pakistan_energy_dw.db")


class TestPakistanEnergyPlatform(unittest.TestCase):
    def test_warehouse_exists_and_populated(self):
        self.assertTrue(os.path.exists(DB_PATH), "Kimball DW SQLite file must exist")
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM Fact_Solar_Radiation")
        solar_rows = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM Fact_Energy_Generation")
        gen_rows = cur.fetchone()[0]
        conn.close()
        self.assertGreaterEqual(solar_rows, 15000)
        self.assertGreaterEqual(gen_rows, 1800)

    def test_no_negative_solar_radiation(self):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM Fact_Solar_Radiation WHERE allsky_ghi_kwh_m2_day < 0")
        neg_count = cur.fetchone()[0]
        conn.close()
        self.assertEqual(neg_count, 0, "Solar radiation cannot be negative")

    def test_energy_balance_and_savings_logic(self):
        res = simulate_solar_system("Lahore", 600.0, 5.0, retail_tariff_pkr=48.0, export_tariff_pkr=22.5)
        self.assertAlmostEqual(
            res["self_consumed_kwh"] + res["exported_kwh"],
            res["annual_gen_kwh"],
            delta=1.0,
            msg="Self-consumed + Exported must equal Total Generation for On-Grid",
        )
        self.assertGreater(res["annual_savings_pkr"], 0)
        self.assertLess(res["bill_after_pkr"], res["bill_before_pkr"])

    def test_load_shifting_improves_savings(self):
        low_day = simulate_solar_system("Lahore", 600.0, 5.0, daytime_load_share=0.30)
        high_day = simulate_solar_system("Lahore", 600.0, 5.0, daytime_load_share=0.70)
        self.assertGreater(high_day["annual_savings_pkr"], low_day["annual_savings_pkr"])

    def test_foreign_key_integrity(self):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_key_check")
        errors = cur.fetchall()
        conn.close()
        self.assertEqual(len(errors), 0, "Kimball DW must have zero foreign key violations")

    def test_offgrid_no_exports_and_battery_capture(self):
        ongrid = simulate_solar_system("Lahore", 600.0, 5.0, system_type="On-Grid", battery_kwh=0.0)
        offgrid = simulate_solar_system("Lahore", 600.0, 5.0, system_type="Off-Grid", battery_kwh=5.0)
        self.assertEqual(offgrid["exported_kwh"], 0.0, "Off-Grid system cannot export to grid")
        self.assertGreater(offgrid["self_consumed_kwh"], ongrid["self_consumed_kwh"])
        self.assertGreater(offgrid["capex_pkr"], ongrid["capex_pkr"])

    def test_tax_and_data_status_provenance(self):
        no_tax = simulate_solar_system("Lahore", 600.0, 5.0, tax_rate_pct=0.0)
        with_tax = simulate_solar_system("Lahore", 600.0, 5.0, tax_rate_pct=0.18)
        self.assertGreater(with_tax["bill_before_pkr"], no_tax["bill_before_pkr"])
        self.assertIn("Modelled Estimate", with_tax["data_status"])

    def test_zero_solar_generation(self):
        res = simulate_solar_system("Lahore", 600.0, 0.0)
        self.assertEqual(res["annual_gen_kwh"], 0.0)
        self.assertEqual(res["self_consumed_kwh"], 0.0)
        self.assertEqual(res["exported_kwh"], 0.0)
        self.assertEqual(res["annual_savings_pkr"], 0.0)
        self.assertEqual(res["payback_years"], 99.0)

    def test_zero_consumption(self):
        res = simulate_solar_system("Lahore", 0.0, 5.0, system_type="On-Grid")
        self.assertEqual(res["self_consumed_kwh"], 0.0)
        self.assertAlmostEqual(res["exported_kwh"], res["annual_gen_kwh"], delta=1.0)

    def test_hybrid_battery_energy_balance_and_efficiency(self):
        res = simulate_solar_system("Lahore", 600.0, 5.0, system_type="Hybrid", battery_kwh=5.0)
        total_accounted = (
            res["self_consumed_kwh"] + res["exported_kwh"] + res["curtailed_kwh"] + res["battery_loss_kwh"]
        )
        self.assertAlmostEqual(total_accounted, res["annual_gen_kwh"], delta=1.0)
        self.assertGreater(res["battery_loss_kwh"], 0.0)

    def test_degradation_and_om_reduce_roi(self):
        ideal = simulate_solar_system("Lahore", 600.0, 5.0, pv_degradation_pct=0.0, annual_om_pct=0.0)
        realistic = simulate_solar_system("Lahore", 600.0, 5.0, pv_degradation_pct=0.005, annual_om_pct=0.015)
        self.assertLess(realistic["roi_15yr_pct"], ideal["roi_15yr_pct"])

    def test_invalid_negative_inputs_raise_error(self):
        with self.assertRaises(ValueError):
            simulate_solar_system("Lahore", -100.0, 5.0)
        with self.assertRaises(ValueError):
            simulate_solar_system("Lahore", 600.0, -5.0)

    def test_nepra_inventory_and_draft_separation(self):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*), COUNT(DISTINCT sha256) FROM Dim_Regulatory_Document")
        total_docs, unique_hashes = cur.fetchone()
        cur.execute("SELECT COUNT(*) FROM Fact_Regulatory_Rule WHERE status = 'Draft'")
        draft_count = cur.fetchone()[0]
        conn.close()
        self.assertEqual(total_docs, 97)
        self.assertEqual(unique_hashes, 97)
        self.assertGreaterEqual(draft_count, 1)

    def test_disco_tariff_lookup_and_fallback(self):
        lesco = get_tariff_for_disco("LESCO", "Commercial (A-2)", "2025-01-01")
        self.assertEqual(lesco["variable_rate_pkr_kwh"], 62.4)
        self.assertIsNone(lesco["missing_data_warning"])
        missing = get_tariff_for_disco("PESCO", "Commercial (A-2)")
        self.assertIsNotNone(missing["missing_data_warning"])

    def test_excel_serial_date_conversion_and_invalid_rejection(self):
        self.assertEqual(excel_serial_to_iso("45992"), "2025-12-01")
        self.assertEqual(excel_serial_to_iso("46173"), "2026-05-31")
        with self.assertRaises(ValueError):
            excel_serial_to_iso("-5")

    def test_nepra_gold_iso_dates_and_merged_month_fill(self):
        import csv
        bc_path = os.path.join(BASE_DIR, "data", "curated", "gold_nepra_benefitted_consumption.csv")
        with open(bc_path, "r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 36)
        self.assertTrue(all(len(r["Month"]) == 10 and r["Month"][4] == "-" for r in rows))

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*), MIN(d.full_date), MAX(d.full_date) "
            "FROM Fact_Hourly_Market_Price f JOIN Dim_Date d ON f.date_key = d.date_key"
        )
        cnt, min_d, max_d = cur.fetchone()
        conn.close()
        self.assertEqual(cnt, 4368)
        self.assertEqual(min_d, "2025-12-01")
        self.assertEqual(max_d, "2026-05-31")

    def test_synthetic_invoice_and_payment_reconciliation(self):
        import csv
        syn_dir = os.path.join(BASE_DIR, "data", "synthetic_company")
        with open(os.path.join(syn_dir, "sales_invoices.csv"), "r", encoding="utf-8") as f:
            invs = list(csv.DictReader(f))
        self.assertEqual(len(invs), 400)
        for inv in invs:
            tot = float(inv["invoice_total_pkr"])
            paid = float(inv["paid_amount_pkr"])
            out = float(inv["outstanding_balance_pkr"])
            self.assertLessEqual(paid, tot + 0.01)
            self.assertAlmostEqual(tot - paid, out, delta=0.05)

    def test_synthetic_procurement_and_inventory_reconciliation(self):
        import csv
        syn_dir = os.path.join(BASE_DIR, "data", "synthetic_company")
        with open(os.path.join(syn_dir, "inventory_movements.csv"), "r", encoding="utf-8") as f:
            moves = list(csv.DictReader(f))
        with open(os.path.join(syn_dir, "inventory_snapshots.csv"), "r", encoding="utf-8") as f:
            snaps = list(csv.DictReader(f))
        bal = {}
        for m in moves:
            pid = m["product_id"]
            bal[pid] = bal.get(pid, 50.0) + float(m["quantity_delta"])
        for s in snaps:
            self.assertAlmostEqual(bal[s["product_id"]], float(s["on_hand_qty"]), delta=0.01)

    def test_bi_kpis_exceptions_and_forecasting(self):
        kpis = get_executive_kpis()
        self.assertGreater(kpis["total_revenue_pkr"], 0)
        self.assertEqual(kpis["total_customers"], 600)
        alerts = detect_exceptions()
        self.assertGreater(len(alerts), 0)
        fc = forecast_monthly_revenue_baseline()
        self.assertEqual(fc["status"], "evaluated")
        self.assertGreaterEqual(fc["mae_pkr"], 0)

    def test_all_eight_pdf_and_csv_reports_generate_valid_files(self):
        for rt in REPORT_TYPES:
            pdf_path, _ = generate_pdf_report(rt, "2024-01-01", "2026-12-31", "All", "All")
            self.assertTrue(os.path.exists(pdf_path))
            self.assertGreater(os.path.getsize(pdf_path), 1000)
            with open(pdf_path, "rb") as f:
                self.assertTrue(f.read(5) == b"%PDF-")
            csv_path = export_report_csv(rt, "2024-01-01", "2026-12-31", "All", "All")
            self.assertTrue(os.path.exists(csv_path))

        with self.assertRaises(ValueError):
            generate_pdf_report("Executive Business Performance Report", "2026-12-31", "2024-01-01")


if __name__ == "__main__":
    unittest.main(verbosity=2)
