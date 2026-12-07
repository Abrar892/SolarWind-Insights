"""
Phase 4: Kimball Data Warehouse Loader (SQLite)
Loads Dim_Date, Dim_Location, Dim_Energy_Source, Dim_Distribution_Company,
Dim_Tariff, Dim_Data_Source, Fact_Solar_Radiation, Fact_Weather, and Fact_Energy_Generation.
"""

import csv
import os
import sqlite3
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA_PATH = os.path.join(BASE_DIR, "warehouse", "schemas", "kimball_schema.sql")
DB_PATH = os.path.join(BASE_DIR, "warehouse", "pakistan_energy_dw.db")
SILVER_NASA = os.path.join(BASE_DIR, "data", "staging", "silver_nasa_power_daily.csv")
GOLD_SBP = os.path.join(BASE_DIR, "data", "curated", "gold_pakistan_generation_monthly.csv")
GOLD_EDGAR = os.path.join(BASE_DIR, "data", "curated", "gold_pakistan_emissions.csv")
NEPRA_REG = os.path.join(BASE_DIR, "data", "metadata", "nepra_document_registry.csv")
GOLD_NEPRA_ADJ = os.path.join(BASE_DIR, "data", "curated", "gold_nepra_tariff_adjustments.csv")
GOLD_NEPRA_HMP = os.path.join(BASE_DIR, "data", "curated", "gold_nepra_hourly_marginal_price.csv")
GOLD_NEPRA_REG = os.path.join(BASE_DIR, "data", "curated", "gold_nepra_regulations.csv")


def get_season_pk(month: int) -> str:
    if month in (12, 1, 2):
        return "Winter"
    if month in (3, 4):
        return "Spring"
    if month in (5, 6, 7, 8):
        return "Summer"
    return "Monsoon/Autumn"


def classify_energy_source(name: str) -> str:
    low = name.lower()
    if "total" in low:
        return "Total"
    if "import" in low:
        return "Import"
    if any(k in low for k in ("hydel", "solar", "wind", "bagasse", "renewable")):
        return "Renewable"
    return "Non-Renewable"


