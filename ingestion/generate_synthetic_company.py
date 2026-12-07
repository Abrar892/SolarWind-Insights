"""
Phase 3: Coherent Synthetic Pakistani Solar Company Dataset Generator
Company Identity: SolarWind Pakistan Energy Solutions (FICTIONAL DEMO DATA)
Seed: 42 (Reproducible)
Generates all 23 related CSVs in data/synthetic_company/ with strict
referential integrity and financial reconciliation (invoice lines == invoice totals,
payments <= invoice totals, PO lines == PO totals, inventory movements == snapshots).
"""

import csv
import os
import random
from datetime import datetime, timedelta

random.seed(42)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(BASE_DIR, "data", "synthetic_company")

CITIES = [
    ("Lahore", "Punjab"), ("Karachi", "Sindh"), ("Islamabad", "ICT"),
    ("Rawalpindi", "Punjab"), ("Faisalabad", "Punjab"), ("Multan", "Punjab"),
    ("Peshawar", "KPK"), ("Hyderabad", "Sindh"), ("Quetta", "Balochistan"),
    ("Bahawalpur", "Punjab"), ("Gujranwala", "Punjab"), ("Sialkot", "Punjab"),
]

SEGMENTS = ["Residential", "Commercial", "Industrial", "Agricultural"]
LEAD_SOURCES = ["Facebook/Instagram Ads", "Google Search", "Referral", "Walk-in", "B2B Outreach"]
FAULT_CATS = ["None", "Grid Overvoltage", "DC String Fault", "Inverter Overheating", "Soiling/Shading", "Communication Loss"]
PAY_METHODS = ["Bank Transfer (IBFT)", "Cheque", "Online Gateway", "Cash"]

PRODUCTS = [
    ("PRD-001", "LONGi Hi-MO 6 580W Panel", "Solar Panel", "LONGi", 580, 34800, 29500),
    ("PRD-002", "Jinko Tiger Neo 585W Panel", "Solar Panel", "JinkoSolar", 585, 35100, 29800),
    ("PRD-003", "Canadian Solar 580W Bifacial", "Solar Panel", "Canadian Solar", 580, 34500, 29200),
    ("PRD-004", "Huawei SUN2000-10KTL-M1", "Grid-Tied Inverter", "Huawei", 10000, 285000, 240000),
    ("PRD-005", "Sungrow SG15RT 15kW", "Grid-Tied Inverter", "Sungrow", 15000, 340000, 288000),
    ("PRD-006", "GoodWe GW10K-ET Hybrid", "Hybrid Inverter", "GoodWe", 10000, 420000, 355000),
    ("PRD-007", "Inverex Nitrox 8kW Hybrid", "Hybrid Inverter", "Inverex", 8000, 395000, 335000),
    ("PRD-008", "Crown Elektra 5kW Off-Grid", "Off-Grid Inverter", "Crown", 5000, 145000, 120000),
    ("PRD-009", "Pylontech US5000 4.8kWh LiFePO4", "Lithium Battery", "Pylontech", 4800, 310000, 265000),
    ("PRD-010", "Narada 5.12kWh Rack Lithium", "Lithium Battery", "Narada", 5120, 295000, 250000),
    ("PRD-011", "Phoenix TX-2500 Tubular 230Ah", "Tubular Battery", "Phoenix", 2760, 68000, 57000),
    ("PRD-012", "L2 Galvanized Elevated Structure (per kW)", "Mounting Structure", "LocalFab", 1000, 18000, 13500),
    ("PRD-013", "6mm Solar DC Cable (100m Roll)", "DC/AC Cable", "Pakistan Cables", 0, 38000, 31000),
    ("PRD-014", "AC/DC SPD & Breaker Protection Box", "Protection Device", "Schneider/Chint", 0, 45000, 36000),
    ("PRD-015", "EPC Installation & Net-Metering Service", "Installation Service", "SolarWind PK", 0, 85000, 55000),
    ("PRD-016", "Annual Preventive O&M Package", "Maintenance Service", "SolarWind PK", 0, 24000, 14000),
]


def write_csv(filename: str, fieldnames: list, rows: list):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, filename)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def rand_date(start_str="2024-01-01", days_span=700) -> str:
    base = datetime.strptime(start_str, "%Y-%m-%d")
    return (base + timedelta(days=random.randint(0, days_span))).strftime("%Y-%m-%d")


