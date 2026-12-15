
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
DATA = ROOT / "data"

HISTORY = DATA / "product_history.csv"
AI_USAGE_HISTORY = DATA / "ai_usage_history.csv"


def append_csv(path, fieldnames, row):
    """Append one row to a CSV file and create its header if necessary."""
    new_file = not path.exists()

    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=fieldnames,
            extrasaction="ignore"
        )

        if new_file:
            writer.writeheader()

        writer.writerow(row)


def save_report(payload):
    REPORTS.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc)
    timestamp = now.isoformat()

    payload["run_at_utc"] = timestamp

    filename = now.strftime("report_%Y%m%d_%H%M%S_utc.json")
    path = REPORTS / filename

    # Save the complete research report.
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    # Save product opportunity history.
    products = payload.get("analysis", {}).get("products", [])

    product_fields = [
        "run_at_utc",
        "product_name",
        "category",
        "opportunity_score",
        "confidence",
        "competition_level",
        "commercial_potential"
    ]

    for product in products:
        append_csv(
            HISTORY,
            product_fields,
            {
                "run_at_utc": timestamp,
                "product_name": product.get("product_name"),
                "category": product.get("category"),
                "opportunity_score": product.get("opportunity_score"),
                "confidence": product.get("confidence"),
                "competition_level": product.get("competition_level"),
                "commercial_potential": product.get("commercial_potential"),
            }
        )

    # Save AI usage and technical telemetry for every run.
    telemetry = payload.get("ai_telemetry") or {}

    usage_fields = [
        "run_at_utc",
        "requested_model",
        "actual_model",
        "provider",
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
        "cached_tokens",
        "reasoning_tokens",
        "cost",
        "duration_seconds",
        "status",
        "http_status",
        "response_id",
        "finish_reason",
        "error"
    ]

    append_csv(
        AI_USAGE_HISTORY,
        usage_fields,
        {
            "run_at_utc": timestamp,
            "requested_model": payload.get(
                "ai_configuration", {}
            ).get("requested_model"),
            "actual_model": telemetry.get("actual_model"),
            "provider": telemetry.get("provider"),
            "prompt_tokens": telemetry.get("prompt_tokens"),
            "completion_tokens": telemetry.get("completion_tokens"),
            "total_tokens": telemetry.get("total_tokens"),
            "cached_tokens": telemetry.get("cached_tokens"),
            "reasoning_tokens": telemetry.get("reasoning_tokens"),
            "cost": telemetry.get("cost"),
            "duration_seconds": telemetry.get("duration_seconds"),
            "status": telemetry.get("status", "not_available"),
            "http_status": telemetry.get("http_status"),
            "response_id": telemetry.get("response_id"),
            "finish_reason": telemetry.get("finish_reason"),
            "error": telemetry.get("error"),
        }
    )

    return path


def latest_report():
    files = sorted(REPORTS.glob("report_*.json"), reverse=True)

    if not files:
        return None

    return json.loads(
        files[0].read_text(encoding="utf-8")
    )


def all_reports():
    reports = []

    for path in sorted(REPORTS.glob("report_*.json"), reverse=True):
        try:
            reports.append(
                json.loads(path.read_text(encoding="utf-8"))
            )
        except Exception:
            continue

    return reports
