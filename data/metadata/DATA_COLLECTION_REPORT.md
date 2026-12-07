# Data Collection Report — Phase 1 & Phase 2 (Initial)

**Date:** 2026-12-02  
**Status:** Initial Public API & Reference Repository Collection Complete

## 1. Successfully Collected Datasets

### A. Reference GitHub Repositories
1. **Repository A (`research/repository_a`):** `https://github.com/Can-Berk/renewable-energy-data-platform`
   - **License:** MIT License (Copyright 2026 Can-Berk).
   - **Note:** Git checkout on Windows failed on one file (`reproduce/README:md` due to `:` in filename), so the repository is inspected via `git ls-tree` and `git show`.
   - **Architecture Takeaways:** Python ingestion, staging/intermediate/marts dbt pattern, data quality tests (`assert_non_negative_energy_weather.sql`), and station metadata seeds. German datasets (DWD, OPSD) will **not** be used for Pakistan.
2. **Repository B (`research/repository_b`):** `https://github.com/TBO22/Renewable_vs_Non_Renewable_Datafest_Pakistan`
   - **License:** GNU General Public License v3.0 (GPL-3.0).
   - **Method:** Retrieved via GitHub REST API (`fetch_repo_b.py`) after `git clone` experienced HTTP/2 stream resets.
   - **Datasets Retrieved:**
     - `DATASET/dataset.csv` (382 KB): State Bank of Pakistan (SBP) monthly electricity generation by sector (2012–2024, GWh). **Actual observed/reported statistics.**
     - `DATASET/EDGAR_CO2.xlsx` (1.45 MB): EC JRC EDGAR CO2 emissions dataset. **Actual observed/reported statistics.**
     - `DATASET/forecast_15_years.csv` (5.4 KB): SARIMA model-generated solar forecast (2024–2039). **Model-generated forecast — NOT historical observation.**

### B. NASA POWER Daily API (`data/raw/nasa_power/`)
- **Script:** `ingestion/nasa_power/fetch_nasa_power.py`
- **Coverage:** 7 Pakistani cities (`lahore`, `karachi`, `islamabad`, `faisalabad`, `multan`, `peshawar`, `quetta`), `2019-01-01` to `2024-12-31` (Daily).
- **Parameters:** `ALLSKY_SFC_SW_DWN`, `CLRSKY_SFC_SW_DWN`, `T2M`, `T2M_MAX`, `T2M_MIN`, `RH2M`, `WS10M`, `PRECTOTCORR`.
- **Files:** 7 JSON files (~323 KB each) + `collection_log.json`.

### C. World Bank Open Data API v2 (`data/raw/world_bank/`)
- **Script:** `ingestion/world_bank/fetch_world_bank.py`
- **Coverage:** Pakistan (`PAK`), `2000–2024` (Annual).
- **Indicators:** `EG.ELC.ACCS.ZS`, `EG.ELC.RNEW.ZS`, `EG.ELC.RNWX.ZS`, `EG.USE.ELEC.KH.PC`, `SP.POP.TOTL`, `NY.GDP.PCAP.CD`.
- **Files:** 6 JSON files (~9 KB each) + `collection_log.json`.

## 2. Pending / Next Collection Targets
- **NEPRA Tariff Schedules (`data/raw/nepra/`):** Requires parsing official SRO/tariff PDFs from `nepra.org.pk/Legal.php` and DISCO schedules.
- **Solar Equipment Prices (`data/raw/equipment_prices/`):** Requires dated Pakistani market quotations (panels, inverters, batteries, installation).
- **PMD / IRENA / Global Energy Monitor / PBS:** To be assessed in Phase 2b.
