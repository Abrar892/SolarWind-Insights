# Data Quality Report — Silver & Gold Layers

**Generated:** 2026-12-02T10:56:40.110648+00:00

## 1. NASA POWER Daily Solar & Weather (`silver_nasa_power_daily.csv`)
- **Total Standardized Rows:** 15,344 (7 cities × 2,192 days, 2019–2024)
- **Missing Sentinel (`-999`) Values Handled:** 0 (converted to null/empty, never fabricated)
- **Invalid Negative Values Rejected:** 0
- **Label:** Satellite/Reanalysis (NASA POWER)

## 2. State Bank of Pakistan Generation (`gold_pakistan_generation_monthly.csv`)
- **Total Standardized Rows:** 1,872
- **Duplicate Records Removed:** 0
- **Label:** Official Reported Statistics (SBP)

## 3. World Bank Pakistan Indicators (`gold_pakistan_world_bank_annual.csv`)
- **Total Standardized Rows:** 150
- **Label:** Official Reported Statistics (World Bank)

## 4. NEPRA Excel Datasets (Corrected 2026-12-02)
- **`gold_nepra_plant_wise_units.csv`:** 554,736 rows (`EventDate` converted from Excel serials to ISO `YYYY-MM-DD`).
- **`gold_nepra_benefitted_consumption.csv`:** 36 rows across `DISCOs` and `K.E` worksheets (merged `Month` forward-filled within each sheet and converted to ISO `YYYY-MM-DD`).
- **`gold_nepra_hourly_marginal_price.csv`:** 4,368 rows (`2025-12-01` to `2026-05-31`), linked to `Dim_Date` via `date_key`.
