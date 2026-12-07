# Customer-Specific Solar Recommendation Data Model

This document defines the required and optional data inputs for the future customer-facing solar sizing and cost optimization workflow.

## 1. Basic Customer Inputs
- **Required:** City/Location, Consumer Category (Domestic Protected/Unprotected, Commercial, Industrial), Monthly Electricity Consumption (kWh).
- **Optional:** Monthly Electricity Bill (PKR), 6–12 months historical consumption, Sanctioned Load (kW), Distribution Company (LESCO, IESCO, KE, etc.).

## 2. Load Profile & Shifting Potential
- Daytime vs. Nighttime consumption split (default scenario-based estimate if hourly smart-meter data is unavailable).
- Flexible loads suitable for daytime shifting: water pumps, washing machines, EV/battery charging, daytime HVAC.

## 3. Installation & Preferences
- Available roof area (m²), orientation, shading, phase (single/three-phase), system preference (On-Grid, Hybrid, Off-Grid), backup hours, and budget (PKR).

## 4. Privacy & Bill Upload Rules
- Future PDF/image bill extraction must strip CNIC, account numbers, meter IDs, and home addresses. Customer bills must **never** be uploaded to public repositories.
