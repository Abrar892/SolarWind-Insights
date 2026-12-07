"""
Phase 3 — Step 2: NEPRA Tariffs & Adjustments Extraction (Silver & Gold)
Inspects all 28 PDFs in data/bronze/nepra/tariffs/ using built-in zlib PDF stream
decompression, extracts document metadata, FCA/QTA adjustment rates where readable,
and flags unreadable/scanned PDFs for manual review without fabricating values.
"""

import csv
import os
import re
import zlib
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARIFFS_DIR = os.path.join(BASE_DIR, "data", "bronze", "nepra", "tariffs")
REGISTRY_CSV = os.path.join(BASE_DIR, "data", "metadata", "nepra_document_registry.csv")
SILVER_TARIFFS = os.path.join(BASE_DIR, "data", "staging", "silver_nepra_tariffs_metadata.csv")
GOLD_ADJ = os.path.join(BASE_DIR, "data", "curated", "gold_nepra_tariff_adjustments.csv")


def extract_pdf_text_basic(pdf_path: str) -> tuple:
    """Extracts ASCII/Latin text from FlateDecode PDF streams using built-in zlib."""
    try:
        with open(pdf_path, "rb") as f:
            raw = f.read()
        streams = re.findall(b"stream[\r\n]+(.*?)[\r\n]+endstream", raw, re.DOTALL)
        texts = []
        for s in streams:
            try:
                dec = zlib.decompress(s)
                # Extract text inside parentheses (...) in PDF content streams
                chunks = re.findall(b"\\(([^()]{2,200})\\)", dec)
                for c in chunks:
                    t = c.decode("latin-1", errors="ignore")
                    if any(ch.isalpha() for ch in t):
                        texts.append(t)
            except Exception:
                continue
        joined = " ".join(texts)
        return joined, len(texts) > 10
    except Exception:
        return "", False


def parse_adjustment_info(fname: str, text: str, source_id: str, disco: str, status: str) -> dict:
    up = fname.upper()
    adj_type = "FCA" if "FCA" in up else ("QTA" if ("QTA" in up or "QUARTER" in up or "ADJ" in up) else ("MFPA" if "MFPA" in up else "Tariff Schedule"))

    # Look for billing month in filename
    month_match = re.search(r"(JAN|FEB|MAR|APR|MAY|JUN|JUNE|JUL|JULY|AUG|SEP|SEPT|OCT|NOV|DEC)[_-]?(\d{2,4})", up)
    billing_month = f"{month_match.group(1)}-{month_match.group(2)}" if month_match else ""

    # Look for date in filename (DD-MM-YYYY or DD.MM.YYYY)
    date_match = re.search(r"(\d{2}[-.]\d{2}[-.]\d{4})", fname)
    doc_date = date_match.group(1).replace(".", "-") if date_match else ""

    # Look for Rs./kWh or PKR/kWh rate in extracted text
    rate_match = re.search(r"(?:Rs\.?|PKR)\s*([-+]?\d+\.\d{2,4})\s*(?:/|\s*per\s*)kWh", text, re.I)
    rate_val = rate_match.group(1) if rate_match else ""

    return {
        "source_document_id": source_id,
        "original_filename": fname,
        "disco": disco or "Unknown",
        "adjustment_type": adj_type,
        "applicable_billing_month": billing_month,
        "document_date": doc_date,
        "extracted_rate_pkr_per_kwh": rate_val,
        "status": status,
        "extraction_method": "zlib_stream_text" if text else "unreadable_requires_pdfplumber",
    }


def main():
    if not os.path.exists(REGISTRY_CSV):
        print("[ERR] Run inventory_nepra_documents.py first.")
        return

    with open(REGISTRY_CSV, "r", encoding="utf-8") as f:
        registry = list(csv.DictReader(f))

    tariff_rows = []
    adj_rows = []
    readable_count = 0
    unreadable_count = 0

    for rec in registry:
        if rec["bronze_category"] != "tariffs":
            continue
        fname = rec["original_filename"]
        pdf_path = os.path.join(TARIFFS_DIR, fname)
        text, ok = extract_pdf_text_basic(pdf_path)
        if ok:
            readable_count += 1
        else:
            unreadable_count += 1

        info = parse_adjustment_info(fname, text, rec["source_id"], rec["disco"], rec["document_status"])
        tariff_rows.append(info)
        if info["adjustment_type"] in ("FCA", "QTA", "MFPA"):
            adj_rows.append(info)

    os.makedirs(os.path.dirname(SILVER_TARIFFS), exist_ok=True)
    if tariff_rows:
        with open(SILVER_TARIFFS, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(tariff_rows[0].keys()))
            writer.writeheader()
            writer.writerows(tariff_rows)

    os.makedirs(os.path.dirname(GOLD_ADJ), exist_ok=True)
    if adj_rows:
        with open(GOLD_ADJ, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(adj_rows[0].keys()))
            writer.writeheader()
            writer.writerows(adj_rows)

    print(f"[OK] Processed {len(tariff_rows)} NEPRA tariff/adjustment PDFs.")
    print(f"     Text-readable via zlib: {readable_count} | Needs pdfplumber/OCR: {unreadable_count}")
    print(f"     Silver metadata: {SILVER_TARIFFS}")
    print(f"     Gold adjustments: {GOLD_ADJ} ({len(adj_rows)} FCA/QTA/MFPA records)")


if __name__ == "__main__":
    main()
