"""
Phase 5: Pakistan Solar & Energy Cost Optimization Engine
Uses real NASA POWER city solar radiation & temperature from the Kimball DW
to simulate hourly/daily energy balance, On-Grid vs Hybrid vs Off-Grid,
battery economics, and daytime load-shifting savings.
"""

import math
import os
import sqlite3
from typing import Dict, List

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB_PATH = os.path.join(BASE_DIR, "warehouse", "pakistan_energy_dw.db")


def get_city_solar_stats(city: str) -> Dict[str, float]:
    """Queries average daily GHI (kWh/m2/day) and ambient temp (C) from Kimball DW."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT AVG(r.allsky_ghi_kwh_m2_day), AVG(w.t2m_c)
        FROM Fact_Solar_Radiation r
        JOIN Fact_Weather w ON r.date_key = w.date_key AND r.location_key = w.location_key
        JOIN Dim_Location l ON r.location_key = l.location_key
        WHERE LOWER(l.city) = LOWER(?)
        """,
        (city,),
    )
    row = cur.fetchone()
    conn.close()
    if not row or row[0] is None:
        return {"avg_ghi_kwh_m2_day": 5.0, "avg_temp_c": 26.0}
    return {"avg_ghi_kwh_m2_day": round(row[0], 3), "avg_temp_c": round(row[1], 2)}


def get_tariff_for_disco(
    disco_code: str = "LESCO",
    consumer_category: str = "Domestic Unprotected (>300 kWh)",
    effective_date: str = None,
) -> Dict[str, object]:
    """
    Queries effective-dated tariff from Dim_Tariff + Dim_Distribution_Company.
    Falls back to clearly labeled provisional values if no matching record exists.
    """
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    if effective_date:
        cur.execute(
            """
            SELECT t.variable_rate_pkr_kwh, t.fixed_charge_pkr, t.export_rate_pkr_kwh,
                   t.effective_from, t.data_status
            FROM Dim_Tariff t
            JOIN Dim_Distribution_Company dc ON t.disco_key = dc.disco_key
            WHERE UPPER(dc.disco_code) = UPPER(?)
              AND t.consumer_category = ?
              AND t.effective_from <= ?
              AND (t.effective_to IS NULL OR t.effective_to >= ?)
            ORDER BY t.effective_from DESC LIMIT 1
            """,
            (disco_code, consumer_category, effective_date, effective_date),
        )
    else:
        cur.execute(
            """
            SELECT t.variable_rate_pkr_kwh, t.fixed_charge_pkr, t.export_rate_pkr_kwh,
                   t.effective_from, t.data_status
            FROM Dim_Tariff t
            JOIN Dim_Distribution_Company dc ON t.disco_key = dc.disco_key
            WHERE UPPER(dc.disco_code) = UPPER(?)
              AND t.consumer_category = ?
              AND t.is_current = 1
            ORDER BY t.effective_from DESC LIMIT 1
            """,
            (disco_code, consumer_category),
        )
    row = cur.fetchone()
    conn.close()
    if row:
        return {
            "disco_code": disco_code,
            "consumer_category": consumer_category,
            "variable_rate_pkr_kwh": row[0],
            "fixed_charge_pkr": row[1],
            "export_rate_pkr_kwh": row[2],
            "effective_from": row[3],
            "tariff_source": row[4],
            "missing_data_warning": None,
        }
    return {
        "disco_code": disco_code,
        "consumer_category": consumer_category,
        "variable_rate_pkr_kwh": 48.0,
        "fixed_charge_pkr": 1000.0,
        "export_rate_pkr_kwh": 22.5,
        "effective_from": "Provisional Fallback",
        "tariff_source": "Provisional Fallback (No matching verified NEPRA schedule)",
        "missing_data_warning": f"No tariff record found for {disco_code} / {consumer_category}; using provisional fallback.",
    }


