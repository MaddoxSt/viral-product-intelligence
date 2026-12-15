import csv
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
DATA = ROOT / "data"
HISTORY = DATA / "product_history.csv"

def save_report(payload):
    REPORTS.mkdir(exist_ok=True)
    DATA.mkdir(exist_ok=True)
    now = datetime.now(timezone.utc)
    payload["run_at_utc"] = now.isoformat()
    filename = now.strftime("report_%Y%m%d_%H%M%S_utc.json")
    path = REPORTS / filename
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    products = payload.get("analysis", {}).get("products", [])
    new_file = not HISTORY.exists()
    with HISTORY.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "run_at_utc", "product_name", "category", "opportunity_score",
            "confidence", "competition_level", "commercial_potential"
        ])
        if new_file:
            writer.writeheader()
        for product in products:
            writer.writerow({
                "run_at_utc": now.isoformat(),
                "product_name": product.get("product_name"),
                "category": product.get("category"),
                "opportunity_score": product.get("opportunity_score"),
                "confidence": product.get("confidence"),
                "competition_level": product.get("competition_level"),
                "commercial_potential": product.get("commercial_potential"),
            })
    return path

def latest_report():
    files = sorted(REPORTS.glob("report_*.json"), reverse=True)
    if not files:
        return None
    return json.loads(files[0].read_text(encoding="utf-8"))

def all_reports():
    reports = []
    for path in sorted(REPORTS.glob("report_*.json"), reverse=True):
        try:
            reports.append(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            continue
    return reports
