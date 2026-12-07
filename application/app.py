"""
SolarWind Insights — Professional BI Dashboard, HCI Implementation & Report Centre
Enterprise 10-Page Streamlit + Plotly Application
"""

import datetime
import os
import sqlite3
import sys
import pandas as pd
import plotly.express as px
import streamlit as st

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)

from analytics.bi_engine import detect_exceptions, forecast_monthly_revenue_baseline, get_executive_kpis
from analytics.cost_optimization.optimizer import get_tariff_for_disco, simulate_solar_system
from analytics.report_generator import REPORT_TYPES, export_report_csv, generate_pdf_report

DB_PATH = os.path.join(BASE_DIR, "warehouse", "pakistan_energy_dw.db")

st.set_page_config(page_title="SolarWind Insights — Enterprise BI", layout="wide")

st.markdown(
    """
    <style>
    [data-testid="stSidebar"] { background-color: #0E2B5C; color: #FFFFFF; }
    [data-testid="stSidebar"] * { color: #FFFFFF !important; }
    .stMetric { background-color: #FFFFFF; border-left: 4px solid #10663B; padding: 10px; border-radius: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def query_df(sql: str, params: tuple = ()) -> pd.DataFrame:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


# -----------------------------------------------------------------------------
# SIDEBAR NAVIGATION & GLOBAL FILTERS (HCI: Visibility, Control, Error Prevention)
# -----------------------------------------------------------------------------
st.sidebar.title("SolarWind Insights")
st.sidebar.caption("Pakistan Solar Company BI & Energy Market Platform")

page = st.sidebar.radio(
    "Navigation",
    [
        "1. Executive Overview",
        "2. Sales & Customer Intelligence",
        "3. Financial Intelligence",
        "4. Project & Installation",
        "5. Solar Asset Performance",
        "6. Procurement & Inventory",
        "7. Pakistan Energy Market",
        "8. Advanced Analytics",
        "9. Reports & Exports Centre",
        "10. Data Quality & Help",
    ],
)

st.sidebar.markdown("---")
st.sidebar.subheader("Global Filters")
if st.sidebar.button("Reset All Filters"):
    st.session_state["g_start"] = datetime.date(2024, 1, 1)
    st.session_state["g_end"] = datetime.date(2026, 12, 31)
    st.session_state["g_prov"] = "All"
    st.session_state["g_city"] = "All"
    st.session_state["g_seg"] = "All"

g_start = st.sidebar.date_input("Start Date", value=datetime.date(2024, 1, 1), key="g_start")
g_end = st.sidebar.date_input("End Date", value=datetime.date(2026, 12, 31), key="g_end")
provinces = ["All"] + query_df("SELECT DISTINCT province FROM Dim_Customer ORDER BY province")["province"].tolist()
g_prov = st.sidebar.selectbox("Province", provinces, key="g_prov")
cities = ["All"] + query_df("SELECT DISTINCT city FROM Dim_Customer ORDER BY city")["city"].tolist()
g_city = st.sidebar.selectbox("City", cities, key="g_city")
segments = ["All"] + query_df("SELECT DISTINCT segment FROM Dim_Customer ORDER BY segment")["segment"].tolist()
g_seg = st.sidebar.selectbox("Customer Segment", segments, key="g_seg")

if g_start > g_end:
    st.error("Invalid Date Range: Start Date cannot be after End Date. Please adjust Global Filters.")
    st.stop()

start_str, end_str = g_start.strftime("%Y-%m-%d"), g_end.strftime("%Y-%m-%d")
st.caption(f"**Active Filters:** Period `{start_str}` to `{end_str}` | Province: `{g_prov}` | City: `{g_city}` | Segment: `{g_seg}`")


def cust_filter_sql(alias: str = "c") -> tuple:
    clauses, params = [], []
    if g_prov != "All":
        clauses.append(f"{alias}.province = ?")
        params.append(g_prov)
    if g_city != "All":
        clauses.append(f"{alias}.city = ?")
        params.append(g_city)
    if g_seg != "All":
        clauses.append(f"{alias}.segment = ?")
        params.append(g_seg)
    return (" AND " + " AND ".join(clauses)) if clauses else "", tuple(params)


# =============================================================================
# 1. EXECUTIVE OVERVIEW
# =============================================================================
if page == "1. Executive Overview":
    st.title("Executive Business Overview")
    st.info("Scope: Synthetic Demonstration Company Warehouse (`SolarWind Pakistan Energy Solutions`).")
    c_sql, c_par = cust_filter_sql("c")
    df_kpi = query_df(
        f"SELECT COALESCE(SUM(s.line_subtotal_pkr),0) AS rev, COALESCE(SUM(s.gross_profit_pkr),0) AS gp, "
        f"COUNT(DISTINCT s.sales_order_id) AS orders "
        f"FROM Fact_Sales s JOIN Dim_Customer c ON s.customer_key = c.customer_key "
        f"WHERE s.order_date BETWEEN ? AND ? {c_sql}",
        (start_str, end_str) + c_par,
    )
    rev, gp, orders = float(df_kpi.iloc[0]["rev"]), float(df_kpi.iloc[0]["gp"]), int(df_kpi.iloc[0]["orders"])
    margin = (gp / rev * 100.0) if rev > 0 else 0.0
    cash = float(query_df(
        f"SELECT COALESCE(SUM(p.amount_pkr),0) AS cash FROM Fact_Payments p JOIN Dim_Customer c ON p.customer_key = c.customer_key "
        f"WHERE p.payment_date BETWEEN ? AND ? {c_sql}",
        (start_str, end_str) + c_par,
    ).iloc[0]["cash"])

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Filtered Revenue (PKR)", f"{rev/1e6:,.2f} M", help="Sum of line_subtotal_pkr excluding sales tax")
    k2.metric("Gross Profit (PKR)", f"{gp/1e6:,.2f} M", f"{margin:.1f}% Margin")
    k3.metric("Cash Collected (PKR)", f"{cash/1e6:,.2f} M")
    k4.metric("Sales Orders", f"{orders:,}")

    df_rev = query_df(
        f"SELECT substr(s.order_date, 1, 7) AS Month, SUM(s.line_subtotal_pkr)/1e6 AS Revenue_M, SUM(s.gross_profit_pkr)/1e6 AS GP_M "
        f"FROM Fact_Sales s JOIN Dim_Customer c ON s.customer_key = c.customer_key "
        f"WHERE s.order_date BETWEEN ? AND ? {c_sql} GROUP BY Month ORDER BY Month",
        (start_str, end_str) + c_par,
    )
    if df_rev.empty:
        st.warning("No sales records match the current filter selection.")
    else:
        st.plotly_chart(px.line(df_rev, x="Month", y=["Revenue_M", "GP_M"], markers=True, title="Monthly Revenue & Gross Profit (PKR Millions)"), width="stretch")

    alerts = detect_exceptions()
    st.subheader("Automated Business Alerts")
    st.dataframe(pd.DataFrame(alerts[:8]), width="stretch")

# =============================================================================
# 2. SALES & CUSTOMER INTELLIGENCE
# =============================================================================
elif page == "2. Sales & Customer Intelligence":
    st.title("Sales & Customer Intelligence")
    c_sql, c_par = cust_filter_sql("c")
    col1, col2 = st.columns(2)
    df_leads = query_df(
        f"SELECT l.lead_source AS Source, l.status AS Status, COUNT(*) AS Count "
        f"FROM Fact_Customer_Leads l JOIN Dim_Customer c ON l.customer_key = c.customer_key "
        f"WHERE l.created_date BETWEEN ? AND ? {c_sql} GROUP BY Source, Status",
        (start_str, end_str) + c_par,
    )
    if not df_leads.empty:
        col1.plotly_chart(px.bar(df_leads, x="Source", y="Count", color="Status", barmode="stack", title="Lead Conversion Funnel"), width="stretch")

    df_emp = query_df(
        f"SELECT e.employee_name AS Salesperson, SUM(s.line_subtotal_pkr)/1e6 AS Revenue_M "
        f"FROM Fact_Sales s JOIN Dim_Employee e ON s.employee_key = e.employee_key "
        f"JOIN Dim_Customer c ON s.customer_key = c.customer_key "
        f"WHERE s.order_date BETWEEN ? AND ? {c_sql} GROUP BY e.employee_name ORDER BY Revenue_M DESC LIMIT 10",
        (start_str, end_str) + c_par,
    )
    if not df_emp.empty:
        col2.plotly_chart(px.bar(df_emp, x="Salesperson", y="Revenue_M", title="Top Salespeople (PKR Millions)"), width="stretch")

    st.subheader("Searchable Customer Drill-Down")
    search = st.text_input("Search Customer Name or ID")
    df_cust = query_df(
        f"SELECT c.customer_id, c.customer_name, c.segment, c.city, c.province, COALESCE(SUM(s.line_total_pkr),0) AS Total_Billed_PKR "
        f"FROM Dim_Customer c LEFT JOIN Fact_Sales s ON c.customer_key = s.customer_key "
        f"WHERE 1=1 {c_sql} GROUP BY c.customer_id, c.customer_name, c.segment, c.city, c.province ORDER BY Total_Billed_PKR DESC LIMIT 100",
        c_par,
    )
    if search:
        df_cust = df_cust[df_cust["customer_name"].str.contains(search, case=False) | df_cust["customer_id"].str.contains(search, case=False)]
    st.dataframe(df_cust, width="stretch")

# =============================================================================
# 3. FINANCIAL INTELLIGENCE
# =============================================================================
elif page == "3. Financial Intelligence":
    st.title("Financial Intelligence (Synthetic Company Accounts)")
    kpis = get_executive_kpis()
    f1, f2, f3, f4 = st.columns(4)
    f1.metric("Total Revenue (PKR)", f"{kpis['total_revenue_pkr']/1e6:,.2f} M")
    f2.metric("COGS (PKR)", f"{kpis['total_cogs_pkr']/1e6:,.2f} M")
    f3.metric("Operating Expenses (PKR)", f"{kpis['operating_expenses_pkr']/1e6:,.2f} M")
    f4.metric("Net Operating Result", f"{kpis['net_operating_result_pkr']/1e6:,.2f} M")

    col_a, col_b = st.columns(2)
    df_seg = query_df(
        "SELECT c.segment AS Segment, SUM(s.line_subtotal_pkr)/1e6 AS Revenue_M, SUM(s.gross_profit_pkr)/1e6 AS Gross_Profit_M "
        "FROM Fact_Sales s JOIN Dim_Customer c ON s.customer_key = c.customer_key GROUP BY c.segment"
    )
    col_a.plotly_chart(px.bar(df_seg, x="Segment", y=["Revenue_M", "Gross_Profit_M"], barmode="group", title="Profitability by Customer Segment"), width="stretch")

    df_opex = query_df("SELECT expense_category AS Category, SUM(amount_pkr)/1e6 AS Amount_M FROM Fact_Operating_Expense GROUP BY Category")
    col_b.plotly_chart(px.pie(df_opex, names="Category", values="Amount_M", title="Operating Expense Breakdown"), width="stretch")

    st.subheader("Accounts Receivable & Invoice Status")
    df_ar = query_df(
        "SELECT s.invoice_id, c.customer_name, c.city, SUM(s.line_total_pkr) AS Billed_PKR, "
        "COALESCE((SELECT SUM(p.amount_pkr) FROM Fact_Payments p WHERE p.invoice_id = s.invoice_id), 0) AS Paid_PKR "
        "FROM Fact_Sales s JOIN Dim_Customer c ON s.customer_key = c.customer_key "
        "GROUP BY s.invoice_id, c.customer_name, c.city HAVING Billed_PKR > Paid_PKR LIMIT 30"
    )
    if not df_ar.empty:
        df_ar["Outstanding_PKR"] = df_ar["Billed_PKR"] - df_ar["Paid_PKR"]
    st.dataframe(df_ar, width="stretch")

# =============================================================================
# 4. PROJECT & INSTALLATION
# =============================================================================
elif page == "4. Project & Installation":
    st.title("Project & Installation Management")
    c1, c2 = st.columns(2)
    df_prj = query_df("SELECT status AS Status, COUNT(*) AS Projects, SUM(capacity_kw) AS Capacity_kW FROM Dim_Project GROUP BY status")
    c1.plotly_chart(px.bar(df_prj, x="Status", y="Projects", color="Status", title="Projects by Status"), width="stretch")
    df_crew = query_df("SELECT p.crew_id AS Crew, SUM(i.is_delayed) AS Delayed_Milestones FROM Fact_Installation i JOIN Dim_Project p ON i.project_key = p.project_key GROUP BY p.crew_id")
    c2.plotly_chart(px.bar(df_crew, x="Crew", y="Delayed_Milestones", title="Delayed Milestones by Crew"), width="stretch")

    st.subheader("Project Cost Variance Drill-Down")
    st.dataframe(query_df("SELECT pr.project_id, pr.city, pr.capacity_kw, pc.planned_cost_pkr, pc.actual_cost_pkr, pc.cost_variance_pkr FROM Fact_Project_Cost pc JOIN Dim_Project pr ON pc.project_key = pr.project_key ORDER BY pc.cost_variance_pkr DESC LIMIT 30"), width="stretch")

# =============================================================================
# 5. SOLAR ASSET PERFORMANCE
# =============================================================================
elif page == "5. Solar Asset Performance":
    st.title("Solar Asset Performance (Synthetic Demo Telemetry)")
    st.warning("Synthetic Demo Telemetry — not live SCADA or Wattey client measurements.")
    c1, c2 = st.columns(2)
    df_perf = query_df("SELECT i.asset_id, i.brand, ROUND(AVG(p.actual_kwh),2) AS Actual_kWh, ROUND(AVG(p.expected_kwh),2) AS Expected_kWh, ROUND(AVG(p.availability_pct),2) AS Avail_Pct FROM Fact_Inverter_Performance p JOIN Dim_Inverter i ON p.inverter_key = i.inverter_key GROUP BY i.asset_id, i.brand ORDER BY (AVG(p.actual_kwh)/AVG(p.expected_kwh)) ASC LIMIT 15")
    c1.plotly_chart(px.bar(df_perf, x="asset_id", y=["Actual_kWh", "Expected_kWh"], barmode="group", title="Underperforming Assets (Actual vs Expected)"), width="stretch")
    df_faults = query_df("SELECT fault_category AS Fault, COUNT(*) AS Work_Orders, SUM(total_cost_pkr) AS Cost_PKR FROM Fact_Maintenance GROUP BY fault_category ORDER BY Work_Orders DESC")
    c2.plotly_chart(px.bar(df_faults, x="Fault", y="Work_Orders", title="Fault Frequency Pareto"), width="stretch")
    st.dataframe(df_perf, width="stretch")

# =============================================================================
# 6. PROCUREMENT & INVENTORY
# =============================================================================
elif page == "6. Procurement & Inventory":
    st.title("Procurement & Inventory Intelligence")
    df_inv = query_df("SELECT p.product_name, p.category, s.on_hand_qty, s.reorder_level, s.inventory_value_pkr FROM Fact_Inventory_Snapshot s JOIN Dim_Product p ON s.product_key = p.product_key ORDER BY s.inventory_value_pkr DESC")
    st.plotly_chart(px.bar(df_inv, x="product_name", y="inventory_value_pkr", color="category", title="Inventory Valuation by Product (PKR)"), width="stretch")
    st.dataframe(df_inv, width="stretch")
    st.subheader("Supplier Procurement Spend")
    st.dataframe(query_df("SELECT sup.supplier_name, COUNT(DISTINCT pr.po_id) AS Orders, SUM(pr.line_total_pkr) AS Spend_PKR, sup.lead_time_days FROM Fact_Procurement pr JOIN Dim_Supplier sup ON pr.supplier_key = sup.supplier_key GROUP BY sup.supplier_name, sup.lead_time_days ORDER BY Spend_PKR DESC"), width="stretch")

# =============================================================================
# 7. PAKISTAN ENERGY MARKET
# =============================================================================
elif page == "7. Pakistan Energy Market":
    st.title("Pakistan Energy Market, Tariffs & Solar Cost Optimizer")
    t1, t2, t3, t4 = st.tabs(["SBP Generation & EDGAR CO2", "NASA POWER Solar Potential", "NEPRA Tariffs & Documents", "Solar Investment & Cost Optimizer"])
    with t1:
        df_gen = query_df("SELECT d.year, e.category, SUM(f.generation_gwh) AS generation_gwh FROM Fact_Energy_Generation f JOIN Dim_Date d ON f.date_key = d.date_key JOIN Dim_Energy_Source e ON f.energy_source_key = e.energy_source_key WHERE e.category IN ('Renewable', 'Non-Renewable') GROUP BY d.year, e.category")
        st.plotly_chart(px.bar(df_gen, x="year", y="generation_gwh", color="category", barmode="stack", title="Pakistan Electricity Generation (SBP Official, GWh)"), width="stretch")
        df_co2 = query_df("SELECT year, fossil_co2_mt FROM Fact_Emissions ORDER BY year")
        st.plotly_chart(px.line(df_co2, x="year", y="fossil_co2_mt", title="Pakistan Fossil CO2 Emissions (EC JRC EDGAR, Mt/yr)"), width="stretch")
    with t2:
        df_sol = query_df("SELECT l.city, d.season_pakistan, AVG(r.allsky_ghi_kwh_m2_day) AS avg_ghi FROM Fact_Solar_Radiation r JOIN Dim_Location l ON r.location_key = l.location_key JOIN Dim_Date d ON r.date_key = d.date_key GROUP BY l.city, d.season_pakistan")
        st.plotly_chart(px.bar(df_sol, x="city", y="avg_ghi", color="season_pakistan", barmode="group", title="Average Daily GHI (NASA POWER Satellite/Reanalysis)"), width="stretch")
    with t3:
        c_d, c_c = st.columns(2)
        sel_disco = c_d.selectbox("DISCO", ["LESCO", "IESCO", "KE", "FESCO", "MEPCO", "PESCO", "QESCO"])
        sel_cat = c_c.selectbox("Category", ["Domestic Unprotected (>300 kWh)", "Commercial (A-2)"])
        t_info = get_tariff_for_disco(sel_disco, sel_cat)
        st.warning(t_info["missing_data_warning"]) if t_info["missing_data_warning"] else st.info(f"Source: {t_info['tariff_source']} | Effective: {t_info['effective_from']}")
        st.dataframe(query_df("SELECT source_document_id, bronze_category, document_class, document_status, original_filename FROM Dim_Regulatory_Document ORDER BY bronze_category"), width="stretch")
    with t4:
        sc1, sc2, sc3 = st.columns(3)
        sim_city = sc1.selectbox("City (Optimizer)", ["Lahore", "Karachi", "Islamabad", "Faisalabad", "Multan", "Peshawar", "Quetta"])
        sim_kwh = sc2.number_input("Monthly Consumption (kWh)", 100, 10000, 600, 50)
        sim_rate = sc3.number_input("Retail Tariff (PKR/kWh)", 10.0, 100.0, 48.0, 1.0)
        day_share = st.slider("Daytime Load Share (%)", 20, 85, 45) / 100.0
        st.dataframe(pd.DataFrame([simulate_solar_system(sim_city, sim_kwh, cap, retail_tariff_pkr=sim_rate, daytime_load_share=day_share) for cap in [3, 5, 10, 15, 20]]), width="stretch")

# =============================================================================
# 8. ADVANCED ANALYTICS
# =============================================================================
elif page == "8. Advanced Analytics":
    st.title("Advanced Analytics: Exceptions, Forecasting & What-If")
    st.dataframe(pd.DataFrame(detect_exceptions()), width="stretch")
    fc = forecast_monthly_revenue_baseline()
    if fc.get("status") == "evaluated":
        m1, m2, m3 = st.columns(3)
        m1.metric("Test MAE (PKR)", f"{fc['mae_pkr']/1e6:,.2f} M")
        m2.metric("Test RMSE (PKR)", f"{fc['rmse_pkr']/1e6:,.2f} M")
        m3.metric("Next-Month Forecast", f"{fc['next_month_forecast_pkr']/1e6:,.2f} M")
    price_chg = st.slider("Procurement Cost Sensitivity (%)", -20, 20, 0)
    kpis = get_executive_kpis()
    adj_gp = kpis["total_revenue_pkr"] - (kpis["total_cogs_pkr"] * (1.0 + price_chg / 100.0))
    st.metric("Simulated Gross Profit", f"{adj_gp/1e6:,.2f} M")

# =============================================================================
# 9. REPORTS & EXPORTS CENTRE
# =============================================================================
elif page == "9. Reports & Exports Centre":
    st.title("Reports & Exports Centre")
    st.write("Generate branded multi-page PDF reports and CSV extracts filtered by your current Global Filters.")
    rep_type = st.selectbox("Select Report Type", REPORT_TYPES)
    if st.button("Generate PDF & CSV Report"):
        try:
            pdf_path, rep_data = generate_pdf_report(rep_type, start_str, end_str, g_city, g_seg)
            csv_path = export_report_csv(rep_type, start_str, end_str, g_city, g_seg)
            st.success(f"Report generated successfully: `{os.path.basename(pdf_path)}`")
            with open(pdf_path, "rb") as pf:
                st.download_button("Download PDF Report", data=pf.read(), file_name=os.path.basename(pdf_path), mime="application/pdf")
            with open(csv_path, "rb") as cf:
                st.download_button("Download CSV Data", data=cf.read(), file_name=os.path.basename(csv_path), mime="text/csv")
            st.subheader("Report Data Preview")
            st.dataframe(pd.DataFrame(rep_data["rows"], columns=rep_data["headers"]), width="stretch")
        except Exception as exc:
            st.error(f"Report generation failed: {exc}")

# =============================================================================
# 10. DATA QUALITY & HELP
# =============================================================================
elif page == "10. Data Quality & Help":
    st.title("Data Engineering, Quality & Help Documentation")
    st.dataframe(query_df("SELECT * FROM Dim_Data_Source"), width="stretch")
    tables = query_df("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")["name"].tolist()
    st.table(pd.DataFrame([{"Table": t, "Row Count": int(query_df(f'SELECT COUNT(*) AS n FROM "{t}"').iloc[0]["n"])} for t in tables if not t.startswith("sqlite_")]))
    with st.expander("Help & KPI Methodology"):
        st.markdown(
            "- **Gross Profit:** `line_subtotal_pkr - line_cogs_pkr` (excludes sales tax).\n"
            "- **Cash Collected:** Actual payments in `Fact_Payments` (distinct from billed revenue).\n"
            "- **Real vs. Synthetic:** NASA POWER, SBP, EDGAR, and NEPRA are external/official sources; CRM/ERP/Inverter telemetry are synthetic demo records.\n"
            "- **Microsoft Fabric:** Proposed future cloud architecture only (not currently integrated)."
        )
