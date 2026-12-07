# Data Gaps & Limitations Register

1. **Hourly Household/Commercial Consumption Data:** Publicly unavailable in Pakistan due to privacy and lack of open smart-meter portals. *Mitigation:* Build a clearly labeled scenario-based hourly load profile engine with user-entered monthly kWh/bill inputs.
2. **PMD Ground-Station Weather Data:** Pakistan Meteorological Department does not provide a bulk open REST API for historical daily/hourly station observations. *Mitigation:* Use NASA POWER satellite/reanalysis data and label it explicitly as satellite/reanalysis (not ground-station).
3. **Live NEPRA DISCO Tariff API:** NEPRA publishes tariff notifications as PDF/HTML documents rather than a structured JSON API. *Mitigation:* Extract and version-control effective-dated tariff tables manually/semi-automatically from official NEPRA notifications.
4. **National Average Solar Equipment Prices:** No official national price index exists for solar hardware in Pakistan. *Mitigation:* Collect dated supplier quotations and label them as market estimates.