def ensure_date(cursor, iso_date: str) -> int:
    dt = datetime.strptime(iso_date, "%Y-%m-%d")
    date_key = int(dt.strftime("%Y%m%d"))
    cursor.execute(
        """
        INSERT OR IGNORE INTO Dim_Date (date_key, full_date, year, quarter, month, month_name, season_pakistan)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (date_key, iso_date, dt.year, (dt.month - 1) // 3 + 1, dt.month, dt.strftime("%B"), get_season_pk(dt.month)),
    )
    return date_key


def main():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        cur.executescript(f.read())

    # 1. Dim_Data_Source
    sources = [
        ("NASA POWER Daily API", "Satellite/Reanalysis", "Public Domain (NASA)"),
        ("State Bank of Pakistan (via Repo B)", "Official Reported Statistics", "GPL-3.0 / SBP Public"),
        ("EC JRC EDGAR (via Repo B)", "Official/International Inventory", "CC BY 4.0 (EC JRC)"),
        ("NEPRA / DISCO Tariff Schedule (Provisional)", "Provisional/Documented Estimate", "Public Regulatory"),
    ]
    cur.executemany("INSERT OR IGNORE INTO Dim_Data_Source (source_name, data_type, license) VALUES (?, ?, ?)", sources)
    cur.execute("SELECT source_name, source_key FROM Dim_Data_Source")
    src_map = dict(cur.fetchall())

    # 2. Dim_Distribution_Company & Dim_Tariff (Provisional/Documented)
    discos = [
        ("LESCO", "Lahore Electric Supply Company", "Punjab"),
        ("IESCO", "Islamabad Electric Supply Company", "ICT/Punjab"),
        ("KE", "K-Electric", "Sindh"),
        ("FESCO", "Faisalabad Electric Supply Company", "Punjab"),
        ("MEPCO", "Multan Electric Power Company", "Punjab"),
        ("PESCO", "Peshawar Electric Supply Company", "KPK"),
        ("QESCO", "Quetta Electric Supply Company", "Balochistan"),
    ]
    cur.executemany("INSERT OR IGNORE INTO Dim_Distribution_Company (disco_code, disco_name, province) VALUES (?, ?, ?)", discos)
    cur.execute("SELECT disco_code, disco_key FROM Dim_Distribution_Company")
    disco_map = dict(cur.fetchall())

    tariffs = [
        (disco_map["LESCO"], "Domestic Unprotected (>300 kWh)", "301-700+ kWh", 1000.0, 48.0, 22.5, "2024-07-01", None, 1, "Provisional/Documented Estimate"),
        (disco_map["LESCO"], "Commercial (A-2)", "General Commercial", 2000.0, 62.4, 22.5, "2024-07-01", None, 1, "Provisional/Documented Estimate"),
        (disco_map["IESCO"], "Domestic Unprotected (>300 kWh)", "301-700+ kWh", 1000.0, 48.0, 22.5, "2024-07-01", None, 1, "Provisional/Documented Estimate"),
        (disco_map["KE"], "Domestic Unprotected (>300 kWh)", "301-700+ kWh", 1000.0, 49.5, 22.5, "2024-07-01", None, 1, "Provisional/Documented Estimate"),
    ]
    cur.executemany(
        """
        INSERT INTO Dim_Tariff (disco_key, consumer_category, slab_description, fixed_charge_pkr, variable_rate_pkr_kwh, export_rate_pkr_kwh, effective_from, effective_to, is_current, data_status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tariffs,
    )

    # 3. Load NASA POWER -> Dim_Location, Fact_Solar_Radiation, Fact_Weather
    nasa_src_key = src_map["NASA POWER Daily API"]
    loc_cache = {}
    with open(SILVER_NASA, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            city = row["city"]
            if city not in loc_cache:
                cur.execute(
                    "INSERT OR IGNORE INTO Dim_Location (city, province, latitude, longitude) VALUES (?, ?, ?, ?)",
                    (city, row["province"], float(row["latitude"]), float(row["longitude"])),
                )
                cur.execute("SELECT location_key FROM Dim_Location WHERE city = ?", (city,))
                loc_cache[city] = cur.fetchone()[0]

            date_key = ensure_date(cur, row["date"])
            loc_key = loc_cache[city]

            def flt(v):
                return float(v) if v != "" else None

            cur.execute(
                """
                INSERT OR IGNORE INTO Fact_Solar_Radiation (date_key, location_key, source_key, allsky_ghi_kwh_m2_day, clrsky_ghi_kwh_m2_day)
                VALUES (?, ?, ?, ?, ?)
                """,
                (date_key, loc_key, nasa_src_key, flt(row["allsky_ghi_kwh_m2_day"]), flt(row["clrsky_ghi_kwh_m2_day"])),
            )
            cur.execute(
                """
                INSERT OR IGNORE INTO Fact_Weather (date_key, location_key, source_key, t2m_c, t2m_max_c, t2m_min_c, rh2m_pct, ws10m_ms, prectotcorr_mm_day)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    date_key, loc_key, nasa_src_key,
                    flt(row["t2m_c"]), flt(row["t2m_max_c"]), flt(row["t2m_min_c"]),
                    flt(row["rh2m_pct"]), flt(row["ws10m_ms"]), flt(row["prectotcorr_mm_day"]),
                ),
            )

    # 4. Load SBP Generation -> Dim_Energy_Source, Fact_Energy_Generation
    sbp_src_key = src_map["State Bank of Pakistan (via Repo B)"]
    es_cache = {}
    with open(GOLD_SBP, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sk = row["series_key"]
            if sk not in es_cache:
                cat = classify_energy_source(row["series_name"])
                cur.execute(
                    "INSERT OR IGNORE INTO Dim_Energy_Source (series_key, source_name, category) VALUES (?, ?, ?)",
                    (sk, row["series_name"], cat),
                )
                cur.execute("SELECT energy_source_key FROM Dim_Energy_Source WHERE series_key = ?", (sk,))
                es_cache[sk] = cur.fetchone()[0]

            date_key = ensure_date(cur, row["date"])
            gen_val = float(row["generation_gwh"]) if row["generation_gwh"] != "" else None
            cur.execute(
                """
                INSERT OR IGNORE INTO Fact_Energy_Generation (date_key, energy_source_key, source_key, generation_gwh)
                VALUES (?, ?, ?, ?)
                """,
                (date_key, es_cache[sk], sbp_src_key, gen_val),
            )

    # 5. Load EDGAR CO2 -> Fact_Emissions
    edgar_src_key = src_map["EC JRC EDGAR (via Repo B)"]
    if os.path.exists(GOLD_EDGAR):
        with open(GOLD_EDGAR, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                val = float(row["fossil_co2_mt"]) if row["fossil_co2_mt"] != "" else None
                cur.execute(
                    """
                    INSERT OR IGNORE INTO Fact_Emissions (year, country_code, source_key, fossil_co2_mt, unit)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (int(row["year"]), row["country_code"], edgar_src_key, val, row["unit"]),
                )

    # 6. Load NEPRA Regulatory Documents & Tariff Adjustments
    if os.path.exists(NEPRA_REG):
        with open(NEPRA_REG, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                cur.execute(
                    """
                    INSERT OR IGNORE INTO Dim_Regulatory_Document
                    (source_document_id, original_filename, bronze_category, document_class, document_status, sha256)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (row["source_id"], row["original_filename"], row["bronze_category"], row["document_class"], row["document_status"], row["sha256"]),
                )
    cur.execute("SELECT source_document_id, doc_key FROM Dim_Regulatory_Document")
    doc_map = dict(cur.fetchall())

    if os.path.exists(GOLD_NEPRA_ADJ):
        with open(GOLD_NEPRA_ADJ, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                dk = doc_map.get(row["source_document_id"])
                if not dk:
                    continue
                rate = float(row["extracted_rate_pkr_per_kwh"]) if row["extracted_rate_pkr_per_kwh"] != "" else None
                cur.execute(
                    """
                    INSERT OR IGNORE INTO Fact_Tariff_Adjustment
                    (doc_key, disco_code, adjustment_type, applicable_billing_month, document_date, extracted_rate_pkr_per_kwh, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (dk, row["disco"], row["adjustment_type"], row["applicable_billing_month"], row["document_date"], rate, row["status"]),
                )

    # 7. Load NEPRA Hourly Marginal Price -> Fact_Hourly_Market_Price
    if os.path.exists(GOLD_NEPRA_HMP):
        with open(GOLD_NEPRA_HMP, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader, None)  # skip header
            hmp_rows = []
            for r in reader:
                if len(r) >= 3 and r[0] != "":
                    try:
                        dk_date = ensure_date(cur, r[0])
                        hmp_rows.append((dk_date, r[0], int(float(r[1])), float(r[2]) if r[2] != "" else None))
                    except ValueError:
                        continue
            cur.executemany(
                "INSERT OR IGNORE INTO Fact_Hourly_Market_Price (date_key, event_date, hour_no, marginal_price_pkr_kwh) VALUES (?, ?, ?, ?)",
                hmp_rows,
            )

    # 8. Load NEPRA Regulatory Rules -> Fact_Regulatory_Rule
    if os.path.exists(GOLD_NEPRA_REG):
        with open(GOLD_NEPRA_REG, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                dk = doc_map.get(row["source_document_id"])
                if not dk:
                    continue
                cur.execute(
                    """
                    INSERT OR IGNORE INTO Fact_Regulatory_Rule
                    (doc_key, regulation_type, publication_date, effective_date, status, is_solar_related)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (dk, row["regulation_type"], row["publication_date"], row["effective_date"], row["status"], row["is_solar_related"]),
                )

    conn.commit()

    # Verification counts
    for tbl in ["Dim_Date", "Dim_Location", "Dim_Energy_Source", "Dim_Tariff", "Dim_Regulatory_Document", "Fact_Solar_Radiation", "Fact_Weather", "Fact_Energy_Generation", "Fact_Emissions", "Fact_Tariff_Adjustment", "Fact_Hourly_Market_Price", "Fact_Regulatory_Rule"]:
        cur.execute(f"SELECT COUNT(*) FROM {tbl}")
        print(f"  {tbl}: {cur.fetchone()[0]:,} rows")

    conn.close()
    print(f"[OK] Kimball Data Warehouse built at: {DB_PATH}")


if __name__ == "__main__":
    main()
