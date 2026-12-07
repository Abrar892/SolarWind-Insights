"""
Phase 3: Bronze -> Silver -> Gold Data Cleaning & Integration Pipeline
Reads immutable raw files from data/raw/ and research/repository_b/DATASET/,
standardizes dates, locations, units, handles -999 missing sentinels,
deduplicates, and writes clean Silver/Gold CSVs + Data Quality Report.
"""

import csv
import json
import os
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_NASA = os.path.join(BASE_DIR, "data", "raw", "nasa_power")
RAW_WB = os.path.join(BASE_DIR, "data", "raw", "world_bank")
RAW_SBP = os.path.join(BASE_DIR, "research", "repository_b", "DATASET", "dataset.csv")

STAGING_DIR = os.path.join(BASE_DIR, "data", "staging")
CURATED_DIR = os.path.join(BASE_DIR, "data", "curated")
META_DIR = os.path.join(BASE_DIR, "data", "metadata")

CITY_META = {
    "lahore": {"city": "Lahore", "province": "Punjab", "lat": 31.5204, "lon": 74.3587},
    "karachi": {"city": "Karachi", "province": "Sindh", "lat": 24.8607, "lon": 67.0011},
    "islamabad": {"city": "Islamabad", "province": "ICT", "lat": 33.6844, "lon": 73.0479},
    "faisalabad": {"city": "Faisalabad", "province": "Punjab", "lat": 31.4504, "lon": 73.1350},
    "multan": {"city": "Multan", "province": "Punjab", "lat": 30.1575, "lon": 71.5249},
    "peshawar": {"city": "Peshawar", "province": "KPK", "lat": 34.0151, "lon": 71.5249},
    "quetta": {"city": "Quetta", "province": "Balochistan", "lat": 30.1798, "lon": 66.9750},
}


def process_nasa_power():
    os.makedirs(STAGING_DIR, exist_ok=True)
    out_csv = os.path.join(STAGING_DIR, "silver_nasa_power_daily.csv")
    rows = []
    missing_count = 0
    invalid_neg_ghi = 0

    for key, meta in CITY_META.items():
        fname = os.path.join(RAW_NASA, f"nasa_power_{key}_20190101_20241231.json")
        if not os.path.exists(fname):
            continue
        with open(fname, "r", encoding="utf-8") as f:
            data = json.load(f)

        params = data.get("properties", {}).get("parameter", {})
        dates = sorted(params.get("ALLSKY_SFC_SW_DWN", {}).keys())
        for d in dates:
            def clean_val(p_name, allow_neg=False):
                nonlocal missing_count, invalid_neg_ghi
                v = params.get(p_name, {}).get(d, -999.0)
                if v is None or v <= -900:
                    missing_count += 1
                    return ""
                if not allow_neg and v < 0:
                    invalid_neg_ghi += 1
                    return ""
                return round(float(v), 4)

            iso_date = f"{d[:4]}-{d[4:6]}-{d[6:8]}"
            rows.append({
                "date": iso_date,
                "city": meta["city"],
                "province": meta["province"],
                "latitude": meta["lat"],
                "longitude": meta["lon"],
                "allsky_ghi_kwh_m2_day": clean_val("ALLSKY_SFC_SW_DWN"),
                "clrsky_ghi_kwh_m2_day": clean_val("CLRSKY_SFC_SW_DWN"),
                "t2m_c": clean_val("T2M", allow_neg=True),
                "t2m_max_c": clean_val("T2M_MAX", allow_neg=True),
                "t2m_min_c": clean_val("T2M_MIN", allow_neg=True),
                "rh2m_pct": clean_val("RH2M"),
                "ws10m_ms": clean_val("WS10M"),
                "prectotcorr_mm_day": clean_val("PRECTOTCORR"),
                "data_type": "Satellite/Reanalysis (NASA POWER)",
            })

    fieldnames = [
        "date", "city", "province", "latitude", "longitude",
        "allsky_ghi_kwh_m2_day", "clrsky_ghi_kwh_m2_day", "t2m_c",
        "t2m_max_c", "t2m_min_c", "rh2m_pct", "ws10m_ms",
        "prectotcorr_mm_day", "data_type"
    ]
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return {"rows": len(rows), "missing_sentinels": missing_count, "invalid_negatives": invalid_neg_ghi, "file": out_csv}


