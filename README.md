# Pakistan Solar & Energy Cost Intelligence Platform

A complete **Data Warehousing & Business Intelligence (DWBI)** platform integrating Pakistan's renewable energy statistics, NASA POWER solar/weather data, World Bank indicators, and effective-dated electricity tariff models to help Pakistani households and businesses optimize solar system sizing, battery storage, and daytime load shifting.

## Project Structure

- `research/repository_a/` — `Can-Berk/renewable-energy-data-platform` (MIT License, architectural reference only)
- `research/repository_b/` — `TBO22/Renewable_vs_Non_Renewable_Datafest_Pakistan` (GPL-3.0, SBP & EDGAR datasets)
- `ingestion/` — Repeatable Python API ingestion scripts (`nasa_power/`, `world_bank/`)
- `data/raw/`, `data/staging/`, `data/curated/`, `data/metadata/` — Medallion Bronze/Silver/Gold layers & provenance docs
- `transformations/bronze_to_silver.py` — Cleaning, standardization, deduplication, and DQ reporting
- `warehouse/schemas/kimball_schema.sql` & `warehouse/load_warehouse.py` — Kimball Star Schema in SQLite (`pakistan_energy_dw.db`)
- `analytics/cost_optimization/optimizer.py` — Solar capacity comparison, On-Grid/Hybrid/Off-Grid, battery & load-shifting engine
- `application/app.py` — 6-tab Streamlit + Plotly interactive BI dashboard
- `tests/test_platform.py` — Automated warehouse, data quality, and energy-balance unit tests

## Quick Start (Windows)

1. **Run ETL & Build Kimball Data Warehouse** (zero external dependencies):
   ```powershell
   python transformations/bronze_to_silver.py
   python warehouse/load_warehouse.py
   python tests/test_platform.py
   ```
2. **Launch Interactive Dashboards**:
   ```powershell
   pip install -r requirements.txt
   streamlit run application/app.py
   ```
