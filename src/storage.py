
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parent.parent

REPORTS_DIR = ROOT / "reports"
DATA_DIR = ROOT / "data"

PRODUCT_HISTORY_FILE = DATA_DIR / "product_history.csv"
AI_USAGE_HISTORY_FILE = DATA_DIR / "ai_usage_history.csv"

NPT = ZoneInfo("Asia/Kathmandu")


def utc_now():
    return datetime.now(timezone.utc)


def timestamp_values():
    now = utc_now()

    return {
        "run_at_utc": now.isoformat(),
        "run_at_npt": now.astimezone(NPT).isoformat(),
    }


def json_safe(value):
    """Convert values into JSON-serialisable data."""
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}

    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]

    if isinstance(value, Path):
        return str(value)

    if isinstance(value, datetime):
        return value.isoformat()

    try:
        json.dumps(value)
        return value
    except (TypeError, ValueError):
        return str(value)


def append_csv_rows(file_path, rows, preferred_fields=None):
    """
    Append rows to a CSV file while preserving existing columns and data.
    New columns are added if necessary.
    """
    rows = [row for row in rows if isinstance(row, dict)]

    if not rows:
        return

    file_path.parent.mkdir(parents=True, exist_ok=True)

    existing_rows = []
    existing_fields = []

    if file_path.exists() and file_path.stat().st_size > 0:
        with file_path.open("r", encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            existing_fields = reader.fieldnames or []
            existing_rows = list(reader)

    new_fields = []

    if preferred_fields:
        new_fields.extend(preferred_fields)

    for row in rows:
        for key in row:
            if key not in new_fields:
                new_fields.append(key)

    fieldnames = list(existing_fields)

    for field in new_fields:
        if field not in fieldnames:
            fieldnames.append(field)

    # Rewrite only when new columns need to be added.
    if existing_fields and fieldnames != existing_fields:
        temporary_file = file_path.with_suffix(
            file_path.suffix + ".tmp"
        )

        with temporary_file.open(
            "w", encoding="utf-8", newline=""
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=fieldnames,
                extrasaction="ignore"
            )
            writer.writeheader()
            writer.writerows(existing_rows)

        temporary_file.replace(file_path)

    write_header = (
        not file_path.exists()
        or file_path.stat().st_size == 0
    )

    with file_path.open("a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
            extrasaction="ignore"
        )

        if write_header:
            writer.writeheader()

        for row in rows:
            writer.writerow({
                key: json.dumps(json_safe(value), ensure_ascii=False)
                if isinstance(value, (dict, list))
                else json_safe(value)
                for key, value in row.items()
            })


def save_product_history(payload, run_time):
    """Save discovered products to the historical product CSV."""

    products = payload.get("products", [])

    if not products:
        analysis = payload.get("analysis", {})
        if isinstance(analysis, dict):
            products = (
                analysis.get("products")
                or analysis.get("opportunities")
                or []
            )

    if not isinstance(products, list):
        return

    rows = []

    for product in products:
        if not isinstance(product, dict):
            continue

        row = {
            "run_at_utc": run_time["run_at_utc"],
            "run_at_npt": run_time["run_at_npt"],
        }

        row.update(json_safe(product))
        rows.append(row)

    if rows:
        append_csv_rows(
            PRODUCT_HISTORY_FILE,
            rows,
            preferred_fields=["run_at_utc", "run_at_npt"]
        )


def save_ai_usage(payload, run_time):
    """Append AI model telemetry for the current research run."""

    analysis = payload.get("analysis", {})

    telemetry = payload.get("ai_telemetry")

    if not isinstance(telemetry, dict):
        if isinstance(analysis, dict):
            telemetry = analysis.get("_telemetry", {})

    if not isinstance(telemetry, dict):
        telemetry = {}

    fields = [
        "run_at_utc",
        "run_at_npt",
        "requested_model",
        "actual_model",
        "provider",
        "prompt_tokens",
        "completion_tokens",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "cached_tokens",
        "reasoning_tokens",
        "cost",
        "api_cost_usd",
        "duration_seconds",
        "status",
        "http_status",
        "response_id",
        "finish_reason",
        "usage_available",
        "error",
    ]

    row = {
        "run_at_utc": telemetry.get(
            "run_at_utc", run_time["run_at_utc"]
        ),
        "run_at_npt": run_time["run_at_npt"],
    }

    for field in fields:
        if field not in row:
            row[field] = telemetry.get(field)

    append_csv_rows(
        AI_USAGE_HISTORY_FILE,
        [row],
        preferred_fields=fields
    )


def save_report(payload):
    """
    Save the complete research report and update historical CSV files.

    Returns the path of the saved JSON report.
    """

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    run_time = timestamp_values()

    if not isinstance(payload, dict):
        payload = {"result": payload}

    payload = json_safe(payload)

    payload.setdefault("run_at_utc", run_time["run_at_utc"])
    payload.setdefault("run_at_npt", run_time["run_at_npt"])

    # Make AI telemetry available directly to the dashboard.
    analysis = payload.get("analysis", {})

    if isinstance(analysis, dict):
        telemetry = payload.get("ai_telemetry")

        if not isinstance(telemetry, dict):
            telemetry = analysis.get("_telemetry")

        if isinstance(telemetry, dict):
            payload["ai_telemetry"] = telemetry

    # Save the product and AI usage histories.
    save_product_history(payload, run_time)
    save_ai_usage(payload, run_time)

    # Create a unique report filename.
    timestamp = datetime.now(NPT).strftime("%Y%m%d_%H%M%S")
    report_path = REPORTS_DIR / f"report_{timestamp}.json"

    counter = 1
    while report_path.exists():
        report_path = REPORTS_DIR / (
            f"report_{timestamp}_{counter}.json"
        )
        counter += 1

    with report_path.open("w", encoding="utf-8") as file:
        json.dump(
            payload,
            file,
            indent=4,
            ensure_ascii=False
        )

    print(f"Research report saved: {report_path}")
    print(f"AI usage history updated: {AI_USAGE_HISTORY_FILE}")

    return str(report_path)
