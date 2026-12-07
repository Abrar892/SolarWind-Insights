# Final Independent Evaluation — Pakistan Solar & Energy Cost Intelligence Platform

**Evaluation Date:** 2026-12-02  
**Evaluated Project:** `C:\Users\User\Desktop\DWIB\pakistan-energy-intelligence`  
**Evaluator Role:** Senior Data Engineering Architect, DWBI Evaluator & Software Quality Auditor  
**Audit Mode:** Strictly Read-Only (No code, datasets, schemas, or configurations were modified)

---

## 1. Executive Summary

The **Pakistan Solar & Energy Cost Intelligence Platform** implements a functional **Lakehouse Medallion Architecture (Bronze → Silver → Gold)** feeding a **Kimball Dimensional Data Warehouse** in SQLite (`warehouse/pakistan_energy_dw.db`), paired with a Python solar/cost optimization engine (`analytics/cost_optimization/optimizer.py`) and a 6-tab Streamlit dashboard (`application/app.py`).

Independent verification confirms that core NASA POWER (7 cities, 15,344 rows), State Bank of Pakistan (1,872 rows), EDGAR CO2 (54 rows), and World Bank (150 rows) pipelines are genuinely populated, foreign-key clean, and tested (**14/14 unit tests passing**). However, **independent inspection uncovered several critical gaps** in the NEPRA integration and dashboard verification:
1. NEPRA Excel-derived Gold CSVs and `Fact_Hourly_Market_Price` still store **unconverted Excel serial date integers** (e.g., `45992`) rather than ISO `YYYY-MM-DD` dates, and `gold_nepra_benefitted_consumption.csv` has **merged-cell blank `Month` values**.
2. `Fact_Tariff_Adjustment` only captured numeric `extracted_rate_pkr_per_kwh` for **4 of 13** records (`2/6` FCA, `1/1` MFPA, `1/6` QTA) due to `zlib`-only PDF parsing.
3. `Dim_Tariff` still contains **4 provisional/documented rows** rather than parsed slab-by-slab schedules from `IESCO.pdf`, `LESCO.pdf`, etc.
4. **Live Streamlit execution is Unverified** in this environment (`streamlit` and `plotly` are missing in `C:\msys64\ucrt64\bin\python.exe`, and `py.exe` is inaccessible in the sandboxed shell).

---

## 2. Overall Prototype Maturity Assessment

| Component / Subsystem | Maturity Category | Evidence & Justification |
| :--- | :--- | :--- |
| **Lakehouse Bronze Preservation** | **Complete and verified** | Raw NASA POWER, World Bank, Repo B, and 97 NEPRA files preserved untouched with SHA-256 hashes. |
| **NASA POWER, SBP & EDGAR Pipelines** | **Complete and verified** | Cleaned into Silver/Gold CSVs and loaded into Kimball DW with 0 FK errors (`PRAGMA integrity_check = ok`). |
| **NEPRA Document Inventory & Classification** | **Complete and verified** | 97 unique files hashed, classified into 6 Bronze categories, and loaded into `Dim_Regulatory_Document`. |
| **NEPRA Excel & PDF Extraction** | **Partially implemented** | 554,736 plant rows and 4,368 market price rows extracted, but dates remain Excel serials (`45992`); only 4/13 PDF adjustments have numeric rates. |
| **Kimball Dimensional Warehouse** | **Implemented but partially verified** | 14 tables (`PRAGMA foreign_key_check` = 0 errors), but `Fact_Hourly_Market_Price` lacks `Dim_Date` FK and `Dim_Tariff` holds provisional rates. |
| **Solar & Cost Optimization Engine** | **Implemented but partially verified** | Energy balance, 18% provisional tax, degradation, O&M, and battery losses verified via 14 tests; FCA/QTA and slab billing not yet wired. |
| **Streamlit 6-Tab Dashboard** | **Unverified** | Statically inspected and syntax-clean, but could not be executed live in this environment (`streamlit`/`plotly` not installed). |
| **PMD, IRENA, GEM, PBS, Equipment Quotes** | **Not implemented** | Documented as data gaps; raw folders remain empty. |

