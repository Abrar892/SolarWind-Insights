# Dashboard User Guide & Report Generation Guide

## 1. Launching the Dashboard (Windows PowerShell)
```powershell
cd C:\Users\User\Desktop\DWIB\pakistan-energy-intelligence
py -m pip install -r requirements.txt
py -m streamlit run application/app.py
```

## 2. Navigating the 10 BI Modules
- Use the **Dark Navy Sidebar** to switch between the 10 modules (Executive Overview, Sales & Customer Intelligence, Financial Intelligence, Project & Installation, Solar Asset Performance, Procurement & Inventory, Pakistan Energy Market, Advanced Analytics, Reports & Exports Centre, and Data Quality & Help).
- Adjust **Global Filters** (`Start Date`, `End Date`, `Province`, `City`, `Customer Segment`) or click **Reset All Filters** at any time.

## 3. Generating PDF & CSV Reports
1. Navigate to **9. Reports & Exports Centre**.
2. Choose any of the **8 Report Types** (e.g., *Executive Business Performance Report*, *Financial Performance Report*, *Pakistan Energy Market Report*).
3. Click **Generate PDF & CSV Report** — files are saved to `outputs/reports/` and made available via **Download PDF Report** and **Download CSV Data** buttons.
