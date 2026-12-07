"""
Phase 3 — Step 1: NEPRA Document Inventory, SHA-256 Deduplication, and Bronze Classification
Scans data/raw/nepra/official_source_pages/, computes SHA-256 hashes,
classifies documents into Bronze categories (tariffs, regulations, distribution,
generation, transmission, other_reports), copies (never moves/deletes) into
data/bronze/nepra/, and writes data/metadata/nepra_document_registry.csv
and docs/NEPRA_DOCUMENT_INVENTORY.md.
"""

import csv
import hashlib
import os
import shutil
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW_NEPRA = os.path.join(BASE_DIR, "data", "raw", "nepra", "official_source_pages")
BRONZE_NEPRA = os.path.join(BASE_DIR, "data", "bronze", "nepra")
REGISTRY_CSV = os.path.join(BASE_DIR, "data", "metadata", "nepra_document_registry.csv")
INVENTORY_MD = os.path.join(BASE_DIR, "docs", "NEPRA_DOCUMENT_INVENTORY.md")

DISCOS = ["IESCO", "LESCO", "GEPCO", "FESCO", "MEPCO", "PESCO", "HESCO", "SEPCO", "QESCO", "TESCO", "K-ELECTRIC", "KE"]


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect_xlsx_sheets(path: str) -> str:
    try:
        with zipfile.ZipFile(path, "r") as z:
            wb = ET.fromstring(z.read("xl/workbook.xml"))
            sheets = [el.attrib.get("name", "") for el in wb.iter() if el.tag.endswith("sheet")]
            return "; ".join(sheets)
    except Exception:
        return "Unreadable XLSX"


def classify_document(fname: str) -> tuple:
    up = fname.upper()
    # Determine DISCO
    disco = "National/XWDISCOs" if "XWDISCO" in up else ""
    for d in DISCOS:
        if d in up:
            disco = "K-Electric" if d in ("K-ELECTRIC", "KE") else d
            break

    # Determine category, class, and status
    if fname.lower().endswith((".xlsx", ".xls", ".csv")):
        return "generation", "Generation / Market Dataset", "Accessed (Excel/CSV)", disco
    if any(k in up for k in ("SRO_", "REGULATION", "CSM", "AMENDMENT")):
        status = "Draft" if "DRAFT" in up else ("Proposed" if "PROPOSED" in up else "Approved/Final (Verify Scope)")
        doc_class = "Draft Regulation" if "DRAFT" in up else ("Consumer Service Manual" if "CSM" in up else "Regulatory SRO / Amendment")
        return "regulations", doc_class, status, disco
    if any(k in up for k in ("FCA", "QTA", "QUARTERLY", "MFPA", "ADJUSTMENT", "TARIFF", "TRF-100", "INCREMENTAL", "ENERGY_PURCHASE")):
        if "REQUEST" in up or "SENT_TO_NEPRA" in up:
            status = "Application/Petition"
            doc_class = "Tariff Application/Petition"
        elif "DECISION" in up or "TRF-100" in up or "REVISED" in up:
            status = "Approved/Final"
            doc_class = "Fuel/Quarterly Tariff Adjustment"
        else:
            status = "Unknown — requires manual verification"
            doc_class = "Tariff / Pricing Document"
        return "tariffs", doc_class, status, disco
    if any(d + ".PDF" == up for d in DISCOS):
        return "tariffs", "Consumer-End Tariff Schedule", "Approved/Final (Verify Effective Date)", disco
    if any(k in up for k in ("ISSUES_FOR_HEARING", "HEARING", "LAD-", "DISTRIBUTION", "LOSSES")):
        doc_class = "Hearing Notice" if "HEARING" in up else "Distribution Performance / Order"
        status = "Hearing Notice" if "HEARING" in up else "Approved/Final"
        return "distribution", doc_class, status, disco
    if any(k in up for k in ("IGCEP", "NTDC", "TRANSMISSION")):
        return "transmission", "Transmission / IGCEP Report", "Approved/Final", disco
    if any(k in up for k in ("PPP_REPORT", "GPP-", "ISP", "PLANT", "GENERATION")):
        return "generation", "Generation / Power Plant Report", "Approved/Final", disco

    return "other_reports", "Other Regulatory Document", "Unknown — requires manual verification", disco