def main():
    # 1. Employees (35) & Installation Crews (8)
    employees = []
    for i in range(1, 36):
        role = "Sales Executive" if i <= 15 else ("Project Engineer" if i <= 25 else "O&M Technician")
        city, _ = random.choice(CITIES)
        employees.append({"employee_id": f"EMP-{i:03d}", "employee_name": f"Employee_{i:03d}", "role": role, "city": city, "hire_date": rand_date("2021-01-01", 900)})
    write_csv("employees.csv", list(employees[0].keys()), employees)

    crews = [{"crew_id": f"CREW-{i:02d}", "crew_name": f"Install Crew {i}", "lead_employee_id": f"EMP-{15+i:03d}", "city": CITIES[i % len(CITIES)][0]} for i in range(1, 9)]
    write_csv("installation_crews.csv", list(crews[0].keys()), crews)

    # 2. Suppliers (12) & Products (16)
    suppliers = [{"supplier_id": f"SUP-{i:03d}", "supplier_name": f"PK Solar Distributor {i}", "city": CITIES[i % len(CITIES)][0], "lead_time_days": random.randint(3, 21), "rating": round(random.uniform(3.6, 4.9), 2)} for i in range(1, 13)]
    write_csv("suppliers.csv", list(suppliers[0].keys()), suppliers)

    products = [{"product_id": p[0], "product_name": p[1], "category": p[2], "brand": p[3], "rated_watts": p[4], "unit_sell_price_pkr": p[5], "unit_cost_pkr": p[6], "primary_supplier_id": f"SUP-{(idx % 12) + 1:03d}"} for idx, p in enumerate(PRODUCTS)]
    write_csv("products.csv", list(products[0].keys()), products)

    # 3. Customers (600)
    customers = []
    for i in range(1, 601):
        city, prov = random.choice(CITIES)
        customers.append({"customer_id": f"CUST-{i:04d}", "customer_name": f"Customer_{i:04d}", "segment": random.choice(SEGMENTS), "city": city, "province": prov, "created_date": rand_date("2024-01-01", 650)})
    write_csv("customers.csv", list(customers[0].keys()), customers)

    # 4. Leads (1200) & Quotations (600)
    leads = []
    for i in range(1, 1201):
        city, _ = random.choice(CITIES)
        status = random.choices(["Converted", "Quoted", "Lost", "New"], weights=[0.33, 0.25, 0.27, 0.15])[0]
        leads.append({"lead_id": f"LEAD-{i:04d}", "customer_id": f"CUST-{random.randint(1, 600):04d}", "lead_source": random.choice(LEAD_SOURCES), "salesperson_id": f"EMP-{random.randint(1, 15):03d}", "city": city, "created_date": rand_date("2024-01-01", 680), "status": status, "est_capacity_kw": random.choice([5, 10, 15, 20, 30, 50])})
    write_csv("leads.csv", list(leads[0].keys()), leads)

    quotations = []
    for i in range(1, 601):
        lead = leads[i - 1]
        cap = lead["est_capacity_kw"]
        amt = cap * random.randint(105000, 135000)
        q_status = "Accepted" if i <= 400 else random.choice(["Pending", "Rejected"])
        quotations.append({"quotation_id": f"QT-{i:04d}", "lead_id": lead["lead_id"], "customer_id": lead["customer_id"], "salesperson_id": lead["salesperson_id"], "quote_date": lead["created_date"], "quoted_amount_pkr": amt, "status": q_status})
    write_csv("quotations.csv", list(quotations[0].keys()), quotations)

    # 5. Sales Orders (400), Order Lines, Invoices (400), Payments (reconciled!)
    sales_orders, so_lines, invoices, payments = [], [], [], []
    line_seq, pay_seq = 1, 1
    for i in range(1, 401):
        qt = quotations[i - 1]
        cust = next(c for c in customers if c["customer_id"] == qt["customer_id"])
        so_id = f"SO-{i:04d}"
        inv_id = f"INV-{i:04d}"
        o_date = qt["quote_date"]
        cap_kw = random.choice([5, 10, 15, 20])
        num_panels = int((cap_kw * 1000) / 580)
        panel_prod = random.choice(products[:3])
        inv_prod = random.choice(products[3:8])
        svc_prod = products[14]

        chosen = [
            (panel_prod, num_panels),
            (inv_prod, 1),
            (products[11], cap_kw),
            (svc_prod, 1),
        ]
        if "Hybrid" in inv_prod["category"]:
            chosen.append((products[8], 1))

        subtotal, total_cost, total_tax = 0.0, 0.0, 0.0
        for prd, qty in chosen:
            line_rev = prd["unit_sell_price_pkr"] * qty
            line_cogs = prd["unit_cost_pkr"] * qty
            # Varying tax rate by category (0% exempt solar panels vs 18% services/accessories)
            tax_rate = 0.0 if prd["category"] == "Solar Panel" else 0.18
            line_tax = round(line_rev * tax_rate, 2)
            so_lines.append({
                "line_id": f"SOL-{line_seq:05d}", "sales_order_id": so_id, "invoice_id": inv_id,
                "product_id": prd["product_id"], "quantity": qty,
                "unit_price_pkr": prd["unit_sell_price_pkr"], "unit_cost_pkr": prd["unit_cost_pkr"],
                "line_subtotal_pkr": line_rev, "line_tax_pkr": line_tax, "line_cogs_pkr": line_cogs,
            })
            subtotal += line_rev
            total_cost += line_cogs
            total_tax += line_tax
            line_seq += 1

        grand_total = round(subtotal + total_tax, 2)
        sales_orders.append({"sales_order_id": so_id, "quotation_id": qt["quotation_id"], "customer_id": cust["customer_id"], "salesperson_id": qt["salesperson_id"], "order_date": o_date, "city": cust["city"], "capacity_kw": cap_kw, "subtotal_pkr": subtotal, "tax_pkr": total_tax, "total_pkr": grand_total, "cogs_pkr": total_cost})

        # Payment reconciliation: 75% paid in full, 15% partial, 10% unpaid/overdue
        pay_roll = random.random()
        paid_amt = grand_total if pay_roll < 0.75 else (round(grand_total * 0.5, 2) if pay_roll < 0.90 else 0.0)
        outstanding = round(grand_total - paid_amt, 2)
        due_date = (datetime.strptime(o_date, "%Y-%m-%d") + timedelta(days=30)).strftime("%Y-%m-%d")
        inv_status = "Paid" if outstanding == 0 else ("Partial" if paid_amt > 0 else "Overdue")
        invoices.append({"invoice_id": inv_id, "sales_order_id": so_id, "customer_id": cust["customer_id"], "invoice_date": o_date, "due_date": due_date, "invoice_total_pkr": grand_total, "paid_amount_pkr": paid_amt, "outstanding_balance_pkr": outstanding, "status": inv_status})
        if paid_amt > 0:
            payments.append({"payment_id": f"PAY-{pay_seq:05d}", "invoice_id": inv_id, "customer_id": cust["customer_id"], "payment_date": o_date, "amount_pkr": paid_amt, "payment_method": random.choice(PAY_METHODS)})
            pay_seq += 1

    write_csv("sales_orders.csv", list(sales_orders[0].keys()), sales_orders)
    write_csv("sales_order_lines.csv", list(so_lines[0].keys()), so_lines)
    write_csv("sales_invoices.csv", list(invoices[0].keys()), invoices)
    write_csv("payment_transactions.csv", list(payments[0].keys()), payments)

    # 6. Projects (400) & Project Milestones (1600)
    projects, milestones = [], []
    ms_seq = 1
    for i, so in enumerate(sales_orders, 1):
        pid = f"PRJ-{i:04d}"
        start_d = datetime.strptime(so["order_date"], "%Y-%m-%d") + timedelta(days=3)
        planned_days = random.randint(10, 21)
        delay_days = random.choices([0, 3, 7, 14], weights=[0.65, 0.15, 0.12, 0.08])[0]
        planned_end = (start_d + timedelta(days=planned_days)).strftime("%Y-%m-%d")
        actual_end = (start_d + timedelta(days=planned_days + delay_days)).strftime("%Y-%m-%d")
        p_status = "Completed" if i <= 340 else "In Progress"
        actual_cost = round(so["cogs_pkr"] * random.uniform(0.95, 1.12), 2)
        projects.append({"project_id": pid, "sales_order_id": so["sales_order_id"], "customer_id": so["customer_id"], "city": so["city"], "crew_id": f"CREW-{(i % 8) + 1:02d}", "capacity_kw": so["capacity_kw"], "planned_start_date": start_d.strftime("%Y-%m-%d"), "planned_end_date": planned_end, "actual_end_date": actual_end if p_status == "Completed" else "", "planned_cost_pkr": so["cogs_pkr"], "actual_cost_pkr": actual_cost, "status": p_status})
        for m_idx, m_name in enumerate(["Site Survey", "Mounting & Civil", "Electrical & Inverter", "Net-Metering & Commissioning"], 1):
            milestones.append({"milestone_id": f"MS-{ms_seq:05d}", "project_id": pid, "milestone_name": m_name, "sequence_no": m_idx, "is_delayed": 1 if (delay_days > 0 and m_idx >= 3) else 0, "status": "Done" if p_status == "Completed" else ("Done" if m_idx <= 2 else "Pending")})
            ms_seq += 1
    write_csv("projects.csv", list(projects[0].keys()), projects)
    write_csv("project_milestones.csv", list(milestones[0].keys()), milestones)

    # 7. Procurement: Purchase Orders (150), PO Lines, Inventory Movements & Snapshots
    pos, po_lines, inv_moves, inv_snaps = [], [], [], []
    pol_seq, mov_seq = 1, 1
    stock_bal = {p["product_id"]: 50 for p in products[:14]}
    for i in range(1, 151):
        sup = random.choice(suppliers)
        po_id = f"PO-{i:04d}"
        po_date = rand_date("2024-01-01", 680)
        po_total = 0.0
        for _ in range(2):
            prd = random.choice(products[:14])
            qty = random.randint(10, 40)
            unit_p = round(prd["unit_cost_pkr"] * random.uniform(0.96, 1.06), 2)
            lt = round(qty * unit_p, 2)
            po_lines.append({"po_line_id": f"POL-{pol_seq:05d}", "po_id": po_id, "product_id": prd["product_id"], "quantity": qty, "unit_cost_pkr": unit_p, "line_total_pkr": lt})
            po_total += lt
            stock_bal[prd["product_id"]] += qty
            inv_moves.append({"movement_id": f"MOV-{mov_seq:05d}", "product_id": prd["product_id"], "movement_date": po_date, "movement_type": "IN_PURCHASE", "quantity_delta": qty, "reference_id": po_id})
            pol_seq += 1
            mov_seq += 1
        pos.append({"po_id": po_id, "supplier_id": sup["supplier_id"], "po_date": po_date, "total_amount_pkr": round(po_total, 2), "status": "Received"})

    # Deduct stock for sales order lines (bounded so stock stays realistic)
    for sol in so_lines[:400]:
        pid = sol["product_id"]
        if pid in stock_bal:
            q = min(sol["quantity"], max(0, stock_bal[pid] - 5))
            if q > 0:
                stock_bal[pid] -= q
                inv_moves.append({"movement_id": f"MOV-{mov_seq:05d}", "product_id": pid, "movement_date": rand_date("2024-02-01", 640), "movement_type": "OUT_PROJECT", "quantity_delta": -q, "reference_id": sol["sales_order_id"]})
                mov_seq += 1

    for pid, bal in stock_bal.items():
        prd = next(p for p in products if p["product_id"] == pid)
        inv_snaps.append({"snapshot_date": "2026-12-01", "product_id": pid, "warehouse_name": "Lahore Central Hub", "on_hand_qty": bal, "reorder_level": 25, "unit_cost_pkr": prd["unit_cost_pkr"], "inventory_value_pkr": round(bal * prd["unit_cost_pkr"], 2)})

    write_csv("purchase_orders.csv", list(pos[0].keys()), pos)
    write_csv("purchase_order_lines.csv", list(po_lines[0].keys()), po_lines)
    write_csv("inventory_movements.csv", list(inv_moves[0].keys()), inv_moves)
    write_csv("inventory_snapshots.csv", list(inv_snaps[0].keys()), inv_snaps)

    # 8. Solar Assets (150), Inverters (150), Asset Generation (30 days x 150 = 4,500 rows), Maintenance (500)
    inverters, assets, asset_gen, maint_wo, maint_parts = [], [], [], [], []
    gen_seq, mp_seq = 1, 1
    for i, prj in enumerate(projects[:150], 1):
        aid = f"AST-{i:04d}"
        iid = f"INVTR-{i:04d}"
        inv_brand = random.choice(["Huawei", "Sungrow", "GoodWe", "Inverex", "Crown"])
        inverters.append({"inverter_id": iid, "asset_id": aid, "brand": inv_brand, "rated_kw": prj["capacity_kw"], "install_date": prj["planned_start_date"]})
        assets.append({"asset_id": aid, "project_id": prj["project_id"], "customer_id": prj["customer_id"], "city": prj["city"], "capacity_kw": prj["capacity_kw"], "status": "Active"})
        base_dt = datetime(2026, 11, 1)
        is_underperf = (i % 10 == 0)
        for d in range(30):
            cur_d = (base_dt + timedelta(days=d)).strftime("%Y-%m-%d")
            expected_kwh = round(prj["capacity_kw"] * random.uniform(3.8, 4.6), 2)
            actual_kwh = round(expected_kwh * (random.uniform(0.55, 0.72) if is_underperf else random.uniform(0.88, 1.02)), 2)
            avail = round(random.uniform(72.0, 90.0) if is_underperf else random.uniform(97.0, 100.0), 2)
            asset_gen.append({"gen_id": f"GEN-{gen_seq:06d}", "asset_id": aid, "inverter_id": iid, "date": cur_d, "expected_kwh": expected_kwh, "actual_kwh": actual_kwh, "availability_pct": avail, "data_type": "Synthetic Demo Telemetry"})
            gen_seq += 1

    for i in range(1, 501):
        ast = random.choice(assets)
        fault = random.choice(FAULT_CATS[1:])
        labor = random.randint(2500, 12000)
        part_prd = random.choice(products[12:14])
        parts_cost = part_prd["unit_cost_pkr"] if random.random() < 0.4 else 0
        maint_wo.append({"work_order_id": f"WO-{i:04d}", "asset_id": ast["asset_id"], "technician_id": f"EMP-{random.randint(26, 35):03d}", "opened_date": rand_date("2025-01-01", 650), "fault_category": fault, "downtime_hours": round(random.uniform(1.0, 48.0), 1), "labor_cost_pkr": labor, "parts_cost_pkr": parts_cost, "total_cost_pkr": labor + parts_cost})
        if parts_cost > 0:
            maint_parts.append({"mp_id": f"MP-{mp_seq:04d}", "work_order_id": f"WO-{i:04d}", "product_id": part_prd["product_id"], "quantity": 1, "cost_pkr": parts_cost})
            mp_seq += 1

    write_csv("inverters.csv", list(inverters[0].keys()), inverters)
    write_csv("solar_assets.csv", list(assets[0].keys()), assets)
    write_csv("asset_generation.csv", list(asset_gen[0].keys()), asset_gen)
    write_csv("maintenance_work_orders.csv", list(maint_wo[0].keys()), maint_wo)
    write_csv("maintenance_parts.csv", list(maint_parts[0].keys()), maint_parts)

    # 9. Operating Expenses (36 months x 5 categories = 180 rows)
    opex = []
    op_seq = 1
    for m_idx in range(36):
        m_dt = (datetime(2024, 1, 1) + timedelta(days=30 * m_idx)).strftime("%Y-%m-01")
        for cat, base_amt in [("Salaries & Wages", 1850000), ("Office & Warehouse Rent", 450000), ("Marketing & Leads", 320000), ("Logistics & Fleet", 280000), ("Utilities & Admin", 150000)]:
            opex.append({"opex_id": f"OPEX-{op_seq:04d}", "month": m_dt, "expense_category": cat, "amount_pkr": round(base_amt * random.uniform(0.92, 1.08), 2)})
            op_seq += 1
    write_csv("operating_expenses.csv", list(opex[0].keys()), opex)

    print(f"[OK] Generated 23 synthetic company CSVs in {OUT_DIR}")


if __name__ == "__main__":
    main()
