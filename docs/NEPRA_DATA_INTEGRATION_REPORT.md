# NEPRA Data Integration Report — Phase 3

**Date:** 2026-12-02  
**Warehouse:** `warehouse/pakistan_energy_dw.db`

## 1. Pipeline & Integration Metrics
| Stage | Count | Details |
| :--- | :---: | :--- |
| **Source Files Inspected (Bronze)** | **97** | 97 unique by SHA-256 (0 duplicates): 28 tariffs, 12 regulations, 18 distribution, 7 generation, 1 transmission, 31 other reports |
| **PDFs Text-Extracted (`zlib`)** | **37 / 40** | 27/28 tariff PDFs + 10/12 regulatory PDFs; 3 PDFs flagged for `pdfplumber`/OCR manual review |
| **Excel Workbooks Extracted** | **3** | `01-_Plant_wise_Units.xlsx` (554,736 rows), `02-_Benefitted_Consumption.xlsx` (36 rows across `DISCOs` & `K.E`), `03-_Hourly_Marginal_Price.xlsx` (4,368 rows, `2025-12-01` to `2026-05-31`, ISO dates) |
| **Silver Records** | **40** | `silver_nepra_tariffs_metadata.csv` (28) + `silver_nepra_regulations.csv` (12) |
| **Gold Records** | **559,165** | `gold_nepra_tariff_adjustments.csv` (13) + `gold_nepra_regulations.csv` (12) + `gold_nepra_plant_wise_units.csv` (554,736) + `gold_nepra_benefitted_consumption.csv` (36) + `gold_nepra_hourly_marginal_price.csv` (4,368) |
| **Kimball DW Loaded** | **4,490** | `Dim_Regulatory_Document` (97), `Fact_Tariff_Adjustment` (13), `Fact_Hourly_Market_Price` (4,368 linked to `Dim_Date`), `Fact_Regulatory_Rule` (12) |

## 2. Automated Test Results
- Executed `python pakistan-energy-intelligence/tests/test_platform.py`: **16/16 tests passed (`OK` in 0.275s)**, including Excel serial-to-ISO date conversion, merged `Month` forward-fill, `Dim_Date` FK verification, NEPRA inventory completeness, SHA-256 uniqueness, Draft vs. Approved separation, DISCO tariff lookup, energy balance, and financial calculations.

## 3. Remaining Limitations
- `pypdf`/`pdfplumber` are not installed in the local MSYS2 Python environment, so slab-by-slab consumer-end tariff tables inside `IESCO.pdf`, `LESCO.pdf`, etc. require `pdfplumber`/OCR extraction before replacing the 4 provisional rows in `Dim_Tariff`.
- Live Streamlit UI execution (`py -m streamlit run application/app.py`) must be run in the user's local Python environment where `streamlit` and `plotly` are installed.
