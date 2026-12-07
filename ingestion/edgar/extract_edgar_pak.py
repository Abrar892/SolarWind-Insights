"""
Extracts Pakistan (PAK) historical fossil CO2 emissions from EDGAR_CO2.xlsx
using Python's built-in zipfile and xml.etree.ElementTree (zero external dependencies).
Outputs to data/curated/gold_pakistan_emissions.csv.
"""

import csv
import os
import xml.etree.ElementTree as ET
import zipfile

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
XLSX_PATH = os.path.join(BASE_DIR, "research", "repository_b", "DATASET", "EDGAR_CO2.xlsx")
OUT_CSV = os.path.join(BASE_DIR, "data", "curated", "gold_pakistan_emissions.csv")


def read_shared_strings(z: zipfile.ZipFile):
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    root = ET.fromstring(z.read("xl/sharedStrings.xml"))
    strings = []
    for si in root:
        parts = [t.text or "" for t in si.iter() if t.tag.endswith("t")]
        strings.append("".join(parts))
    return strings


def col_index(cell_ref: str) -> int:
    col = "".join(c for c in cell_ref if c.isalpha())
    idx = 0
    for c in col:
        idx = idx * 26 + (ord(c.upper()) - ord("A") + 1)
    return idx - 1


def parse_sheet(z: zipfile.ZipFile, sheet_path: str, shared: list):
    root = ET.fromstring(z.read(sheet_path))
    rows = []
    for row_el in root.iter():
        if not row_el.tag.endswith("row"):
            continue
        row_vals = {}
        for c_el in row_el:
            ref = c_el.attrib.get("r", "")
            ctype = c_el.attrib.get("t", "")
            v_el = next((x for x in c_el if x.tag.endswith("v")), None)
            if v_el is None or v_el.text is None:
                continue
            val = v_el.text
            if ctype == "s":
                val = shared[int(val)]
            row_vals[col_index(ref)] = val
        if row_vals:
            max_idx = max(row_vals.keys())
            rows.append([row_vals.get(i, "") for i in range(max_idx + 1)])
    return rows


def main():
    with zipfile.ZipFile(XLSX_PATH, "r") as z:
        shared = read_shared_strings(z)
        # sheet3 is fossil_CO2_totals_by_country
        rows = parse_sheet(z, "xl/worksheets/sheet3.xml", shared)

    header_idx = None
    for i, r in enumerate(rows[:15]):
        if "Country" in r or "ISO" in r or "EDGAR Country Code" in r:
            header_idx = i
            break
    if header_idx is None:
        print("[ERR] Could not locate header row in EDGAR sheet3.xml")
        return

    headers = rows[header_idx]
    pak_row = None
    for r in rows[header_idx + 1 :]:
        if "PAK" in r or "Pakistan" in r:
            pak_row = r
            break

    if not pak_row:
        print("[ERR] Pakistan row not found in EDGAR_CO2.xlsx")
        return

    os.makedirs(os.path.dirname(OUT_CSV), exist_ok=True)
    out_rows = []
    for col_name, val in zip(headers, pak_row):
        if str(col_name).isdigit() and 1970 <= int(col_name) <= 2030:
            out_rows.append({
                "year": int(col_name),
                "country_code": "PAK",
                "country_name": "Pakistan",
                "fossil_co2_mt": round(float(val), 4) if val != "" else "",
                "unit": "Mt CO2/yr",
                "data_type": "Official/International Inventory (EC JRC EDGAR)",
            })

    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["year", "country_code", "country_name", "fossil_co2_mt", "unit", "data_type"])
        writer.writeheader()
        writer.writerows(out_rows)

    print(f"[OK] Extracted {len(out_rows)} annual Pakistan CO2 records -> {OUT_CSV}")


if __name__ == "__main__":
    main()
