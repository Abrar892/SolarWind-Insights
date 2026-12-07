"""
Phase 7-9: Enterprise BI KPIs, Exception Detection, Time-Series Forecasting & Prescriptive Engine
Queries warehouse/pakistan_energy_dw.db (never modifying historical data).
Provides descriptive, diagnostic, predictive (time-split MAE/RMSE), and prescriptive analytics.
"""

import math
import os
import sqlite3
from typing import Dict, List

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "warehouse", "pakistan_energy_dw.db")


def get_executive_kpis() -> Dict[str, float]:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    cur = conn.cursor()
    rev, tax, cogs, gp = cur.execute(
        "SELECT COALESCE(SUM(line_subtotal_pkr),0), COALESCE(SUM(line_tax_pkr),0), "
        "COALESCE(SUM(line_cogs_pkr),0), COALESCE(SUM(gross_profit_pkr),0) FROM Fact_Sales"
    ).fetchone()
    cash_collected = cur.execute("SELECT COALESCE(SUM(amount_pkr),0) FROM Fact_Payments").fetchone()[0]
    opex = cur.execute("SELECT COALESCE(SUM(amount_pkr),0) FROM Fact_Operating_Expense").fetchone()[0]
    customers = cur.execute("SELECT COUNT(*) FROM Dim_Customer").fetchone()[0]
    leads_total, leads_conv = cur.execute(
        "SELECT COUNT(*), SUM(CASE WHEN status='Converted' THEN 1 ELSE 0 END) FROM Fact_Customer_Leads"
    ).fetchone()
    prj_done, cap_kw = cur.execute(
        "SELECT COUNT(*), COALESCE(SUM(capacity_kw),0) FROM Dim_Project WHERE status='Completed'"
    ).fetchone()
    conn.close()
    margin = (gp / rev * 100.0) if rev > 0 else 0.0
    conv_rate = (leads_conv / leads_total * 100.0) if leads_total > 0 else 0.0
    return {
        "total_revenue_pkr": round(rev, 2),
        "total_tax_pkr": round(tax, 2),
        "total_cogs_pkr": round(cogs, 2),
        "gross_profit_pkr": round(gp, 2),
        "gross_margin_pct": round(margin, 2),
        "operating_expenses_pkr": round(opex, 2),
        "net_operating_result_pkr": round(gp - opex, 2),
        "cash_collected_pkr": round(cash_collected, 2),
        "total_customers": customers,
        "total_leads": leads_total,
        "conversion_rate_pct": round(conv_rate, 2),
        "completed_projects": prj_done,
        "installed_capacity_kw": round(cap_kw, 1),
    }


def detect_exceptions() -> List[Dict[str, object]]:
    """Rule-based exception engine returning structured alerts with severity & action."""
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    cur = conn.cursor()
    alerts = []

    # 1. Low Inventory
    for pname, qty, r_lvl in cur.execute(
        "SELECT p.product_name, s.on_hand_qty, s.reorder_level "
        "FROM Fact_Inventory_Snapshot s JOIN Dim_Product p ON s.product_key = p.product_key "
        "WHERE s.on_hand_qty < s.reorder_level"
    ).fetchall():
        alerts.append({
            "severity": "HIGH", "metric": "Inventory Stock", "entity": pname,
            "observed": qty, "threshold": r_lvl,
            "explanation": f"Stock ({qty:.0f}) below reorder level ({r_lvl:.0f}).",
            "action": f"Issue Purchase Order for at least {int(r_lvl * 2 - qty)} units.",
        })

    # 2. Underperforming Solar Assets (<80% expected ratio)
    for aid, ratio in cur.execute(
        "SELECT i.asset_id, AVG(p.actual_kwh / NULLIF(p.expected_kwh, 0)) AS perf_ratio "
        "FROM Fact_Inverter_Performance p JOIN Dim_Inverter i ON p.inverter_key = i.inverter_key "
        "GROUP BY i.asset_id HAVING perf_ratio < 0.80 LIMIT 10"
    ).fetchall():
        alerts.append({
            "severity": "HIGH", "metric": "Asset Performance Ratio", "entity": aid,
            "observed": round(ratio * 100, 1), "threshold": 80.0,
            "explanation": f"30-day actual/expected ratio is {ratio*100:.1f}% (< 80%).",
            "action": "Dispatch O&M technician for string IV-curve & soiling inspection.",
        })

    # 3. Projects Over Budget (>10% variance)
    for pid, var_pkr in cur.execute(
        "SELECT pr.project_id, pc.cost_variance_pkr FROM Fact_Project_Cost pc "
        "JOIN Dim_Project pr ON pc.project_key = pr.project_key "
        "WHERE pc.cost_variance_pkr > pc.planned_cost_pkr * 0.10 LIMIT 5"
    ).fetchall():
        alerts.append({
            "severity": "MEDIUM", "metric": "Project Cost Variance (PKR)", "entity": pid,
            "observed": round(var_pkr, 0), "threshold": 0.0,
            "explanation": f"Actual cost exceeded planned COGS by PKR {var_pkr:,.0f}.",
            "action": "Review crew overtime and unplanned civil/mounting expenses.",
        })

    conn.close()
    return alerts


def forecast_monthly_revenue_baseline() -> Dict[str, object]:
    """
    Lightweight 3-month moving-average forecast on monthly company revenue
    using strict chronological 80/20 train/test split (no random shuffling).
    """
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    rows = conn.execute(
        "SELECT substr(order_date, 1, 7) AS ym, SUM(line_subtotal_pkr) "
        "FROM Fact_Sales GROUP BY ym ORDER BY ym"
    ).fetchall()
    conn.close()

    if len(rows) < 8:
        return {"status": "insufficient_history", "months": len(rows)}

    split = int(len(rows) * 0.8)
    train = [r[1] for r in rows[:split]]
    test = [r[1] for r in rows[split:]]
    preds = []
    history = list(train)
    for actual in test:
        ma3 = sum(history[-3:]) / 3.0
        preds.append(ma3)
        history.append(actual)

    mae = sum(abs(a - p) for a, p in zip(test, preds)) / len(test)
    rmse = math.sqrt(sum((a - p) ** 2 for a, p in zip(test, preds)) / len(test))
    next_month_pred = sum(history[-3:]) / 3.0
    return {
        "status": "evaluated",
        "train_months": len(train),
        "test_months": len(test),
        "mae_pkr": round(mae, 2),
        "rmse_pkr": round(rmse, 2),
        "next_month_forecast_pkr": round(next_month_pred, 2),
        "series": rows,
    }


if __name__ == "__main__":
    print("Executive KPIs:", get_executive_kpis())
    print("Exceptions detected:", len(detect_exceptions()))
    print("Revenue Forecast:", {k: v for k, v in forecast_monthly_revenue_baseline().items() if k != "series"})
