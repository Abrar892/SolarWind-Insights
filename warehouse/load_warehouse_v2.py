"""
Phase 6: Additive Kimball Migration v2 Loader
1. Backs up warehouse/pakistan_energy_dw.db -> pakistan_energy_dw.db.bak
2. Applies warehouse/schemas/migration_v2_company_and_market.sql (additive only)
3. Loads SolarWind Pakistan Energy Solutions synthetic company dimensions & facts
   with strict idempotency (INSERT OR IGNORE) and foreign key verification.
"""

import csv
import os
import shutil
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "warehouse", "pakistan_energy_dw.db")
BAK_PATH = os.path.join(BASE_DIR, "warehouse", "pakistan_energy_dw.db.bak")
MIGRATION_SQL = os.path.join(BASE_DIR, "warehouse", "schemas", "migration_v2_company_and_market.sql")
SYN_DIR = os.path.join(BASE_DIR, "data", "synthetic_company")


def read_csv(name: str):
    with open(os.path.join(SYN_DIR, name), "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError(f"Base warehouse not found: {DB_PATH}")

    shutil.copy2(DB_PATH, BAK_PATH)
    print(f"[BACKUP] Saved warehouse backup -> {BAK_PATH}")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    with open(MIGRATION_SQL, "r", encoding="utf-8") as f:
        cur.executescript(f.read())

    # 1. Load Dimensions
    cur.executemany(
        "INSERT OR IGNORE INTO Dim_Customer (customer_id, customer_name, segment, city, province, created_date) VALUES (?, ?, ?, ?, ?, ?)",
        [(r["customer_id"], r["customer_name"], r["segment"], r["city"], r["province"], r["created_date"]) for r in read_csv("customers.csv")],
    )
    cur.executemany(
        "INSERT OR IGNORE INTO Dim_Product (product_id, product_name, category, brand, rated_watts, unit_sell_price_pkr, unit_cost_pkr) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(r["product_id"], r["product_name"], r["category"], r["brand"], float(r["rated_watts"]), float(r["unit_sell_price_pkr"]), float(r["unit_cost_pkr"])) for r in read_csv("products.csv")],
    )
    cur.executemany(
        "INSERT OR IGNORE INTO Dim_Supplier (supplier_id, supplier_name, city, lead_time_days, rating) VALUES (?, ?, ?, ?, ?)",
        [(r["supplier_id"], r["supplier_name"], r["city"], int(r["lead_time_days"]), float(r["rating"])) for r in read_csv("suppliers.csv")],
    )
    cur.executemany(
        "INSERT OR IGNORE INTO Dim_Employee (employee_id, employee_name, role, city, hire_date) VALUES (?, ?, ?, ?, ?)",
        [(r["employee_id"], r["employee_name"], r["role"], r["city"], r["hire_date"]) for r in read_csv("employees.csv")],
    )
    cur.executemany(
        "INSERT OR IGNORE INTO Dim_Project (project_id, sales_order_id, city, crew_id, capacity_kw, planned_start_date, planned_end_date, actual_end_date, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(r["project_id"], r["sales_order_id"], r["city"], r["crew_id"], float(r["capacity_kw"]), r["planned_start_date"], r["planned_end_date"], r["actual_end_date"] or None, r["status"]) for r in read_csv("projects.csv")],
    )
    cur.executemany(
        "INSERT OR IGNORE INTO Dim_Inverter (inverter_id, asset_id, brand, rated_kw, install_date) VALUES (?, ?, ?, ?, ?)",
        [(r["inverter_id"], r["asset_id"], r["brand"], float(r["rated_kw"]), r["install_date"]) for r in read_csv("inverters.csv")],
    )

    # Surrogate Key Maps
    cust_map = dict(cur.execute("SELECT customer_id, customer_key FROM Dim_Customer").fetchall())
    prod_map = dict(cur.execute("SELECT product_id, product_key FROM Dim_Product").fetchall())
    sup_map = dict(cur.execute("SELECT supplier_id, supplier_key FROM Dim_Supplier").fetchall())
    emp_map = dict(cur.execute("SELECT employee_id, employee_key FROM Dim_Employee").fetchall())
    prj_map = dict(cur.execute("SELECT project_id, project_key FROM Dim_Project").fetchall())
    inv_map = dict(cur.execute("SELECT inverter_id, inverter_key FROM Dim_Inverter").fetchall())

    # 2. Load Fact Tables
    cur.executemany(
        "INSERT OR IGNORE INTO Fact_Customer_Leads (lead_id, customer_key, employee_key, lead_source, city, created_date, status, est_capacity_kw) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [(r["lead_id"], cust_map[r["customer_id"]], emp_map[r["salesperson_id"]], r["lead_source"], r["city"], r["created_date"], r["status"], float(r["est_capacity_kw"])) for r in read_csv("leads.csv")],
    )

    so_header = {r["sales_order_id"]: r for r in read_csv("sales_orders.csv")}
    cur.executemany(
        "INSERT OR IGNORE INTO Fact_Sales (line_id, sales_order_id, invoice_id, customer_key, product_key, employee_key, order_date, quantity, line_subtotal_pkr, line_tax_pkr, line_total_pkr, line_cogs_pkr, gross_profit_pkr) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                r["line_id"], r["sales_order_id"], r["invoice_id"],
                cust_map[so_header[r["sales_order_id"]]["customer_id"]],
                prod_map[r["product_id"]],
                emp_map[so_header[r["sales_order_id"]]["salesperson_id"]],
                so_header[r["sales_order_id"]]["order_date"],
                float(r["quantity"]), float(r["line_subtotal_pkr"]), float(r["line_tax_pkr"]),
                round(float(r["line_subtotal_pkr"]) + float(r["line_tax_pkr"]), 2),
                float(r["line_cogs_pkr"]),
                round(float(r["line_subtotal_pkr"]) - float(r["line_cogs_pkr"]), 2),
            )
            for r in read_csv("sales_order_lines.csv")
        ],
    )

    cur.executemany(
        "INSERT OR IGNORE INTO Fact_Payments (payment_id, invoice_id, customer_key, payment_date, amount_pkr, payment_method) VALUES (?, ?, ?, ?, ?, ?)",
        [(r["payment_id"], r["invoice_id"], cust_map[r["customer_id"]], r["payment_date"], float(r["amount_pkr"]), r["payment_method"]) for r in read_csv("payment_transactions.csv")],
    )

    cur.executemany(
        "INSERT OR IGNORE INTO Fact_Project_Cost (project_key, customer_key, planned_cost_pkr, actual_cost_pkr, cost_variance_pkr) VALUES (?, ?, ?, ?, ?)",
        [(prj_map[r["project_id"]], cust_map[r["customer_id"]], float(r["planned_cost_pkr"]), float(r["actual_cost_pkr"]), round(float(r["actual_cost_pkr"]) - float(r["planned_cost_pkr"]), 2)) for r in read_csv("projects.csv")],
    )

    cur.executemany(
        "INSERT OR IGNORE INTO Fact_Installation (milestone_id, project_key, milestone_name, sequence_no, is_delayed, status) VALUES (?, ?, ?, ?, ?, ?)",
        [(r["milestone_id"], prj_map[r["project_id"]], r["milestone_name"], int(r["sequence_no"]), int(r["is_delayed"]), r["status"]) for r in read_csv("project_milestones.csv")],
    )

    po_header = {r["po_id"]: r for r in read_csv("purchase_orders.csv")}
    cur.executemany(
        "INSERT OR IGNORE INTO Fact_Procurement (po_line_id, po_id, supplier_key, product_key, po_date, quantity, unit_cost_pkr, line_total_pkr) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [(r["po_line_id"], r["po_id"], sup_map[po_header[r["po_id"]]["supplier_id"]], prod_map[r["product_id"]], po_header[r["po_id"]]["po_date"], float(r["quantity"]), float(r["unit_cost_pkr"]), float(r["line_total_pkr"])) for r in read_csv("purchase_order_lines.csv")],
    )

    cur.executemany(
        "INSERT OR IGNORE INTO Fact_Inventory_Snapshot (snapshot_date, product_key, warehouse_name, on_hand_qty, reorder_level, unit_cost_pkr, inventory_value_pkr) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(r["snapshot_date"], prod_map[r["product_id"]], r["warehouse_name"], float(r["on_hand_qty"]), float(r["reorder_level"]), float(r["unit_cost_pkr"]), float(r["inventory_value_pkr"])) for r in read_csv("inventory_snapshots.csv")],
    )

    cur.executemany(
        "INSERT OR IGNORE INTO Fact_Maintenance (work_order_id, asset_id, employee_key, opened_date, fault_category, downtime_hours, labor_cost_pkr, parts_cost_pkr, total_cost_pkr) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(r["work_order_id"], r["asset_id"], emp_map[r["technician_id"]], r["opened_date"], r["fault_category"], float(r["downtime_hours"]), float(r["labor_cost_pkr"]), float(r["parts_cost_pkr"]), float(r["total_cost_pkr"])) for r in read_csv("maintenance_work_orders.csv")],
    )

    cur.executemany(
        "INSERT OR IGNORE INTO Fact_Inverter_Performance (gen_id, inverter_key, obs_date, expected_kwh, actual_kwh, availability_pct, data_type) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(r["gen_id"], inv_map[r["inverter_id"]], r["date"], float(r["expected_kwh"]), float(r["actual_kwh"]), float(r["availability_pct"]), r["data_type"]) for r in read_csv("asset_generation.csv")],
    )

    cur.executemany(
        "INSERT OR IGNORE INTO Fact_Operating_Expense (opex_id, month, expense_category, amount_pkr) VALUES (?, ?, ?, ?)",
        [(r["opex_id"], r["month"], r["expense_category"], float(r["amount_pkr"])) for r in read_csv("operating_expenses.csv")],
    )

    conn.commit()
    for tbl in ["Dim_Customer", "Dim_Product", "Dim_Supplier", "Dim_Employee", "Dim_Project", "Dim_Inverter", "Fact_Customer_Leads", "Fact_Sales", "Fact_Payments", "Fact_Project_Cost", "Fact_Installation", "Fact_Procurement", "Fact_Inventory_Snapshot", "Fact_Maintenance", "Fact_Inverter_Performance", "Fact_Operating_Expense"]:
        cnt = cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        print(f"  {tbl}: {cnt:,} rows")
    conn.close()
    print("[OK] Migration v2 complete.")


if __name__ == "__main__":
    main()