---

## 3. Architecture Evaluation (Medallion + Kimball)

- **Bronze (`data/raw/`, `data/bronze/nepra/`):** Immutable original JSONs, CSVs, XLSXs, and 97 NEPRA PDFs/workbooks are preserved without overwriting.
- **Silver (`data/staging/`):** `silver_nasa_power_daily.csv` (15,344 rows) properly converts `-999` sentinels to empty/null and rejects negative irradiance. `silver_nepra_tariffs_metadata.csv` (28) and `silver_nepra_regulations.csv` (12) preserve PDF lineage.
- **Gold (`data/curated/`):** Contains 7 CSVs. **Limitation:** The 3 NEPRA Excel-derived Gold CSVs were copied directly from `sheet1.xml` without Silver-stage date normalization or merged-cell forward-filling.

---

## 4. Data-Source and Data-Quality Evaluation

| Source | Attribution | Date Coverage | Records | Classification | Quality & Verification Notes |
| :--- | :--- | :--- | :---: | :--- | :--- |
| **NASA POWER** | NASA LaRC | 2019-01-01 to 2024-12-31 | 15,344 | Satellite/Reanalysis | 7 cities verified; 9 additional cities blocked by MSYS2 SSL CA error. |
| **SBP (via Repo B)** | State Bank of Pakistan | Jul 2012 – Jun 2024 | 1,872 | Official Reported | Monthly GWh by source; 0 duplicates; independent of `forecast_15_years.csv`. |
| **EDGAR (via Repo B)** | EC JRC | 1970 – 2023 | 54 | Official Inventory | `17.8477` to `236.7437 Mt CO2/yr`; integrated into `Fact_Emissions`. |
| **World Bank** | World Bank API v2 | 2000 – 2024 | 150 | Official Reported | 6 indicators in Gold CSV; not yet loaded into Kimball DW. |
| **Repo B SARIMA** | TBO22 (GitHub) | 2024 – 2039 | 180 | Model Forecast | Properly isolated in `research/repository_b/`; never mixed with historicals. |

---

## 5. NEPRA Integration Evaluation

Read-only SQLite and CSV inspection confirmed:
- **97-Document Inventory (`Dim_Regulatory_Document`):** 97 unique SHA-256 hashes (0 duplicates). Legal statuses properly separate `Draft` (1), `Proposed` (2), `Application/Petition` (3), `Hearing Notice` (15), `Approved/Final` (17), `Approved/Final (Verify Effective Date/Scope)` (18), `Accessed (Excel/CSV)` (3), and `Unknown — requires manual verification` (38).
- **Tariff Adjustments (`Fact_Tariff_Adjustment`):** 13 rows (`6 FCA`, `1 MFPA`, `6 QTA`), but **only 4 rows have non-null `extracted_rate_pkr_per_kwh`** (`2 FCA`, `1 MFPA`, `1 QTA`).
- **Excel Datasets:**
  - `gold_nepra_plant_wise_units.csv`: **554,736 rows** (`EventDate`, `Hour_No`, `Plant`, `MW`, `Fuel`). `EventDate` is Excel serial `45992` (`2025-12-01`).
  - `gold_nepra_benefitted_consumption.csv`: **18 rows** (`Month`, `Consumer Category`, `Benefitted Consumption (GWh)`). Contains Excel serial `46381`/`46048` and blank `Month` cells on merged rows.
  - `gold_nepra_hourly_marginal_price.csv` / `Fact_Hourly_Market_Price`: **4,368 rows** (`45992` to `46173`, `3.1121` to `94.4456 Rs/kWh`).

---

## 6. Kimball Warehouse Evaluation (`warehouse/pakistan_energy_dw.db`)

