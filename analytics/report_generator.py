"""
Phase 5: SolarWind Insights — Professional PDF & CSV Report Generator
Zero-dependency pure-Python PDF 1.4 writer + SQLite Kimball DW query engine.
Supports all 8 report types with cover page, KPIs, tables, provenance,
synthetic-data disclosure, methodology, and page numbers.
"""

import csv
import os
import sqlite3
from datetime import datetime, timezone
from typing import Dict, List, Tuple

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "warehouse", "pakistan_energy_dw.db")
OUT_DIR = os.path.join(BASE_DIR, "outputs", "reports")

REPORT_TYPES = [
    "Executive Business Performance Report",
    "Sales & Customer Report",
    "Financial Performance Report",
    "Project & Installation Report",
    "Solar Asset Performance Report",
    "Procurement & Inventory Report",
    "Pakistan Energy Market Report",
    "Data Quality & Source Report",
]


def _esc_pdf(text: str) -> str:
    s = str(text).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return "".join(ch if 32 <= ord(ch) <= 126 else "?" for ch in s)


def _build_pdf_bytes(pages_ops: List[List[str]]) -> bytes:
    """Assembles a valid PDF 1.4 binary from page content streams."""
    objects: List[bytes] = []

    def add_obj(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    font_reg = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    font_bold = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")
    pages_id_placeholder = add_obj(b"")  # id = 3

    page_ids = []
    for ops in pages_ops:
        stream_data = "\n".join(ops).encode("latin-1", errors="replace")
        content_id = add_obj(
            f"<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
            + stream_data
            + b"\nendstream"
        )
        page_id = add_obj(
            f"<< /Type /Page /Parent {pages_id_placeholder} 0 R "
            f"/MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_reg} 0 R /F2 {font_bold} 0 R >> >> "
            f"/Contents {content_id} 0 R >>".encode("ascii")
        )
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[pages_id_placeholder - 1] = f"<< /Type /Pages /Kids [ {kids} ] /Count {len(page_ids)} >>".encode("ascii")
    catalog_id = add_obj(f"<< /Type /Catalog /Pages {pages_id_placeholder} 0 R >>".encode("ascii"))

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for idx, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out.extend(f"{idx} 0 obj\n".encode("ascii"))
        out.extend(obj)
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def _fetch_report_data(report_type: str, start_date: str, end_date: str, city: str, segment: str) -> Dict:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    cur = conn.cursor()

    city_clause = "" if city == "All" else f" AND c.city = '{city}'"
    seg_clause = "" if segment == "All" else f" AND c.segment = '{segment}'"

    if report_type == "Executive Business Performance Report":
        rev, gp, tax = cur.execute(
            f"SELECT COALESCE(SUM(s.line_subtotal_pkr),0), COALESCE(SUM(s.gross_profit_pkr),0), COALESCE(SUM(s.line_tax_pkr),0) "
            f"FROM Fact_Sales s JOIN Dim_Customer c ON s.customer_key=c.customer_key "
            f"WHERE s.order_date BETWEEN ? AND ? {city_clause} {seg_clause}",
            (start_date, end_date),
        ).fetchone()
        cash = cur.execute(
            f"SELECT COALESCE(SUM(p.amount_pkr),0) FROM Fact_Payments p JOIN Dim_Customer c ON p.customer_key=c.customer_key "
            f"WHERE p.payment_date BETWEEN ? AND ? {city_clause} {seg_clause}",
            (start_date, end_date),
        ).fetchone()[0]
        kpis = [
            ("Total Revenue (Excl. Tax)", f"PKR {rev:,.0f}"),
            ("Gross Profit", f"PKR {gp:,.0f}"),
            ("Gross Margin", f"{(gp/rev*100 if rev else 0):.2f}%"),
            ("Cash Collected", f"PKR {cash:,.0f}"),
            ("Sales Tax Collected", f"PKR {tax:,.0f}"),
        ]
        headers = ["City", "Orders", "Revenue (PKR)", "Gross Profit (PKR)"]
        rows = cur.execute(
            f"SELECT c.city, COUNT(DISTINCT s.sales_order_id), ROUND(SUM(s.line_subtotal_pkr),0), ROUND(SUM(s.gross_profit_pkr),0) "
            f"FROM Fact_Sales s JOIN Dim_Customer c ON s.customer_key=c.customer_key "
            f"WHERE s.order_date BETWEEN ? AND ? {city_clause} {seg_clause} GROUP BY c.city ORDER BY SUM(s.line_subtotal_pkr) DESC",
            (start_date, end_date),
        ).fetchall()
        provenance = "Synthetic Demo Company Warehouse (Fact_Sales, Fact_Payments, Dim_Customer)"

    elif report_type == "Sales & Customer Report":
        leads, conv = cur.execute(
            f"SELECT COUNT(*), SUM(CASE WHEN l.status='Converted' THEN 1 ELSE 0 END) "
            f"FROM Fact_Customer_Leads l JOIN Dim_Customer c ON l.customer_key=c.customer_key "
            f"WHERE l.created_date BETWEEN ? AND ? {city_clause} {seg_clause}",
            (start_date, end_date),
        ).fetchone()
        kpis = [("Total Leads", f"{leads:,}"), ("Converted Leads", f"{conv or 0:,}"), ("Conversion Rate", f"{((conv or 0)/leads*100 if leads else 0):.2f}%")]
        headers = ["Lead Source", "Leads", "Converted", "Avg Est kW"]
        rows = cur.execute(
            f"SELECT l.lead_source, COUNT(*), SUM(CASE WHEN l.status='Converted' THEN 1 ELSE 0 END), ROUND(AVG(l.est_capacity_kw),1) "
            f"FROM Fact_Customer_Leads l JOIN Dim_Customer c ON l.customer_key=c.customer_key "
            f"WHERE l.created_date BETWEEN ? AND ? {city_clause} {seg_clause} GROUP BY l.lead_source",
            (start_date, end_date),
        ).fetchall()
        provenance = "Synthetic Demo Company Warehouse (Fact_Customer_Leads, Dim_Customer)"

    elif report_type == "Financial Performance Report":
        rev, cogs, gp = cur.execute(
            f"SELECT COALESCE(SUM(s.line_subtotal_pkr),0), COALESCE(SUM(s.line_cogs_pkr),0), COALESCE(SUM(s.gross_profit_pkr),0) "
            f"FROM Fact_Sales s JOIN Dim_Customer c ON s.customer_key=c.customer_key "
            f"WHERE s.order_date BETWEEN ? AND ? {city_clause} {seg_clause}",
            (start_date, end_date),
        ).fetchone()
        opex = cur.execute("SELECT COALESCE(SUM(amount_pkr),0) FROM Fact_Operating_Expense").fetchone()[0]
        kpis = [("Revenue (PKR)", f"{rev:,.0f}"), ("COGS (PKR)", f"{cogs:,.0f}"), ("Gross Profit (PKR)", f"{gp:,.0f}"), ("Total OpEx (PKR)", f"{opex:,.0f}")]
        headers = ["Segment", "Revenue (PKR)", "COGS (PKR)", "Gross Profit (PKR)"]
        rows = cur.execute(
            f"SELECT c.segment, ROUND(SUM(s.line_subtotal_pkr),0), ROUND(SUM(s.line_cogs_pkr),0), ROUND(SUM(s.gross_profit_pkr),0) "
            f"FROM Fact_Sales s JOIN Dim_Customer c ON s.customer_key=c.customer_key "
            f"WHERE s.order_date BETWEEN ? AND ? {city_clause} {seg_clause} GROUP BY c.segment",
            (start_date, end_date),
        ).fetchall()
        provenance = "Synthetic Demo Company Warehouse (Fact_Sales, Fact_Operating_Expense)"

    elif report_type == "Project & Installation Report":
        tot, done, cap = cur.execute(
            "SELECT COUNT(*), SUM(CASE WHEN status='Completed' THEN 1 ELSE 0 END), COALESCE(SUM(capacity_kw),0) FROM Dim_Project"
        ).fetchone()
        kpis = [("Total Projects", f"{tot:,}"), ("Completed Projects", f"{done or 0:,}"), ("Total Capacity (kW)", f"{cap:,.1f}")]
        headers = ["Project ID", "City", "Capacity kW", "Cost Variance (PKR)"]
        rows = cur.execute(
            "SELECT pr.project_id, pr.city, pr.capacity_kw, ROUND(pc.cost_variance_pkr,0) "
            "FROM Fact_Project_Cost pc JOIN Dim_Project pr ON pc.project_key=pr.project_key ORDER BY pc.cost_variance_pkr DESC LIMIT 15"
        ).fetchall()
        provenance = "Synthetic Demo Company Warehouse (Dim_Project, Fact_Project_Cost)"

    elif report_type == "Solar Asset Performance Report":
        ast_cnt, avg_avail = cur.execute("SELECT COUNT(DISTINCT inverter_key), ROUND(AVG(availability_pct),2) FROM Fact_Inverter_Performance").fetchone()
        wo_cnt, wo_cost = cur.execute("SELECT COUNT(*), COALESCE(SUM(total_cost_pkr),0) FROM Fact_Maintenance").fetchone()
        kpis = [("Monitored Inverters", f"{ast_cnt:,}"), ("Avg Availability", f"{avg_avail or 0}%"), ("Maintenance WOs", f"{wo_cnt:,}"), ("Maintenance Cost", f"PKR {wo_cost:,.0f}")]
        headers = ["Asset ID", "Brand", "Avg Actual kWh", "Avg Expected kWh"]
        rows = cur.execute(
            "SELECT i.asset_id, i.brand, ROUND(AVG(p.actual_kwh),2), ROUND(AVG(p.expected_kwh),2) "
            "FROM Fact_Inverter_Performance p JOIN Dim_Inverter i ON p.inverter_key=i.inverter_key "
            "GROUP BY i.asset_id, i.brand ORDER BY (AVG(p.actual_kwh)/AVG(p.expected_kwh)) ASC LIMIT 15"
        ).fetchall()
        provenance = "Synthetic Demo Telemetry (Fact_Inverter_Performance, Fact_Maintenance)"

    elif report_type == "Procurement & Inventory Report":
        val, low_cnt = cur.execute(
            "SELECT COALESCE(SUM(inventory_value_pkr),0), SUM(CASE WHEN on_hand_qty<reorder_level THEN 1 ELSE 0 END) FROM Fact_Inventory_Snapshot"
        ).fetchone()
        kpis = [("Total Inventory Value", f"PKR {val:,.0f}"), ("Low-Stock SKUs", f"{low_cnt or 0}")]
        headers = ["Product", "On Hand", "Reorder Level", "Value (PKR)"]
        rows = cur.execute(
            "SELECT p.product_name, s.on_hand_qty, s.reorder_level, ROUND(s.inventory_value_pkr,0) "
            "FROM Fact_Inventory_Snapshot s JOIN Dim_Product p ON s.product_key=p.product_key ORDER BY s.inventory_value_pkr DESC"
        ).fetchall()
        provenance = "Synthetic Demo Warehouse (Fact_Inventory_Snapshot, Dim_Product)"

    elif report_type == "Pakistan Energy Market Report":
        ghi_avg = cur.execute("SELECT ROUND(AVG(allsky_ghi_kwh_m2_day),3) FROM Fact_Solar_Radiation").fetchone()[0]
        co2_latest = cur.execute("SELECT fossil_co2_mt FROM Fact_Emissions ORDER BY year DESC LIMIT 1").fetchone()[0]
        kpis = [("7-City Mean GHI", f"{ghi_avg} kWh/m2/day"), ("2023 Pakistan CO2 (EDGAR)", f"{co2_latest:.2f} Mt/yr")]
        headers = ["City", "Province", "Mean GHI (kWh/m2/d)", "Mean Temp (C)"]
        rows = cur.execute(
            "SELECT l.city, l.province, ROUND(AVG(r.allsky_ghi_kwh_m2_day),3), ROUND(AVG(w.t2m_c),2) "
            "FROM Fact_Solar_Radiation r JOIN Fact_Weather w ON r.date_key=w.date_key AND r.location_key=w.location_key "
            "JOIN Dim_Location l ON r.location_key=l.location_key GROUP BY l.city, l.province ORDER BY AVG(r.allsky_ghi_kwh_m2_day) DESC"
        ).fetchall()
        provenance = "NASA POWER Satellite/Reanalysis + EC JRC EDGAR + SBP + NEPRA"

    else:  # Data Quality & Source Report
        src_cnt = cur.execute("SELECT COUNT(*) FROM Dim_Data_Source").fetchone()[0]
        doc_cnt = cur.execute("SELECT COUNT(*) FROM Dim_Regulatory_Document").fetchone()[0]
        kpis = [("Registered External Sources", f"{src_cnt}"), ("NEPRA Documents Indexed", f"{doc_cnt}")]
        headers = ["Source Name", "Data Type", "License"]
        rows = cur.execute("SELECT source_name, data_type, license FROM Dim_Data_Source").fetchall()
        provenance = "Warehouse Metadata & Provenance Registry (Dim_Data_Source, Dim_Regulatory_Document)"

    conn.close()
    return {"kpis": kpis, "headers": headers, "rows": rows[:20], "provenance": provenance}


def generate_pdf_report(
    report_type: str,
    start_date: str = "2024-01-01",
    end_date: str = "2026-12-31",
    city: str = "All",
    segment: str = "All",
    output_filename: str = None,
) -> Tuple[str, Dict]:
    if start_date > end_date:
        raise ValueError(f"Invalid date range: start_date ({start_date}) > end_date ({end_date}).")
    if report_type not in REPORT_TYPES:
        raise ValueError(f"Unsupported report type: {report_type}")

    data = _fetch_report_data(report_type, start_date, end_date, city, segment)
    os.makedirs(OUT_DIR, exist_ok=True)
    if not output_filename:
        slug = report_type.lower().replace(" ", "_").replace("&", "and")
        output_filename = f"{slug}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    out_path = os.path.join(OUT_DIR, output_filename)

    gen_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    # Page 1: Cover Page
    p1 = [
        "0.055 0.169 0.361 rg 0 680 612 112 re f",  # Navy header
        "0.063 0.400 0.231 rg 0 672 612 8 re f",    # Green accent bar
        "1 1 1 rg BT /F2 22 Tf 48 742 Td (SolarWind Insights) Tj ET",
        "0.85 0.92 0.88 rg BT /F1 11 Tf 48 718 Td (Pakistan Solar Company BI & Energy Market Intelligence Platform) Tj ET",
        "0.055 0.169 0.361 rg BT /F2 18 Tf 48 610 Td (" + _esc_pdf(report_type) + ") Tj ET",
        "0.2 0.2 0.2 rg BT /F1 11 Tf 48 575 Td (Reporting Period: " + _esc_pdf(f"{start_date} to {end_date}") + ") Tj ET",
        "BT /F1 11 Tf 48 555 Td (Filters Applied: City=" + _esc_pdf(city) + " | Segment=" + _esc_pdf(segment) + ") Tj ET",
        "BT /F1 11 Tf 48 535 Td (Generated On: " + _esc_pdf(gen_ts) + ") Tj ET",
        "0.063 0.400 0.231 rg BT /F2 13 Tf 48 485 Td (Executive Summary & Data Provenance) Tj ET",
        "0.15 0.15 0.15 rg BT /F1 10 Tf 48 462 Td (Source Attribution: " + _esc_pdf(data["provenance"]) + ") Tj ET",
        "BT /F1 10 Tf 48 442 Td (Disclosure: Company CRM/ERP/Asset telemetry are synthetic demonstration records.) Tj ET",
        "BT /F1 10 Tf 48 424 Td (NASA POWER, SBP, EDGAR, and NEPRA records represent external/official sources.) Tj ET",
        "BT /F1 10 Tf 48 406 Td (Methodology: Queries executed read-only against Kimball Star Schema SQLite DW.) Tj ET",
        "0.45 0.45 0.45 rg BT /F1 9 Tf 48 36 Td (SolarWind Insights | DWBI & HCI Academic Platform | Page 1 of 2) Tj ET",
    ]

    # Page 2: KPIs & Detailed Table
    p2 = [
        "0.055 0.169 0.361 rg 0 740 612 52 re f",
        "1 1 1 rg BT /F2 14 Tf 48 760 Td (" + _esc_pdf(report_type) + " - Key Metrics & Detail) Tj ET",
        "0.063 0.400 0.231 rg BT /F2 12 Tf 48 710 Td (KPI Summary) Tj ET",
    ]
    y = 688
    for k_name, k_val in data["kpis"]:
        p2.append(f"0.1 0.1 0.1 rg BT /F2 10 Tf 48 {y} Td ({_esc_pdf(k_name)}:) Tj ET")
        p2.append(f"0.055 0.169 0.361 rg BT /F1 10 Tf 260 {y} Td ({_esc_pdf(k_val)}) Tj ET")
        y -= 18

    y -= 16
    p2.append(f"0.063 0.400 0.231 rg BT /F2 12 Tf 48 {y} Td (Detailed Breakdown) Tj ET")
    y -= 20
    # Table Header
    col_x = [48, 210, 340, 470]
    p2.append(f"0.92 0.94 0.97 rg 44 {y-4} 524 16 re f")
    for idx, h in enumerate(data["headers"][:4]):
        p2.append(f"0.055 0.169 0.361 rg BT /F2 9 Tf {col_x[idx]} {y} Td ({_esc_pdf(str(h)[:24])}) Tj ET")
    y -= 18

    for row in data["rows"][:18]:
        for idx, val in enumerate(row[:4]):
            p2.append(f"0.15 0.15 0.15 rg BT /F1 9 Tf {col_x[idx]} {y} Td ({_esc_pdf(str(val)[:24])}) Tj ET")
        y -= 16
        if y < 70:
            break

    p2.append("0.45 0.45 0.45 rg BT /F1 9 Tf 48 36 Td (SolarWind Insights | DWBI & HCI Academic Platform | Page 2 of 2) Tj ET")

    pdf_bytes = _build_pdf_bytes([p1, p2])
    with open(out_path, "wb") as f:
        f.write(pdf_bytes)
    return out_path, data


def export_report_csv(report_type: str, start_date: str, end_date: str, city: str, segment: str) -> str:
    data = _fetch_report_data(report_type, start_date, end_date, city, segment)
    os.makedirs(OUT_DIR, exist_ok=True)
    slug = report_type.lower().replace(" ", "_").replace("&", "and")
    out_csv = os.path.join(OUT_DIR, f"{slug}.csv")
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(data["headers"])
        w.writerows(data["rows"])
    return out_csv


if __name__ == "__main__":
    for rt in REPORT_TYPES:
        p, _ = generate_pdf_report(rt)
        print(f"[PDF OK] {rt} -> {p} ({os.path.getsize(p):,} bytes)")