def process_sbp_generation():
    os.makedirs(CURATED_DIR, exist_ok=True)
    out_csv = os.path.join(CURATED_DIR, "gold_pakistan_generation_monthly.csv")
    if not os.path.exists(RAW_SBP):
        return {"rows": 0, "file": out_csv, "status": "missing_source"}

    rows = []
    seen = set()
    dupes = 0
    with open(RAW_SBP, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            obs_date_raw = r.get("Observation Date", "").strip()
            series_key = r.get("Series Key", "").strip()
            series_name = r.get("Series name", "").strip()
            val_raw = r.get("Observation Value", "").strip()
            unit = r.get("Unit", "GWh").strip()

            try:
                dt = datetime.strptime(obs_date_raw, "%d-%b-%Y").strftime("%Y-%m-%d")
            except ValueError:
                dt = obs_date_raw

            dedup_key = (dt, series_key)
            if dedup_key in seen:
                dupes += 1
                continue
            seen.add(dedup_key)

            try:
                val = round(float(val_raw), 4) if val_raw != "" else ""
            except ValueError:
                val = ""

            rows.append({
                "date": dt,
                "series_key": series_key,
                "series_name": series_name,
                "generation_gwh": val,
                "unit": unit,
                "data_type": "Official Reported Statistics (SBP)",
            })

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["date", "series_key", "series_name", "generation_gwh", "unit", "data_type"])
        writer.writeheader()
        writer.writerows(rows)

    return {"rows": len(rows), "duplicates_removed": dupes, "file": out_csv}


def process_world_bank():
    os.makedirs(CURATED_DIR, exist_ok=True)
    out_csv = os.path.join(CURATED_DIR, "gold_pakistan_world_bank_annual.csv")
    rows = []
    for fname in sorted(os.listdir(RAW_WB)):
        if not fname.startswith("wb_PAK_") or not fname.endswith(".json"):
            continue
        with open(os.path.join(RAW_WB, fname), "r", encoding="utf-8") as f:
            payload = json.load(f)
        if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
            continue
        for rec in payload[1]:
            rows.append({
                "year": rec.get("date"),
                "indicator_id": rec.get("indicator", {}).get("id"),
                "indicator_name": rec.get("indicator", {}).get("value"),
                "value": rec.get("value") if rec.get("value") is not None else "",
                "data_type": "Official Reported Statistics (World Bank)",
            })

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["year", "indicator_id", "indicator_name", "value", "data_type"])
        writer.writeheader()
        writer.writerows(rows)

    return {"rows": len(rows), "file": out_csv}


def main():
    nasa_stats = process_nasa_power()
    sbp_stats = process_sbp_generation()
    wb_stats = process_world_bank()

    os.makedirs(META_DIR, exist_ok=True)
    dq_report = os.path.join(META_DIR, "DATA_QUALITY_REPORT.md")
    with open(dq_report, "w", encoding="utf-8") as f:
        f.write(f"""# Data Quality Report — Silver & Gold Layers

**Generated:** {datetime.now(timezone.utc).isoformat()}

## 1. NASA POWER Daily Solar & Weather (`silver_nasa_power_daily.csv`)
- **Total Standardized Rows:** {nasa_stats['rows']:,} (7 cities × 2,192 days, 2019–2024)
- **Missing Sentinel (`-999`) Values Handled:** {nasa_stats['missing_sentinels']:,} (converted to null/empty, never fabricated)
- **Invalid Negative Values Rejected:** {nasa_stats['invalid_negatives']:,}
- **Label:** Satellite/Reanalysis (NASA POWER)

## 2. State Bank of Pakistan Generation (`gold_pakistan_generation_monthly.csv`)
- **Total Standardized Rows:** {sbp_stats['rows']:,}
- **Duplicate Records Removed:** {sbp_stats['duplicates_removed']:,}
- **Label:** Official Reported Statistics (SBP)

## 3. World Bank Pakistan Indicators (`gold_pakistan_world_bank_annual.csv`)
- **Total Standardized Rows:** {wb_stats['rows']:,}
- **Label:** Official Reported Statistics (World Bank)
""")
    print("[OK] Bronze -> Silver -> Gold complete.")
    print(f"     NASA POWER: {nasa_stats['rows']} rows")
    print(f"     SBP Generation: {sbp_stats['rows']} rows")
    print(f"     World Bank: {wb_stats['rows']} rows")
    print(f"     DQ Report: {dq_report}")


if __name__ == "__main__":
    main()