- `PRAGMA integrity_check` = `ok`; `PRAGMA foreign_key_check` = **0 violations**.
- **Tables Verified:** `Dim_Date` (2,270), `Dim_Location` (7), `Dim_Energy_Source` (13), `Dim_Distribution_Company` (7), `Dim_Tariff` (4), `Dim_Data_Source` (4), `Dim_Regulatory_Document` (97), `Fact_Solar_Radiation` (15,344), `Fact_Weather` (15,344), `Fact_Energy_Generation` (1,872), `Fact_Emissions` (54), `Fact_Tariff_Adjustment` (13), `Fact_Hourly_Market_Price` (4,368), `Fact_Regulatory_Rule` (12).
- **Modelling Deficiencies Identified:**
  1. `Fact_Hourly_Market_Price` uses `event_date TEXT` with raw Excel serials instead of a `date_key` FK to `Dim_Date`.
  2. `Dim_Tariff` has only 4 provisional rows; multi-slab NEPRA schedules are not yet parsed.
  3. `Fact_Emissions` links by `year INTEGER` rather than `Dim_Date` (acceptable since `Dim_Date` starts in 2012 and EDGAR starts in 1970, but should be documented).

---

## 7. Optimizer and Financial-Model Evaluation (`analytics/cost_optimization/optimizer.py`)

- **Verified Strengths:**
  - Strict energy-balance conservation: `annual_gen_kwh == self_consumed_kwh + exported_kwh + curtailed_kwh + battery_loss_kwh`.
  - 18% `tax_rate_pct` is applied **only** to grid imports and fixed charges, never to solar self-consumption.
  - Includes 0.5%/yr PV degradation, 1.5%/yr O&M, and Year-10 battery replacement (85% of battery CapEx) in 15-year ROI.
  - Returns explicit `data_status` provenance and `missing_data_warning` when falling back to provisional tariffs.
- **Limitations:**
  - Uses annual average GHI and `daytime_load_share` rather than 8,760-hour interval dispatch.
  - `get_tariff_for_disco()` does not yet apply `Fact_Tariff_Adjustment` (FCA/QTA) or progressive domestic slab billing.
  - Default `tax_rate_pct = 0.18` and `capex_per_kw_pkr = 115000.0` are provisional estimates, not guaranteed customer outcomes.

---

## 8. Dashboard Evaluation (`application/app.py`)

- **Execution Status:** **Unverified** (live Streamlit server could not be launched because `streamlit`/`plotly` are absent in `C:\msys64\ucrt64\bin\python.exe` and `py.exe` is inaccessible in the sandbox).
- **Static Code Findings:**
  - All 6 tabs exist and query `pakistan_energy_dw.db`.
  - Deprecated `use_container_width=True` was already replaced with `width="stretch"`.
  - **Bug/Fragility:** Tab 5 (`Cost Optimization`) uses `city` and `monthly_kwh` defined inside Tab 4 (`Solar Investment Simulator`), and Tab 4 does not consume `sel_disco` / `sel_cat` from Tab 3.

---

## 9. Automated Testing Results

- **Command Executed:** `python pakistan-energy-intelligence/tests/test_platform.py`
- **Result:** **14/14 tests passed (`OK` in 0.190s)**, 0 failures, 0 errors.
- **Discrepancy Resolution:** Earlier reports listed `12/12` tests before 2 NEPRA tests (`test_nepra_inventory_and_draft_separation` and `test_disco_tariff_lookup_and_fallback`) were added in Phase 3, bringing the total to **14**.
- **Test Quality Assessment:** Tests genuinely validate energy-balance conservation, tax isolation, degradation/O&M ROI impact, negative-input rejection, foreign-key integrity, and DISCO tariff fallback logic—not merely table existence.

---

## 10. Academic DWBI Learning-Outcome Mapping

| DWBI Concept | Status | Evidence |
| :--- | :--- | :--- |
| **Data Ingestion & Integration** | **Implemented** | `fetch_nasa_power.py`, `fetch_world_bank.py`, `extract_edgar_pak.py`, `ingestion/nepra/*.py` |
| **Medallion Architecture (Bronze/Silver/Gold)** | **Implemented** | `data/raw/` & `data/bronze/`, `data/staging/`, `data/curated/` |
| **Data Quality & Governance** | **Implemented** | SHA-256 deduplication, `-999` sentinel handling, `DATA_QUALITY_REPORT.md`, provenance labels |
| **Dimensional Modelling (Kimball Star Schema)** | **Implemented** | 7 Dimensions + 7 Facts in `kimball_schema.sql` with `UNIQUE` grain constraints |
| **BI Dashboards & Decision Support** | **Partially Verified** | `application/app.py` (6 tabs) + `optimizer.py` (static audit passed; live UI unverified) |

