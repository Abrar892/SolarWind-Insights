# Business KPI Definitions & Testing Report

## 1. Executive & Company KPIs (`analytics/bi_engine.py`)
- **Total Revenue (PKR):** `SUM(Fact_Sales.line_subtotal_pkr)` (excluding sales tax).
- **Gross Profit (PKR):** `SUM(Fact_Sales.gross_profit_pkr)` (`line_subtotal_pkr - line_cogs_pkr`).
- **Gross Margin (%):** `(Gross Profit / Total Revenue) * 100`.
- **Cash Collected (PKR):** `SUM(Fact_Payments.amount_pkr)` (kept distinct from billed revenue).
- **Lead Conversion Rate (%):** `(Converted Leads / Total Leads) * 100`.
- **Net Operating Result (PKR):** `Gross Profit - SUM(Fact_Operating_Expense.amount_pkr)`.

## 2. Automated Test & Integrity Results (2026-12-06)
- **Command:** `python pakistan-energy-intelligence/tests/test_platform.py`
- **Result:** **19/19 tests passed (`OK` in 0.535s)**, covering warehouse integrity, foreign keys, Excel serial-to-ISO dates, merged-cell forward-fill, invoice/payment reconciliation, inventory movement/snapshot reconciliation, KPIs, exception detection, chronological revenue forecasting (`MAE`/`RMSE`), and solar optimizer energy balance.
- **SQLite Checks:** `PRAGMA integrity_check` = `ok`; `PRAGMA foreign_key_check` = `0 errors`.
- **Streamlit UI:** Upgraded to 8 enterprise pages with dark navy sidebar and light workspace; live rendering must be verified locally via `py -m streamlit run application/app.py`.
