"""
NASA POWER Daily Solar & Meteorological Data Ingestion Script
Retrieves historical daily data (2019-2024) for 7 major Pakistani cities.
Saves raw JSON responses immutably to data/raw/nasa_power/ with metadata logs.
"""

import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

CITIES = {
    "lahore": {"lat": 31.5204, "lon": 74.3587},
    "karachi": {"lat": 24.8607, "lon": 67.0011},
    "islamabad": {"lat": 33.6844, "lon": 73.0479},
    "faisalabad": {"lat": 31.4504, "lon": 73.1350},
    "multan": {"lat": 30.1575, "lon": 71.5249},
    "peshawar": {"lat": 34.0151, "lon": 71.5249},
    "quetta": {"lat": 30.1798, "lon": 66.9750},
    "sialkot": {"lat": 32.4945, "lon": 74.5229},
    "gujranwala": {"lat": 32.1877, "lon": 74.1945},
    "sargodha": {"lat": 32.0740, "lon": 72.6861},
    "hyderabad": {"lat": 25.3960, "lon": 68.3578},
    "sukkur": {"lat": 27.7052, "lon": 68.8574},
    "bahawalpur": {"lat": 29.3544, "lon": 71.6911},
    "abbottabad": {"lat": 34.1688, "lon": 73.2215},
    "gilgit": {"lat": 35.9208, "lon": 74.3089},
    "muzaffarabad": {"lat": 34.3700, "lon": 73.4711},
}

PARAMETERS = [
    "ALLSKY_SFC_SW_DWN",
    "CLRSKY_SFC_SW_DWN",
    "T2M",
    "T2M_MAX",
    "T2M_MIN",
    "RH2M",
    "WS10M",
    "PRECTOTCORR",
]

START_DATE = "20190101"
END_DATE = "20241231"
BASE_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
RAW_DIR = os.path.join("data", "raw", "nasa_power")


def fetch_city(city: str, coords: dict, retries: int = 3) -> dict:
    out_file = os.path.join(RAW_DIR, f"nasa_power_{city}_{START_DATE}_{END_DATE}.json")
    if os.path.exists(out_file) and os.path.getsize(out_file) > 1000:
        print(f"[SKIP] {city}: already downloaded ({out_file})")
        return {"city": city, "status": "skipped_existing", "file": out_file}

    params = {
        "parameters": ",".join(PARAMETERS),
        "community": "RE",
        "longitude": coords["lon"],
        "latitude": coords["lat"],
        "start": START_DATE,
        "end": END_DATE,
        "format": "JSON",
    }

    for attempt in range(1, retries + 1):
        try:
            print(f"[FETCH] {city} (attempt {attempt}/{retries})...")
            url = f"{BASE_URL}?{urllib.parse.urlencode(params)}"
            req = urllib.request.Request(url, headers={"User-Agent": "PakistanEnergyIntelligence/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw_bytes = resp.read()
            data = json.loads(raw_bytes.decode("utf-8"))
            with open(out_file, "w", encoding="utf-8") as f:
                json.dump(data, f)
            size_kb = os.path.getsize(out_file) / 1024
            print(f"[OK] {city}: saved {size_kb:.1f} KB -> {out_file}")
            return {
                "city": city,
                "status": "success",
                "file": out_file,
                "size_kb": round(size_kb, 2),
                "url": url,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as e:
            print(f"[WARN] {city} attempt {attempt} failed: {e}")
            time.sleep(2 * attempt)

    return {"city": city, "status": "failed"}


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    results = []
    for city, coords in CITIES.items():
        res = fetch_city(city, coords)
        results.append(res)
        time.sleep(1)

    log_path = os.path.join(RAW_DIR, "collection_log.json")
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "source": "NASA POWER Daily API",
                "base_url": BASE_URL,
                "parameters": PARAMETERS,
                "date_range": f"{START_DATE}-{END_DATE}",
                "run_at": datetime.now(timezone.utc).isoformat(),
                "results": results,
            },
            f,
            indent=2,
        )
    print(f"[DONE] Collection log written to {log_path}")


if __name__ == "__main__":
    main()
