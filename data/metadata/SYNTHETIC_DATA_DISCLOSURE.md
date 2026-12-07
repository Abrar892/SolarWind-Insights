# Synthetic Data Disclosure — SolarWind Pakistan Energy Solutions

**Company Identity:** SolarWind Pakistan Energy Solutions *(Fictional Demonstration Company)*  
**Directory:** `data/synthetic_company/` (23 CSV files)  
**Reproducibility Seed:** `random.seed(42)` via `ingestion/generate_synthetic_company.py`

## 1. Why Synthetic Data Was Necessary
Public repositories (NASA POWER, NEPRA, SBP, EDGAR, World Bank, ESMAP) do not contain private CRM leads, quotations, sales invoices, purchase orders, warehouse stock levels, or internal O&M work orders of a Pakistani solar EPC company.

## 2. Explicit Scope & Non-Blending Guarantee
- All 23 files in `data/synthetic_company/` are **100% synthetic educational/demonstration data**.
- They do **not** represent actual transactions of Reon Energy, Nizam Energy, Shams Power, or any real Pakistani company.
- Synthetic company tables are stored in dedicated Kimball business dimensions/facts and are **never blended** into real NASA POWER, NEPRA, SBP, EDGAR, or market-benchmark tables.

## 3. Financial Integrity Guarantees Built into Generator
- `sales_order_lines.csv` reconciles to `sales_orders.csv` (`subtotal + tax == total_pkr`, with 0% tax on exempt solar panels and 18% on services/accessories).
- `payment_transactions.csv` reconciles to `sales_invoices.csv` (`paid_amount_pkr + outstanding_balance_pkr == invoice_total_pkr`, `paid_amount_pkr <= invoice_total_pkr`).
- `purchase_order_lines.csv` reconciles to `purchase_orders.csv`.
- `inventory_movements.csv` reconciles to `inventory_snapshots.csv`.