def main():
    if not os.path.exists(RAW_NEPRA):
        print(f"[ERR] Source directory not found: {RAW_NEPRA}")
        return

    categories = ["tariffs", "regulations", "distribution", "generation", "transmission", "other_reports"]
    for c in categories:
        os.makedirs(os.path.join(BRONZE_NEPRA, c), exist_ok=True)

    seen_hashes = {}
    records = []
    cat_counts = {c: 0 for c in categories}
    dup_count = 0

    files = sorted(
        f for f in os.listdir(RAW_NEPRA)
        if os.path.isfile(os.path.join(RAW_NEPRA, f))
    )

    for idx, fname in enumerate(files, 1):
        src_path = os.path.join(RAW_NEPRA, fname)
        fhash = sha256_file(src_path)
        fsize = os.path.getsize(src_path)
        ext = os.path.splitext(fname)[1].lower().lstrip(".")
        is_dup = fhash in seen_hashes
        dup_of = seen_hashes[fhash] if is_dup else ""
        if is_dup:
            dup_count += 1
        else:
            seen_hashes[fhash] = fname

        cat, doc_class, doc_status, disco = classify_document(fname)
        cat_counts[cat] += 1

        bronze_dest = os.path.join(BRONZE_NEPRA, cat, fname)
        if not os.path.exists(bronze_dest):
            shutil.copy2(src_path, bronze_dest)

        extra_info = inspect_xlsx_sheets(src_path) if ext in ("xlsx", "xlsm") else ""

        records.append({
            "source_id": f"NEPRA-{idx:03d}",
            "original_filename": fname,
            "bronze_category": cat,
            "document_class": doc_class,
            "document_status": doc_status,
            "disco": disco,
            "file_format": ext.upper(),
            "file_size_bytes": fsize,
            "sha256": fhash,
            "is_duplicate": "YES" if is_dup else "NO",
            "duplicate_of": dup_of,
            "extra_metadata": extra_info,
            "extraction_status": "Pending PDF/Excel Extraction",
            "retrieved_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        })

    os.makedirs(os.path.dirname(REGISTRY_CSV), exist_ok=True)
    fieldnames = list(records[0].keys()) if records else []
    with open(REGISTRY_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    os.makedirs(os.path.dirname(INVENTORY_MD), exist_ok=True)
    with open(INVENTORY_MD, "w", encoding="utf-8") as f:
        f.write(f"""# NEPRA Document Inventory & Classification Report

**Generated:** {datetime.now(timezone.utc).isoformat()}  
**Source Directory:** `data/raw/nepra/official_source_pages/`  
**Bronze Directory:** `data/bronze/nepra/`  
**Total Files Inspected:** {len(records)}  
**Unique Files (by SHA-256):** {len(seen_hashes)}  
**Exact Duplicates Detected:** {dup_count}

## Classification Summary by Bronze Category
| Bronze Category | File Count |
| :--- | :---: |
""" + "\n".join(f"| `{c}` | {cat_counts[c]} |" for c in categories) + "\n\n## Excel Workbooks Inspected\n" + "\n".join(
            f"- `{r['original_filename']}`: Worksheets = `{r['extra_metadata']}`"
            for r in records if r["extra_metadata"]
        ) + f"\n\nFull machine-readable registry: `data/metadata/nepra_document_registry.csv`\n")

    print(f"[OK] Inspected {len(records)} NEPRA files ({len(seen_hashes)} unique, {dup_count} duplicates).")
    for c in categories:
        print(f"  {c}: {cat_counts[c]}")
    print(f"[OK] Registry: {REGISTRY_CSV}")
    print(f"[OK] Inventory: {INVENTORY_MD}")


if __name__ == "__main__":
    main()
