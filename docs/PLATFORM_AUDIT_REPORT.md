# Platform Technical & Data-Quality Audit Report

**Audit Date:** 2026-12-02  
**Audited Scope:** `pakistan-energy-intelligence/` (Phase 1–7 Initial Implementation)  
**Verdict:** **Functional Prototype — Not Yet Production-Ready** (requires EDGAR integration, NEPRA SRO ingestion, and financial model enhancements listed below).

---

## 1. What Works
- **Bronze Layer (`data/raw/`):** Immutable raw JSONs preserved for NASA POWER (7 cities, 2019–2024, ~323 KB each) and World Bank (6 indicators, 2000–2024, ~9 KB each) with `collection_log.json` provenance.
- **Silver & Gold Layers:** `silver_nasa_power_daily.csv` (15,344 rows, `-999` sentinels converted to null, 0 negative irradiance), `gold_pakistan_generation_monthly.csv` (1,872 rows, 0 duplicates), `gold_pakistan_world_bank_annual.csv` (150 rows).
- **Kimball Data Warehouse (`warehouse/pakistan_energy_dw.db`):** 0 foreign key violations (`PRAGMA foreign_key_check`), clean star schema with `Dim_Date` (2,270 rows), `Dim_Location` (7), `Dim_Energy_Source` (13), `Dim_Tariff` (4 provisional), `Fact_Solar_Radiation` (15,344), `Fact_Weather` (15,344), and `Fact_Energy_Generation` (1,872).
- **SARIMA Separation:** `forecast_15_years.csv` is isolated in `research/repository_b/DATASET/` and **not** mixed with historical observations.

## 2. What is Incomplete / Missing
- **EDGAR CO2 Integration:** `EDGAR_CO2.xlsx` is downloaded in `research/repository_b/DATASET/` but **not yet transformed into Gold or loaded into `Fact_Emissions`**.
- **Uncollected Sources:** `data/raw/nepra/`, `pmd/`, `irena/`, `global_energy_monitor/`, `pbs/`, and `equipment_prices/` are currently empty.
- **Streamlit Live Execution:** `streamlit` and `plotly` are not installed in the local MSYS2 Python environment, so `application/app.py` was audited statically rather than executed live.

## 3. Critical Calculation Issues Found in `optimizer.py`
1. **Missing Taxes/Surcharges:** `bill_before_pkr` and `bill_after_pkr` omitted applicable electricity taxes/duties on grid imports.
2. **Missing O&M and Degradation in 15-Year ROI:** `roi_15yr_pct` multiplied Year-1 savings by 15 without accounting for annual PV degradation (0.5%/yr), annual O&M (1.5% of CapEx), or battery replacement (Year 10).
3. **Unlabeled Market Estimates:** `capex_per_kw_pkr` and `battery_cost_per_kwh_pkr` were not explicitly labeled as `Provisional/Market Estimate` in the returned dictionary.

## 5. Final Verification Results (2026-12-02)
- **Python Interpreter Used:** `C:\msys64\ucrt64\bin\python.exe` (Python 3.x with `sqlite3`, `unittest`). Note: `py.exe` was inaccessible in the sandboxed shell and `streamlit`/`plotly` are not installed in the MSYS2 environment, so `application/app.py` was verified statically and updated to replace deprecated `use_container_width=True` with `width="stretch"`.
- **Automated Test Suite (`tests/test_platform.py`):** **12/12 tests passed (`OK` in 0.275s)**, covering warehouse population, foreign keys, non-negative radiation, zero generation, zero consumption, battery efficiency & energy balance, Off-Grid curtailment, 18% provisional tax, degradation/O&M ROI, and negative input validation.
- **Independent Numerical Verification (Lahore, 600 kWh/mo, 5.0 kW PV, 48 PKR/kWh retail, 22.5 PKR/kWh export, 18% provisional tax):**
  - **On-Grid (0 kWh battery):** Gen = `6,964.2 kWh` (`3,240.0` self-consumed + `3,724.2` exported); CapEx = `PKR 575,000`; Net Y1 Savings = `PKR 258,683`; Payback = `2.22 yrs`; 15-yr ROI = `550.9%`.
  - **Hybrid (5 kWh battery):** Gen = `6,964.2 kWh` (`4,791.2` self-consumed + `2,000.6` exported + `172.4` battery loss); CapEx = `PKR 950,000`; Net Y1 Savings = `PKR 307,765`; Payback = `3.09 yrs`; 15-yr ROI = `335.3%`.
  - **Off-Grid (5 kWh battery):** Gen = `6,964.2 kWh` (`4,791.2` self-consumed + `0.0` exported + `2,000.6` curtailed + `172.4` battery loss); CapEx = `PKR 950,000`; Net Y1 Savings = `PKR 262,751`; Payback = `3.62 yrs`; 15-yr ROI = `266.6%`.

