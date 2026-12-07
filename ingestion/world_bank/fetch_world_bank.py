"""
World Bank Open Data API Ingestion Script for Pakistan (PAK)
Retrieves energy, renewable, emissions, and economic indicators (2000-2024).
Saves raw JSON responses immutably to data/raw/world_bank/.
"""

import json
import os
import time
import urllib.request
from datetime import datetime, timezone

INDICATORS = {
    "EG.ELC.ACCS.ZS": "Access to electricity (% of population)",
    "EG.ELC.RNEW.ZS": "Renewable electricity output (% of total electricity output)",
    "EG.ELC.RNWX.ZS": "Electricity production from renewable sources, excluding hydro (%)",
    "EG.USE.ELEC.KH.PC": "Electric power consumption (kWh per capita)",
    "SP.POP.TOTL": "Population, total",
    "NY.GDP.PCAP.CD": "GDP per capita (current US$)",
}

RAW_DIR = os.path.join("data", "raw", "world_bank")
BASE_URL = "https://api.worldbank.org/v2/country/PAK/indicator/{code}?date=2000:2024&format=json&per_page=100"


def fetch_indicator(code: str, name: str, retries: int = 3) -> dict:
    out_file = os.path.join(RAW_DIR, f"wb_PAK_{code}.json")
    if os.path.exists(out_file) and os.path.getsize(out_file) > 100:
        print(f"[SKIP] {code}: already downloaded")
        return {"indicator": code, "name": name, "status": "skipped_existing", "file": out_file}

    url = BASE_URL.format(code=code)
    for attempt in range(1, retries + 1):
        try:
            print(f"[FETCH] {code} ({name})...")
            req = urllib.request.Request(url, headers={"User-Agent": "PakistanEnergyIntelligence/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw_bytes = resp.read()
            data = json.loads(raw_bytes.decode("utf-8"))
            with open(out_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            size_kb = os.path.getsize(out_file) / 1024
            print(f"[OK] {code}: saved {size_kb:.1f} KB")
            return {
                "indicator": code,
                "name": name,
                "status": "success",
                "file": out_file,
                "size_kb": round(size_kb, 2),
                "url": url,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as e:
            print(f"[WARN] {code} attempt {attempt} failed: {e}")
            time.sleep(2 * attempt)

    return {"indicator": code, "name": name, "status": "failed"}


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    results = []
    for code, name in INDICATORS.items():
        results.append(fetch_indicator(code, name))
        time.sleep(0.5)

    log_path = os.path.join(RAW_DIR, "collection_log.json")
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "source": "World Bank Open Data API v2",
                "country": "PAK",
                "run_at": datetime.now(timezone.utc).isoformat(),
                "results": results,
            },
            f,
            indent=2,
        )
    print(f"[DONE] World Bank collection log written to {log_path}")


if __name__ == "__main__":
    main()
