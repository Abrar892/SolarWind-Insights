# Final Project Architecture — SolarWind Insights

**Platform:** SolarWind Insights — Pakistan Solar Company Business Intelligence & Solar Asset Performance Analytics Platform  
**Architecture Pattern:** Lakehouse Medallion (`Bronze → Silver → Gold`) + Kimball Dimensional Data Warehouse (SQLite)

## 1. Existing vs. Extended Layers
- **Bronze (`data/raw/`, `data/bronze/nepra/`):** Immutable NASA POWER JSONs, World Bank JSONs, 97 NEPRA PDFs/XLSXs, and Repo B SBP/EDGAR files.
- **Silver (`data/staging/`):** Cleaned, unit-standardized, deduplicated datasets (`silver_nasa_power_daily.csv`, `silver_nepra_tariffs_metadata.csv`, `silver_nepra_regulations.csv`).
- **Gold (`data/curated/`):** Analytical datasets (`gold_pakistan_generation_monthly.csv`, `gold_pakistan_emissions.csv`, `gold_pakistan_world_bank_annual.csv`, `gold_nepra_plant_wise_units.csv`, `gold_nepra_benefitted_consumption.csv`, `gold_nepra_hourly_marginal_price.csv`, `gold_nepra_tariff_adjustments.csv`, `gold_nepra_regulations.csv`).
- **Synthetic Company Layer (`data/synthetic_company/`):** 23 internally consistent, seed-reproducible (`seed=42`) CRM/ERP/asset telemetry CSVs for *SolarWind Pakistan Energy Solutions* (explicitly separated from real market data).
- **Kimball Warehouse (`warehouse/pakistan_energy_dw.db`):** 30 tables total (14 original Pakistan energy/market tables preserved + 6 company dimensions + 10 company fact tables added via `migration_v2_company_and_market.sql`).

## 2. Proposed Future Work (Not Implemented)
- **Microsoft Fabric Integration:** Planned future cloud migration (OneLake, Lakehouse, DirectLake Power BI semantic models). **Not currently integrated.**
