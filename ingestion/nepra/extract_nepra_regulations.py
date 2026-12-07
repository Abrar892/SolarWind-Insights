"""
Phase 3 — Step 3: NEPRA Solar & Distributed-Generation Regulations Extraction
Inspects all 12 regulatory PDFs in data/bronze/nepra/regulations/,
distinguishes Draft/Proposed from Approved/Final, checks solar relevance,
and writes Silver/Gold datasets + docs/NEPRA_REGULATORY_VERSION_HISTORY.md.
"""

import csv
import os
import re
import zlib
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REG_DIR = os.path.join(BASE_DIR, "data", "bronze", "nepra", "regulations")
REGISTRY_CSV = os.path.join(BASE_DIR, "data", "metadata", "nepra_document_registry.csv")
SILVER_REG = os.path.join(BASE_DIR, "data", "staging", "silver_nepra_regulations.csv")
GOLD_REG = os.path.join(BASE_DIR, "data", "curated", "gold_nepra_regulations.csv")
HISTORY_MD = os.path.join(BASE_DIR, "docs", "NEPRA_REGULATORY_VERSION_HISTORY.md")


def extract_pdf_text_basic(pdf_path: str) -> tuple:
    try:
        with open(pdf_path, "rb") as f:
            raw = f.read()
        streams = re.findall(b"stream[\r\n]+(.*?)[\r\n]+endstream", raw, re.DOTALL)
        texts = []
        for s in streams:
            try:
                dec = zlib.decompress(s)
                chunks = re.findall(b"\\(([^()]{2,200})\\)", dec)
                for c in chunks:
                    t = c.decode("latin-1", errors="ignore")
                    if any(ch.isalpha() for ch in t):
                        texts.append(t)
            except Exception:
                continue
        return " ".join(texts), len(texts) > 10
    except Exception:
        return "", False


def main():
    if not os.path.exists(REGISTRY_CSV):
        print("[ERR] Run inventory_nepra_documents.py first.")
        return

    with open(REGISTRY_CSV, "r", encoding="utf-8") as f:
        registry = list(csv.DictReader(f))

    rows = []
    readable = 0
    unreadable = 0

    for idx, rec in enumerate(registry, 1):
        if rec["bronze_category"] != "regulations":
            continue
        fname = rec["original_filename"]
        pdf_path = os.path.join(REG_DIR, fname)
        text, ok = extract_pdf_text_basic(pdf_path)
        if ok:
            readable += 1
        else:
            unreadable += 1

        up_text = (fname + " " + text).upper()
        is_solar = "YES" if any(k in up_text for k in ("SOLAR", "NET METERING", "NET-METERING", "PROSUMER", "DISTRIBUTED GENERATION", "PHOTOVOLTAIC")) else "NO/Unverified"

        date_match = re.search(r"(\d{2}[-.]\d{2}[-.]\d{4})", fname)
        pub_date = date_match.group(1).replace(".", "-") if date_match else "Unknown"

        rows.append({
            "regulation_id": f"REG-{len(rows)+1:03d}",
            "source_document_id": rec["source_id"],
            "original_filename": fname,
            "regulation_type": rec["document_class"],
            "publication_date": pub_date,
            "effective_date": "Unknown (Requires Legal Verification)" if rec["document_status"] in ("Draft", "Proposed") else "See Official SRO",
            "status": rec["document_status"],
            "is_solar_related": is_solar,
            "extraction_status": "Text Extracted (zlib)" if ok else "Manual Review Required (Scanned/Unreadable)",
        })

    os.makedirs(os.path.dirname(SILVER_REG), exist_ok=True)
    with open(SILVER_REG, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    os.makedirs(os.path.dirname(GOLD_REG), exist_ok=True)
    with open(GOLD_REG, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    os.makedirs(os.path.dirname(HISTORY_MD), exist_ok=True)
    with open(HISTORY_MD, "w", encoding="utf-8") as f:
        f.write(f"""# NEPRA Regulatory Version History

**Generated:** {datetime.now(timezone.utc).isoformat()}  
**Total Regulatory Documents Inspected:** {len(rows)} ({readable} text-readable, {unreadable} requiring `pdfplumber`/OCR)

| ID | Source ID | Filename | Type | Pub Date | Status | Solar Related | Extraction |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: | :--- |
""" + "\n".join(
            f"| {r['regulation_id']} | {r['source_document_id']} | `{r['original_filename']}` | {r['regulation_type']} | {r['publication_date']} | **{r['status']}** | {r['is_solar_related']} | {r['extraction_status']} |"
            for r in rows
        ) + "\n\n> **Note:** Draft and Proposed regulations (e.g., `Draft_NEPRA_(Standalone_Solar_Electric_Power_System)_Regulations_2026.pdf`) are **not** legally enforceable rules.\n")

    print(f"[OK] Processed {len(rows)} NEPRA regulatory PDFs ({readable} readable, {unreadable} unreadable).")
    print(f"     Gold regulations: {GOLD_REG}")
    print(f"     Version history: {HISTORY_MD}")


if __name__ == "__main__":
    main()