def simulate_solar_system(
    city: str,
    monthly_consumption_kwh: float,
    capacity_kw: float,
    retail_tariff_pkr: float = 48.0,
    export_tariff_pkr: float = 22.5,
    fixed_charge_pkr: float = 1000.0,
    system_type: str = "On-Grid",
    battery_kwh: float = 0.0,
    daytime_load_share: float = 0.45,
    capex_per_kw_pkr: float = 115000.0,
    battery_cost_per_kwh_pkr: float = 75000.0,
    tax_rate_pct: float = 0.18,
    pv_degradation_pct: float = 0.005,
    annual_om_pct: float = 0.015,
) -> Dict[str, float]:
    """
    Simulates annual energy balance & financial return for a given solar capacity.
    Explicitly separates self-consumed energy (valued at retail_tariff_pkr)
    from exported energy (valued at export_tariff_pkr).
    """
    if monthly_consumption_kwh < 0 or capacity_kw < 0 or battery_kwh < 0:
        raise ValueError("Consumption, solar capacity, and battery capacity must be non-negative.")

    stats = get_city_solar_stats(city)
    avg_ghi = stats["avg_ghi_kwh_m2_day"]
    avg_temp = stats["avg_temp_c"]

    # Thermal derating & performance ratio (PR = 0.80 baseline)
    temp_derate = max(0.75, 1.0 - 0.003 * max(0.0, avg_temp - 25.0))
    pr = 0.80 * temp_derate

    annual_gen_kwh = capacity_kw * avg_ghi * 365.0 * pr
    annual_demand_kwh = monthly_consumption_kwh * 12.0

    # Base daytime demand coincidence
    daytime_demand_kwh = annual_demand_kwh * daytime_load_share
    direct_self_consumed = min(annual_gen_kwh, daytime_demand_kwh)
    surplus_after_day = max(0.0, annual_gen_kwh - direct_self_consumed)

    # Battery storage capture (85% usable DoD, 90% round-trip efficiency)
    battery_stored_kwh = 0.0
    battery_loss_kwh = 0.0
    if system_type in ("Hybrid", "Off-Grid") and battery_kwh > 0 and surplus_after_day > 0:
        max_annual_battery_throughput = battery_kwh * 0.85 * 365.0
        night_demand_kwh = annual_demand_kwh - direct_self_consumed
        battery_stored_kwh = min(surplus_after_day * 0.90, max_annual_battery_throughput, night_demand_kwh)
        battery_loss_kwh = battery_stored_kwh * (1.0 / 0.90 - 1.0)

    total_self_consumed = direct_self_consumed + battery_stored_kwh
    remaining_surplus = max(0.0, annual_gen_kwh - total_self_consumed - battery_loss_kwh)

    # Off-Grid cannot export to grid; surplus is curtailed
    exported_kwh = remaining_surplus if system_type in ("On-Grid", "Hybrid") else 0.0
    curtailed_kwh = 0.0 if system_type in ("On-Grid", "Hybrid") else remaining_surplus
    grid_import_kwh = max(0.0, annual_demand_kwh - total_self_consumed)

    bill_before_pkr = ((annual_demand_kwh * retail_tariff_pkr) + (12.0 * fixed_charge_pkr)) * (1.0 + tax_rate_pct)
    grid_import_cost = ((grid_import_kwh * retail_tariff_pkr) + (12.0 * fixed_charge_pkr)) * (1.0 + tax_rate_pct)
    bill_after_pkr = max(
        12.0 * fixed_charge_pkr * (1.0 + tax_rate_pct),
        grid_import_cost - (exported_kwh * export_tariff_pkr),
    )
    annual_savings_pkr = bill_before_pkr - bill_after_pkr

    pv_capex = capacity_kw * capex_per_kw_pkr
    batt_capex = battery_kwh * battery_cost_per_kwh_pkr
    capex_pkr = pv_capex + batt_capex
    annual_om_pkr = pv_capex * annual_om_pct
    net_y1_savings_pkr = annual_savings_pkr - annual_om_pkr
    payback_years = (capex_pkr / net_y1_savings_pkr) if net_y1_savings_pkr > 0 else 99.0

    # 15-year lifecycle net benefit with PV degradation, O&M, and Year-10 battery replacement
    cum_net_benefit = 0.0
    for yr in range(1, 16):
        yr_savings = annual_savings_pkr * ((1.0 - pv_degradation_pct) ** (yr - 1)) - annual_om_pkr
        if yr == 10 and batt_capex > 0:
            yr_savings -= batt_capex * 0.85  # Battery replacement provision
        cum_net_benefit += yr_savings
    roi_pct = ((cum_net_benefit - capex_pkr) / capex_pkr * 100.0) if capex_pkr > 0 else 0.0

    return {
        "city": city,
        "capacity_kw": capacity_kw,
        "system_type": system_type,
        "battery_kwh": battery_kwh,
        "annual_gen_kwh": round(annual_gen_kwh, 1),
        "self_consumed_kwh": round(total_self_consumed, 1),
        "exported_kwh": round(exported_kwh, 1),
        "curtailed_kwh": round(curtailed_kwh, 1),
        "battery_loss_kwh": round(battery_loss_kwh, 1),
        "grid_import_kwh": round(grid_import_kwh, 1),
        "capex_pkr": round(capex_pkr, 0),
        "bill_before_pkr": round(bill_before_pkr, 0),
        "bill_after_pkr": round(bill_after_pkr, 0),
        "annual_savings_pkr": round(net_y1_savings_pkr, 0),
        "payback_years": round(payback_years, 2),
        "roi_15yr_pct": round(roi_pct, 1),
        "data_status": "Modelled Estimate (NASA POWER GHI + Provisional Tariff/Market CapEx)",
    }


def compare_capacities(city: str, monthly_kwh: float, capacities: List[float] = None) -> List[Dict[str, float]]:
    if capacities is None:
        capacities = [3.0, 5.0, 10.0, 15.0, 20.0]
    return [simulate_solar_system(city, monthly_kwh, c) for c in capacities]


if __name__ == "__main__":
    print("=== Pakistan Solar Cost Optimization Demo (Lahore, 600 kWh/month) ===")
    for res in compare_capacities("Lahore", 600.0):
        print(
            f"  {res['capacity_kw']:4.1f} kW | Gen: {res['annual_gen_kwh']:7.0f} kWh | "
            f"CapEx: PKR {res['capex_pkr']:9,.0f} | Savings: PKR {res['annual_savings_pkr']:8,.0f}/yr | "
            f"Payback: {res['payback_years']:4.2f} yrs"
        )
