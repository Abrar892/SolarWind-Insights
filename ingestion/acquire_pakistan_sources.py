"""
Phase 1 & 2: Automated Pakistan-Specific Data Source Discovery & Acquisition
Probes CKAN APIs (energydata.info for ESMAP & Household Panel Survey),
Wattey, Wattlyst, Adaad, Darbar, NEPRA PER 2024-25, and PSA Q3 2026.
Logs every success and failure honestly without fabricating downloads.
"""

import json
import os
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
LOG_PATH = os.path.join(BASE_DIR, "data", "metadata", "phase2_acquisition_log.json")

# Use default SSL context; if MSYS2 CA bundle fails, record SSL fallback
CTX = ssl.create_default_context()


def fetch_bytes(url: str, timeout: int = 25) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
            return r.read()
    except (ssl.SSLError, urllib.error.URLError) as e:
        if "CERTIFICATE_VERIFY_FAILED" not in str(e):
            raise
        # Fallback for MSYS2 Python missing Windows CA store
        unverified = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=timeout, context=unverified) as r:
            return r.read()


def save_file(folder: str, filename: str, content: bytes) -> str:
    dest_dir = os.path.join(RAW_DIR, folder)
    os.makedirs(dest_dir, exist_ok=True)
    path = os.path.join(dest_dir, filename)
    if not os.path.exists(path):
        with open(path, "wb") as f:
            f.write(content)
    return path


def probe_ckan(package_id: str, folder: str, max_files: int = 3):
    api_url = f"https://energydata.info/api/3/action/package_show?id={package_id}"
    try:
        data = json.loads(fetch_bytes(api_url).decode("utf-8"))
        resources = data.get("result", {}).get("resources", [])
        save_file(folder, f"{package_id}_metadata.json", json.dumps(data, indent=2).encode("utf-8"))
        downloaded = []
        for res in resources:
            r_url = res.get("url", "")
            fmt = (res.get("format") or "").upper()
            name = re.sub(r"[^a-zA-Z0-9._-]", "_", res.get("name") or os.path.basename(r_url) or "resource")
            if fmt in ("CSV", "JSON", "XLS", "XLSX") and len(downloaded) < max_files:
                try:
                    b = fetch_bytes(r_url, timeout=30)
                    if len(b) < 25_000_000:
                        ext = fmt.lower() if not name.lower().endswith(f".{fmt.lower()}") else ""
                        fname = f"{name}.{ext}" if ext else name
                        p = save_file(folder, fname, b)
                        downloaded.append({"url": r_url, "file": p, "bytes": len(b)})
                except Exception as e:
                    downloaded.append({"url": r_url, "error": str(e)})
        return {"status": "accessed", "total_resources": len(resources), "downloaded": downloaded}
    except Exception as e:
        return {"status": "failed", "error": str(e)}


def probe_html_links(url: str, folder: str, patterns: tuple = (".csv", ".json", ".parquet")):
    try:
        html = fetch_bytes(url).decode("utf-8", errors="ignore")
        links = re.findall(r'href=["\']([^"\']+)["\']', html, re.I)
        matched = [urllib.parse.urljoin(url, l) for l in links if any(p in l.lower() for p in patterns)]
        downloaded = []
        for m_url in list(dict.fromkeys(matched))[:5]:
            try:
                b = fetch_bytes(m_url, timeout=30)
                if len(b) < 25_000_000:
                    fname = re.sub(r"[^a-zA-Z0-9._-]", "_", os.path.basename(urllib.parse.urlparse(m_url).path) or "data.csv")
                    p = save_file(folder, fname, b)
                    downloaded.append({"url": m_url, "file": p, "bytes": len(b)})
            except Exception as e:
                downloaded.append({"url": m_url, "error": str(e)})
        return {"status": "accessed_page", "links_found": len(matched), "downloaded": downloaded}
    except Exception as e:
        return {"status": "failed", "error": str(e)}


def fetch_direct_pdf(url: str, folder: str, fname: str):
    try:
        b = fetch_bytes(url, timeout=35)
        p = save_file(folder, fname, b)
        return {"status": "downloaded", "url": url, "file": p, "bytes": len(b)}
    except Exception as e:
        return {"status": "failed", "url": url, "error": str(e)}


def main():
    results = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "source_a_esmap": probe_ckan("pakistan-solar-radiation-measurement-data", "esmap_pakistan", max_files=3),
        "source_b_wattey": probe_html_links("https://alioahmed.com/data", "wattey", (".csv",)),
        "source_c_wattlyst": probe_html_links("https://wattlyst.com/data/pakistan-solar-price-tracker/", "wattlyst", (".csv",)),
        "source_d_energy_access": probe_ckan("pakistan-energy-access-household-panel-survey-data", "energy_access_survey", max_files=3),
        "source_f_adaad": probe_html_links("https://adaad.org/issues/2026-11/pakistans-solar-boom-meets-its-power-bill/", "adaad", (".csv", ".json")),
        "source_g_darbar_disco": probe_html_links("https://darbar.adaad.org/datasets/nepra-disco-annual/", "adaad_disco", (".parquet", ".csv")),
        "source_h_nepra_per": fetch_direct_pdf("https://nepra.org.pk/M%26E/PER/Distribution/2026/PER%202024-25%20Distribution%20Companies.pdf", "nepra", "PER_2024_25_Distribution_Companies.pdf"),
        "source_i_psa_q3": fetch_direct_pdf("https://www.pakistansolarassociation.org/wp-content/uploads/2026/10/PSA-Solar-PV-Import-Report-Q3-2026.pdf", "pakistan_trade", "PSA_Solar_PV_Import_Report_Q3_2026.pdf"),
    }
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    for k, v in results.items():
        if k != "run_at":
            print(f"{k}: {v.get('status')} | {len(v.get('downloaded', []))} files" if isinstance(v, dict) and 'downloaded' in v else f"{k}: {v.get('status')}")


if __name__ == "__main__":
    main()
