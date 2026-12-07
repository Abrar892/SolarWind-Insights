-- ============================================================================
-- Pakistan Solar & Energy Cost Intelligence Platform
-- Kimball Dimensional Data Warehouse Schema (SQLite / ANSI SQL)
-- ============================================================================
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS Dim_Date (
    date_key INTEGER PRIMARY KEY,          -- YYYYMMDD
    full_date TEXT NOT NULL UNIQUE,        -- YYYY-MM-DD
    year INTEGER NOT NULL,
    quarter INTEGER NOT NULL,
    month INTEGER NOT NULL,
    month_name TEXT NOT NULL,
    season_pakistan TEXT NOT NULL          -- Winter, Spring, Summer, Monsoon/Autumn
);

CREATE TABLE IF NOT EXISTS Dim_Location (
    location_key INTEGER PRIMARY KEY AUTOINCREMENT,
    city TEXT NOT NULL UNIQUE,
    province TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS Dim_Energy_Source (
    energy_source_key INTEGER PRIMARY KEY AUTOINCREMENT,
    series_key TEXT NOT NULL UNIQUE,
    source_name TEXT NOT NULL,
    category TEXT NOT NULL                 -- Renewable, Non-Renewable, Total, Import
);

CREATE TABLE IF NOT EXISTS Dim_Distribution_Company (
    disco_key INTEGER PRIMARY KEY AUTOINCREMENT,
    disco_code TEXT NOT NULL UNIQUE,       -- LESCO, IESCO, KE, FESCO, MEPCO, PESCO, QESCO
    disco_name TEXT NOT NULL,
    province TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS Dim_Tariff (
    tariff_key INTEGER PRIMARY KEY AUTOINCREMENT,
    disco_key INTEGER NOT NULL,
    consumer_category TEXT NOT NULL,       -- Domestic Protected, Domestic Unprotected, Commercial, Industrial
    slab_description TEXT NOT NULL,
    fixed_charge_pkr REAL NOT NULL,
    variable_rate_pkr_kwh REAL NOT NULL,
    export_rate_pkr_kwh REAL NOT NULL,
    effective_from TEXT NOT NULL,
    effective_to TEXT,
    is_current INTEGER NOT NULL DEFAULT 1,
    data_status TEXT NOT NULL,             -- Provisional/Documented Estimate vs Official SRO
    FOREIGN KEY (disco_key) REFERENCES Dim_Distribution_Company(disco_key)
);

CREATE TABLE IF NOT EXISTS Dim_Data_Source (
    source_key INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name TEXT NOT NULL UNIQUE,
    data_type TEXT NOT NULL,               -- Satellite/Reanalysis, Official Reported Statistics, Market Estimate
    license TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS Fact_Solar_Radiation (
    radiation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    date_key INTEGER NOT NULL,
    location_key INTEGER NOT NULL,
    source_key INTEGER NOT NULL,
    allsky_ghi_kwh_m2_day REAL,
    clrsky_ghi_kwh_m2_day REAL,
    FOREIGN KEY (date_key) REFERENCES Dim_Date(date_key),
    FOREIGN KEY (location_key) REFERENCES Dim_Location(location_key),
    FOREIGN KEY (source_key) REFERENCES Dim_Data_Source(source_key),
    UNIQUE(date_key, location_key)
);

CREATE TABLE IF NOT EXISTS Fact_Weather (
    weather_id INTEGER PRIMARY KEY AUTOINCREMENT,
    date_key INTEGER NOT NULL,
    location_key INTEGER NOT NULL,
    source_key INTEGER NOT NULL,
    t2m_c REAL,
    t2m_max_c REAL,
    t2m_min_c REAL,
    rh2m_pct REAL,
    ws10m_ms REAL,
    prectotcorr_mm_day REAL,
    FOREIGN KEY (date_key) REFERENCES Dim_Date(date_key),
    FOREIGN KEY (location_key) REFERENCES Dim_Location(location_key),
    FOREIGN KEY (source_key) REFERENCES Dim_Data_Source(source_key),
    UNIQUE(date_key, location_key)
);

CREATE TABLE IF NOT EXISTS Fact_Energy_Generation (
    generation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    date_key INTEGER NOT NULL,
    energy_source_key INTEGER NOT NULL,
    source_key INTEGER NOT NULL,
    generation_gwh REAL,
    FOREIGN KEY (date_key) REFERENCES Dim_Date(date_key),
    FOREIGN KEY (energy_source_key) REFERENCES Dim_Energy_Source(energy_source_key),
    FOREIGN KEY (source_key) REFERENCES Dim_Data_Source(source_key),
    UNIQUE(date_key, energy_source_key)
);

CREATE TABLE IF NOT EXISTS Fact_Emissions (
    emission_id INTEGER PRIMARY KEY AUTOINCREMENT,
    year INTEGER NOT NULL,
    country_code TEXT NOT NULL,
    source_key INTEGER NOT NULL,
    fossil_co2_mt REAL,
    unit TEXT NOT NULL,
    FOREIGN KEY (source_key) REFERENCES Dim_Data_Source(source_key),
    UNIQUE(year, country_code)
);

CREATE TABLE IF NOT EXISTS Dim_Regulatory_Document (
    doc_key INTEGER PRIMARY KEY AUTOINCREMENT,
    source_document_id TEXT NOT NULL UNIQUE,
    original_filename TEXT NOT NULL,
    bronze_category TEXT NOT NULL,
    document_class TEXT NOT NULL,
    document_status TEXT NOT NULL,
    sha256 TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS Fact_Tariff_Adjustment (
    adjustment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_key INTEGER NOT NULL,
    disco_code TEXT NOT NULL,
    adjustment_type TEXT NOT NULL,
    applicable_billing_month TEXT,
    document_date TEXT,
    extracted_rate_pkr_per_kwh REAL,
    status TEXT NOT NULL,
    FOREIGN KEY (doc_key) REFERENCES Dim_Regulatory_Document(doc_key),
    UNIQUE(doc_key, disco_code, adjustment_type)
);

CREATE TABLE IF NOT EXISTS Fact_Hourly_Market_Price (
    market_price_id INTEGER PRIMARY KEY AUTOINCREMENT,
    date_key INTEGER NOT NULL,
    event_date TEXT NOT NULL,
    hour_no INTEGER NOT NULL,
    marginal_price_pkr_kwh REAL,
    FOREIGN KEY (date_key) REFERENCES Dim_Date(date_key),
    UNIQUE(date_key, hour_no)
);

CREATE TABLE IF NOT EXISTS Fact_Regulatory_Rule (
    rule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_key INTEGER NOT NULL,
    regulation_type TEXT NOT NULL,
    publication_date TEXT,
    effective_date TEXT,
    status TEXT NOT NULL,
    is_solar_related TEXT NOT NULL,
    FOREIGN KEY (doc_key) REFERENCES Dim_Regulatory_Document(doc_key),
    UNIQUE(doc_key)
);

CREATE INDEX IF NOT EXISTS idx_solar_loc_date ON Fact_Solar_Radiation(location_key, date_key);
CREATE INDEX IF NOT EXISTS idx_weather_loc_date ON Fact_Weather(location_key, date_key);
CREATE INDEX IF NOT EXISTS idx_gen_src_date ON Fact_Energy_Generation(energy_source_key, date_key);
