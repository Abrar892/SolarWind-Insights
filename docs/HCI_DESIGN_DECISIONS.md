# HCI Design Decisions — SolarWind Insights

This document maps Nielsen's 9 Usability Heuristics / HCI Principles to actual implemented features in `application/app.py`.

| # | HCI Principle | Implemented Feature in `application/app.py` |
| :-: | :--- | :--- |
| **1** | **Visibility of System Status** | Persistent Active Filters caption (`Period`, `Province`, `City`, `Segment`) at the top of every page; `st.info` / `st.warning` badges distinguishing Synthetic Demo vs. Official External sources. |
| **2** | **Consistency & Standards** | Dark navy sidebar (`#0E2B5C`), green metric accents (`#10663B`), uniform `PKR Millions` formatting, and consistent `width="stretch"` Plotly charts. |
| **3** | **Recognition Rather Than Recall** | Clear dropdown labels, KPI `help=` tooltips (e.g., `Sum of line_subtotal_pkr excluding sales tax`), and inline `Help & KPI Methodology` expander on Page 10. |
| **4** | **User Control & Freedom** | Dedicated **Reset All Filters** button in the sidebar restoring default dates (`2024-01-01` to `2026-12-31`) and `All` selections. |
| **5** | **Error Prevention** | Date-range guard (`if g_start > g_end: st.error(...); st.stop()`), `ValueError` validation in `report_generator.py` and `optimizer.py`, and non-empty checks before rendering charts. |
| **6** | **Feedback** | `st.success` confirmation on PDF/CSV report generation, explicit error alerts on invalid inputs, and live KPI updates on filter changes. |
| **7** | **Minimalist Design** | 10 focused pages with distinct business purposes (Executive, Sales, Finance, Projects, Assets, Procurement, Market, Advanced Analytics, Reports, Data Quality). |
| **8** | **Accessibility** | High-contrast dark navy sidebar with white text, light workspace cards, and text labels alongside colors (`Paid` / `Partial` / `Overdue`). |
| **9** | **Help & Documentation** | Built-in `Help & KPI Methodology` expander on Page 10 + `docs/DASHBOARD_USER_GUIDE.md`. |
