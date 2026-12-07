import json
import os
import urllib.parse
import urllib.request

REPO = "TBO22/Renewable_vs_Non_Renewable_Datafest_Pakistan"
OUT_DIR = os.path.join("pakistan-energy-intelligence", "research", "repository_b")
os.makedirs(OUT_DIR, exist_ok=True)

api_url = f"https://api.github.com/repos/{REPO}/git/trees/main?recursive=1"
req = urllib.request.Request(api_url, headers={"User-Agent": "PakistanEnergyIntelligence/1.0"})
with urllib.request.urlopen(req, timeout=30) as r:
    tree = json.loads(r.read().decode("utf-8"))

with open(os.path.join(OUT_DIR, "repo_tree.json"), "w", encoding="utf-8") as f:
    json.dump(tree, f, indent=2)

for item in tree.get("tree", []):
    if item["type"] == "blob":
        path = item["path"]
        size = item.get("size", 0)
        print(f"{path} ({size} bytes)")
        # Download text, csv, xlsx, py, ipynb, md, LICENSE files (skip >10MB binaries)
        if size < 10_000_000:
            raw_url = f"https://raw.githubusercontent.com/{REPO}/main/{urllib.parse.quote(path)}"
            local_path = os.path.join(OUT_DIR, path.replace("/", os.sep))
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            try:
                r_req = urllib.request.Request(raw_url, headers={"User-Agent": "PakistanEnergyIntelligence/1.0"})
                with urllib.request.urlopen(r_req, timeout=30) as rr:
                    with open(local_path, "wb") as lf:
                        lf.write(rr.read())
            except Exception as e:
                print(f"  [WARN] failed {path}: {e}")