---

## 11. Critical Issues and Limitations (Prioritized)

1. **[HIGH]** Convert Excel serial dates (`45992`–`46381`) to ISO `YYYY-MM-DD` in `extract_nepra_generation.py` and forward-fill merged `Month` cells in `02-_Benefitted_Consumption.xlsx`.
2. **[HIGH]** Run `py -m streamlit run application/app.py` in a local environment with `streamlit` & `plotly` installed to verify live UI rendering, and decouple Tab 5 variables from Tab 4.
3. **[MEDIUM]** Install `pdfplumber` in the target environment to extract complete tabular FCA/QTA rates (currently 4/13) and slab-by-slab DISCO schedules into `Dim_Tariff`.
4. **[LOW]** Retry NASA POWER for the 9 remaining cities using Windows Python with valid SSL certificates.

---

## 12. Demonstration Readiness & Recommended Presentation Flow

- **Readiness:** Ready for **academic DWBI demonstration** using the CLI ETL/warehouse/optimizer scripts and test suite; **live Streamlit UI must be verified locally** by the presenter before the defense.
- **Recommended 5-Minute Presentation Flow:**
  1. *Problem & Provenance:* Show `DATA_SOURCE_INVENTORY.md` and explain why real, dated Pakistan data (NASA POWER, SBP, EDGAR, NEPRA) beats hardcoded assumptions.
  2. *Medallion + Kimball Architecture:* Walk through `bronze_to_silver.py` $\rightarrow$ `kimball_schema.sql` $\rightarrow$ `pakistan_energy_dw.db` (14 tables, 0 FK errors).
  3. *Cost Optimization Engine:* Run `optimizer.py` showing On-Grid vs. Hybrid vs. Off-Grid and why 15–20 kW systems can over-size a 600 kWh/mo household.
  4. *Transparency & Testing:* Run `tests/test_platform.py` (14/14 passing) and honestly disclose provisional tariffs and unparsed PDF tables.

---

## 14. Post-Audit Corrections Applied (2026-12-02)
1. **Excel Serial Dates & Merged Cells Fixed (`ingestion/nepra/extract_nepra_generation.py`):**
   - Converted all Excel serial dates (`45992`–`46381`) to ISO `YYYY-MM-DD` across `gold_nepra_plant_wise_units.csv` (554,736 rows), `gold_nepra_benefitted_consumption.csv` (36 rows across `DISCOs` and `K.E` sheets with merged `Month` forward-filled), and `gold_nepra_hourly_marginal_price.csv` (4,368 rows, `2025-12-01` to `2026-05-31`).
2. **Kimball `Dim_Date` Link (`warehouse/schemas/kimball_schema.sql`, `warehouse/load_warehouse.py`):**
   - Added `date_key INTEGER NOT NULL` FK to `Fact_Hourly_Market_Price` referencing `Dim_Date(date_key)` (`Dim_Date` now 2,452 rows; 0 FK violations).
3. **Dashboard Tab 5 Decoupled (`application/app.py`):**
   - Added independent `opt_city` and `opt_monthly_kwh` inputs to Tab 5 (`Cost Optimization`) so it no longer depends on Tab 4.
4. **Test Suite Expanded (`tests/test_platform.py`):**
   - Ran `python pakistan-energy-intelligence/tests/test_platform.py`: **16/16 tests passed (`OK` in 0.275s)**.
5. **Remaining Limitations:** `Dim_Tariff` still holds 4 provisional rows; only 4/13 `Fact_Tariff_Adjustment` rows have numeric PDF rates; live Streamlit UI execution remains unverified in this sandbox (`py -m streamlit run application/app.py` to be run locally).
