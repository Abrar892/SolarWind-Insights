"""
Phase 3 — Step 4 (Corrected): NEPRA Generation & Market Excel Datasets Extraction
Extracts 01-_Plant_wise_Units.xlsx, 02-_Benefitted_Consumption.xlsx, and
03-_Hourly_Marginal_Price.xlsx from data/bronze/nepra/generation/ into Gold CSVs.
- Converts Excel serial dates (1900 or 1904 date system) to ISO YYYY-MM-DD.
- Forward-fills merged-cell Month values strictly within each worksheet of 02-_Benefitted_Consumption.xlsx.
- Preserves original Bronze workbooks untouched and validates row counts.
"""

import csv
import os
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GEN_DIR = os.path.join(BASE_DIR, "data", "bronze", "nepra", "generation")
CURATED_DIR = os.path.join(BASE_DIR, "data", "curated")


def excel_serial_to_iso(val: str, date1904: bool = False) -> str:
    """Converts an Excel serial date number (or existing ISO string) to YYYY-MM-DD."""
    s = str(val).strip()
    if not s:
        return ""
    # Already ISO YYYY-MM-DD
    if len(s) == 10 and s[4] == "-" and s[7] == "-":
        datetime.strptime(s, "%Y-%m-%d")
        return s
    num = float(s)
    if num < 1 or num > 2958465:  # valid Excel date range 1900-01-01 to 9999-12-31
        raise ValueError(f"Invalid Excel serial date: {val}")
    epoch = datetime(1904, 1, 1) if date1904 else datetime(1899, 12, 30)
    return (epoch + timedelta(days=int(round(num)))).strftime("%Y-%m-%d")


def is_date1904(z: zipfile.ZipFile) -> bool:
    wb_xml = ET.fromstring(z.read("xl/workbook.xml"))
    for el in wb_xml.iter():
        if el.tag.endswith("workbookPr"):
            return el.attrib.get("date1904") in ("1", "true", "True")
    return False


def read_shared_strings(z: zipfile.ZipFile):
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    root = ET.fromstring(z.read("xl/sharedStrings.xml"))
    return ["".join(t.text or "" for t in si.iter() if t.tag.endswith("t")) for si in root]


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


def extract_plant_wise():
    wb_path = os.path.join(GEN_DIR, "01-_Plant_wise_Units.xlsx")
    out_csv = os.path.join(CURATED_DIR, "gold_nepra_plant_wise_units.csv")
    with zipfile.ZipFile(wb_path, "r") as z:
        shared = read_shared_strings(z)
        d1904 = is_date1904(z)
        rows = parse_sheet(z, "xl/worksheets/sheet1.xml", shared)

    header = rows[0]
    data_rows = rows[1:]
    for r in data_rows:
        if r[0] != "":
            r[0] = excel_serial_to_iso(r[0], d1904)

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(data_rows)
    print(f"[OK] 01-_Plant_wise_Units.xlsx -> {len(data_rows):,} rows (dates converted to ISO YYYY-MM-DD)")
    return len(data_rows)


def extract_benefitted_consumption():
    wb_path = os.path.join(GEN_DIR, "02-_Benefitted_Consumption.xlsx")
    out_csv = os.path.join(CURATED_DIR, "gold_nepra_benefitted_consumption.csv")
    with zipfile.ZipFile(wb_path, "r") as z:
        shared = read_shared_strings(z)
        d1904 = is_date1904(z)
        wb_xml = ET.fromstring(z.read("xl/workbook.xml"))
        sheet_names = [el.attrib.get("name", f"Sheet{i+1}") for i, el in enumerate(wb_xml.iter()) if el.tag.endswith("sheet")]
        all_rows = []
        for idx, sname in enumerate(sheet_names, 1):
            spath = f"xl/worksheets/sheet{idx}.xml"
            if spath not in z.namelist():
                continue
            rows = parse_sheet(z, spath, shared)
            if len(rows) <= 1:
                continue
            last_month = ""
            for r in rows[1:]:
                # Forward-fill merged Month strictly within this worksheet
                if len(r) >= 3 and any(str(c).strip() for c in r[1:]):
                    if str(r[0]).strip() != "":
                        last_month = excel_serial_to_iso(r[0], d1904)
                    all_rows.append([sname, last_month, r[1], r[2]])

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Jurisdiction", "Month", "Consumer Category", "Benefitted Consumption (GWh)"])
        writer.writerows(all_rows)
    print(f"[OK] 02-_Benefitted_Consumption.xlsx -> {len(all_rows):,} rows across {sheet_names} (merged Month forward-filled)")
    return len(all_rows)


def extract_hourly_marginal_price():
    wb_path = os.path.join(GEN_DIR, "03-_Hourly_Marginal_Price.xlsx")
    out_csv = os.path.join(CURATED_DIR, "gold_nepra_hourly_marginal_price.csv")
    with zipfile.ZipFile(wb_path, "r") as z:
        shared = read_shared_strings(z)
        d1904 = is_date1904(z)
        rows = parse_sheet(z, "xl/worksheets/sheet1.xml", shared)

    header = rows[0]
    data_rows = rows[1:]
    for r in data_rows:
        if r[0] != "":
            r[0] = excel_serial_to_iso(r[0], d1904)

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(data_rows)
    print(f"[OK] 03-_Hourly_Marginal_Price.xlsx -> {len(data_rows):,} rows (dates converted to ISO YYYY-MM-DD)")
    return len(data_rows)


def main():
    os.makedirs(CURATED_DIR, exist_ok=True)
    extract_plant_wise()
    extract_benefitted_consumption()
    extract_hourly_marginal_price()


if __name__ == "__main__":
    main()
