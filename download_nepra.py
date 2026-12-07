#!/usr/bin/env python3
"""
Download a curated set of official NEPRA source pages and linked project-relevant files.
Designed for Windows Python. Downloads only from nepra.org.pk / www.nepra.org.pk.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse, unquote

import requests
from bs4 import BeautifulSoup

ROOT = Path.cwd() / "data" / "raw" / "nepra"
META = ROOT / "_metadata"
TIMEOUT = 45
MAX_BYTES = 120 * 1024 * 1024
MAX_FILES_PER_PAGE = 250
DELAY_SECONDS = 0.25

# Official NEPRA index pages verified as relevant to this project.
SEED_PAGES = {
    "home": "https://nepra.org.pk/",
    "legal": "https://nepra.org.pk/Legal.php",
    "electricity_bill_tariff_history": "https://nepra.org.pk/consumer%20affairs/Electricity%20Bill.php",
    "performance_reports": "https://nepra.org.pk/publications/Performance%20Reports.php",
    "state_of_industry_reports": "https://nepra.org.pk/publications/State%20of%20Industry%20Reports.php",
    "distributed_generation_register": "https://nepra.org.pk/licensing/Generation%20Distributed%20Generation.php",
    "news": "https://nepra.org.pk/news.php",
    "tariff_iesco": "https://nepra.org.pk/tariff/Distribution%20IESCO.php",
    "tariff_lesco": "https://nepra.org.pk/tariff/Distribution%20LESCO.php",
    "tariff_gepco": "https://nepra.org.pk/tariff/Distribution%20GEPCO.php",
    "tariff_fesco": "https://nepra.org.pk/tariff/Distribution%20FESCO.php",
    "tariff_mepco": "https://nepra.org.pk/tariff/Distribution%20MEPCO.php",
    "tariff_pesco": "https://nepra.org.pk/tariff/Distribution%20PESCO.php",
    "tariff_hesco": "https://nepra.org.pk/tariff/Distribution%20HESCO.php",
    "tariff_sepco": "https://nepra.org.pk/tariff/Distribution%20SEPCO.php",
    "tariff_tesco": "https://nepra.org.pk/tariff/Distribution%20TESCO.php",
    "tariff_qesco": "https://nepra.org.pk/tariff/Distribution%20QESCO.php",
    "tariff_kelectric": "https://nepra.org.pk/tariff/Distribution%20K-Electric.php",
}

FILE_EXTS = {".pdf", ".xls", ".xlsx", ".csv", ".doc", ".docx", ".zip", ".ppt", ".pptx"}
RELEVANT_TERMS = (
    "tariff", "consumer", "electricity", "fca", "fuel charge", "quarterly",
    "adjustment", "prosumer", "net metering", "net-metering", "distributed generation",
    "renewable", "solar", "interconnection", "grid code", "distribution",
    "transmission", "generation", "power plant", "state of industry",
    "annual report", "performance", "uniform system of accounts", "sro"
)

session = requests.Session()
session.headers.update({
    "User-Agent": "Pakistan-Energy-Intelligence-Research/1.0 (academic data collection; contact via NEPRA website)"
})

manifest_rows = []
error_rows = []
seen_urls = set()

def safe_name(value: str, fallback="document") -> str:
    value = unquote(value or "").strip()
    value = re.sub(r"[<>:\"/\\\\|?*]+", "_", value)
    value = re.sub(r"\s+", "_", value)
    value = re.sub(r"_+", "_", value).strip("._ ")
    return (value[:150] or fallback)

def allowed_host(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host in {"nepra.org.pk", "www.nepra.org.pk"}

def category_for(seed_name: str, label: str) -> str:
    t = (seed_name + " " + label).lower()
    if "legal" in t or any(x in t for x in ("prosumer", "net meter", "renewable", "interconnection", "grid code", "consumer service")):
        return "regulations_and_guidelines"
    if "tariff" in t or any(x in t for x in ("fca", "quarterly", "consumer end", "adjustment")):
        return "tariffs_and_adjustments"
    if "performance" in t or "distribution" in t or "transmission" in t or "generation" in t or "state of industry" in t or "annual report" in t:
        return "sector_performance_reports"
    if "licence" in t or "license" in t:
        return "distributed_generation_and_licences"
    return "official_source_pages"

def save_bytes(url: str, content: bytes, seed_name: str, label: str, content_type: str):
    parsed = urlparse(url)
    ext = Path(parsed.path).suffix.lower()
    category = category_for(seed_name, label)
    folder = ROOT / category
    folder.mkdir(parents=True, exist_ok=True)
    basename = safe_name(Path(parsed.path).name or label or seed_name)
    if not Path(basename).suffix:
        if "pdf" in (content_type or "").lower():
            basename += ".pdf"
        elif "excel" in (content_type or "").lower() or "spreadsheet" in (content_type or "").lower():
            basename += ".xlsx"
        else:
            basename += ".bin"
    target = folder / basename
    if target.exists():
        stem, suffix = target.stem, target.suffix
        target = folder / f"{stem}_{hashlib.sha1(url.encode()).hexdigest()[:8]}{suffix}"
    target.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    manifest_rows.append({
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "seed_page": seed_name,
        "title_or_link_text": label,
        "category": category,
        "source_url": url,
        "local_path": str(target.relative_to(ROOT)),
        "http_status": 200,
        "content_type": content_type,
        "size_bytes": len(content),
        "sha256": digest,
    })
    return target

def fetch(url: str):
    r = session.get(url, timeout=TIMEOUT, allow_redirects=True)
    r.raise_for_status()
    if len(r.content) > MAX_BYTES:
        raise ValueError(f"File exceeds {MAX_BYTES} byte safety limit")
    return r

def extract_html_tables(html: bytes, page_name: str):
    soup = BeautifulSoup(html, "html.parser")
    out_dir = ROOT / "official_source_pages" / (safe_name(page_name) + "_tables")
    tables = soup.find_all("table")
    for idx, table in enumerate(tables, 1):
        rows = []
        for tr in table.find_all("tr"):
            cells = tr.find_all(["th", "td"])
            if cells:
                rows.append([" ".join(c.get_text(" ", strip=True).split()) for c in cells])
        if not rows:
            continue
        width = max(len(row) for row in rows)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"table_{idx:03d}.csv"
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            for row in rows:
                w.writerow(row + [""] * (width - len(row)))
        manifest_rows.append({
            "retrieved_utc": datetime.now(timezone.utc).isoformat(),
            "seed_page": page_name,
            "title_or_link_text": f"HTML table {idx}",
            "category": "extracted_html_tables",
            "source_url": "",
            "local_path": str(path.relative_to(ROOT)),
            "http_status": 200,
            "content_type": "text/csv (extracted from official HTML table)",
            "size_bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        })

def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    META.mkdir(parents=True, exist_ok=True)
    print(f"Saving NEPRA source material to: {ROOT.resolve()}")

    discovered = []
    for seed_name, page_url in SEED_PAGES.items():
        print(f"\n[PAGE] {seed_name}: {page_url}")
        try:
            response = fetch(page_url)
            final_url = response.url
            if not allowed_host(final_url):
                raise ValueError(f"Redirected outside NEPRA domain: {final_url}")
            page_path = save_bytes(final_url, response.content, seed_name, seed_name + " official page", response.headers.get("Content-Type", "text/html"))
            soup = BeautifulSoup(response.content, "html.parser")
            extract_html_tables(response.content, seed_name)

            links = []
            for a in soup.find_all("a", href=True):
                href = urljoin(final_url, a["href"].strip())
                if not allowed_host(href):
                    continue
                label = " ".join(a.get_text(" ", strip=True).split()) or Path(urlparse(href).path).name
                # NEPRA's Legal page often labels every attachment simply "View".
                # Use its enclosing table row / nearby text to identify the document.
                row = a.find_parent("tr")
                context = " ".join(row.get_text(" ", strip=True).split()) if row else label
                if len(context) < 12:
                    parent = a.parent
                    context = " ".join(parent.get_text(" ", strip=True).split()) if parent else label
                ext = Path(urlparse(href).path).suffix.lower()
                if ext in FILE_EXTS:
                    # Legal page: keep project-relevant rules and templates; skip unrelated NEPRA administration.
                    if seed_name == "legal" and not any(term in context.lower() for term in RELEVANT_TERMS):
                        continue
                    if seed_name == "legal":
                        label = context[:220] or label
                    links.append((href, label))
                elif seed_name == "state_of_industry_reports" and ("data repository" in label.lower() or "infographic" in label.lower()):
                    links.append((href, label))

            # Deduplicate links and keep link text for provenance.
            unique = []
            local_seen = set()
            for href, label in links:
                if href not in local_seen:
                    local_seen.add(href)
                    unique.append((href, label))
            print(f"  Found {len(unique)} candidate linked files/repositories")

            for href, label in unique[:MAX_FILES_PER_PAGE]:
                if href in seen_urls:
                    continue
                seen_urls.add(href)
                try:
                    time.sleep(DELAY_SECONDS)
                    doc_response = fetch(href)
                    final_doc_url = doc_response.url
                    if not allowed_host(final_doc_url):
                        raise ValueError(f"Redirected outside NEPRA domain: {final_doc_url}")
                    ct = doc_response.headers.get("Content-Type", "")
                    # If link is an HTML data repository page, save and inspect its direct file links one level deeper.
                    is_html = "text/html" in ct.lower() or Path(urlparse(final_doc_url).path).suffix.lower() in {".htm", ".html", ""}
                    if is_html and ("repository" in label.lower() or "data" in label.lower() or seed_name == "state_of_industry_reports"):
                        save_bytes(final_doc_url, doc_response.content, seed_name, label, ct)
                        sub_soup = BeautifulSoup(doc_response.content, "html.parser")
                        for sub_a in sub_soup.find_all("a", href=True):
                            sub_url = urljoin(final_doc_url, sub_a["href"].strip())
                            sub_label = " ".join(sub_a.get_text(" ", strip=True).split()) or Path(urlparse(sub_url).path).name
                            if allowed_host(sub_url) and Path(urlparse(sub_url).path).suffix.lower() in FILE_EXTS and sub_url not in seen_urls:
                                seen_urls.add(sub_url)
                                try:
                                    sub_r = fetch(sub_url)
                                    save_bytes(sub_r.url, sub_r.content, seed_name, sub_label, sub_r.headers.get("Content-Type", ""))
                                    print(f"    [OK] {sub_label}")
                                except Exception as e:
                                    error_rows.append({"seed_page": seed_name, "url": sub_url, "error": str(e)})
                        continue
                    save_bytes(final_doc_url, doc_response.content, seed_name, label, ct)
                    print(f"    [OK] {label[:90]}")
                except Exception as e:
                    error_rows.append({"seed_page": seed_name, "url": href, "error": str(e)})
                    print(f"    [SKIP] {label[:70]} — {e}")
        except Exception as e:
            error_rows.append({"seed_page": seed_name, "url": page_url, "error": str(e)})
            print(f"  [ERROR] {e}")

    def write_csv(path, rows, fields):
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)

    manifest_fields = ["retrieved_utc", "seed_page", "title_or_link_text", "category", "source_url", "local_path", "http_status", "content_type", "size_bytes", "sha256"]
    write_csv(META / "download_manifest.csv", manifest_rows, manifest_fields)
    write_csv(META / "download_errors.csv", error_rows, ["seed_page", "url", "error"])
    summary = {
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "official_domain_allowlist": ["nepra.org.pk", "www.nepra.org.pk"],
        "seed_pages": len(SEED_PAGES),
        "downloaded_items_including_html_and_tables": len(manifest_rows),
        "errors": len(error_rows),
        "note": "Files are source evidence only; validate versions, effective dates, units and applicability before analytical integration."
    }
    (META / "run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\nFinished.")
    print(json.dumps(summary, indent=2))
    print(f"Manifest: {META / 'download_manifest.csv'}")
    print(f"Errors:   {META / 'download_errors.csv'}")

if __name__ == "__main__":
    main()
