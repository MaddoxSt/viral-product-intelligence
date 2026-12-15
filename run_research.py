
import json
import os
import platform
import sys
import time

from datetime import datetime, timezone
from dotenv import load_dotenv

from src.sources.google_trends import collect_google_trends
from src.sources.hackernews import collect_hacker_news
from src.sources.youtube import collect_youtube

from src.ai_analysis import analyse_items
from src.storage import save_report
from src.notify import send_telegram


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def main():

    load_dotenv()

    run_started = time.perf_counter()
    run_started_at = utc_now()

    print("=" * 55)
    print("VIRAL PRODUCT INTELLIGENCE")
    print("Starting research...")
    print("=" * 55)

    items = []
    collector_results = []

    # ---------------------------------------------
    # DATA COLLECTION
    # ---------------------------------------------

    collectors = (
        collect_google_trends,
        collect_hacker_news,
        collect_youtube,
    )

    for collector in collectors:

        collector_started = time.perf_counter()

        try:

            batch = collector()

            if batch is None:
                batch = []

            items.extend(batch)

            result = {
                "source": collector.__name__,
                "status": "success",
                "items_collected": len(batch),
                "duration_seconds": round(
                    time.perf_counter() - collector_started, 3
                ),
                "error": None
            }

            print(
                f"[SOURCE] {collector.__name__}: "
                f"{len(batch)} items collected"
            )

        except Exception as exc:

            result = {
                "source": collector.__name__,
                "status": "error",
                "items_collected": 0,
                "duration_seconds": round(
                    time.perf_counter() - collector_started, 3
                ),
                "error": str(exc)
            }

            print(f"[SOURCE ERROR] {collector.__name__}: {exc}")

        collector_results.append(result)

    # ---------------------------------------------
    # DEDUPLICATION
    # ---------------------------------------------

    seen = set()
    unique = []

    for item in items:

        url = item.get("url")

        if url and url not in seen:
            seen.add(url)
            unique.append(item)

        elif not url:
            unique.append(item)

    print(f"[DATA] Total collected: {len(items)}")
    print(f"[DATA] Unique items: {len(unique)}")

    # ---------------------------------------------
    # AI ANALYSIS
    # ---------------------------------------------

    print("[AI] Starting AI analysis...")

    analysis = analyse_items(unique)

    # Extract telemetry from AI analysis.
    # Store it separately from product information.
    ai_telemetry = analysis.pop("_telemetry", {
        "status": "unknown",
        "error": "AI telemetry was not returned."
    })

    # ---------------------------------------------
    # EXECUTION METRICS
    # ---------------------------------------------

    duration = round(time.perf_counter() - run_started, 3)

    run_completed_at = utc_now()

    successful_sources = sum(
        1 for source in collector_results
        if source["status"] == "success"
    )

    failed_sources = sum(
        1 for source in collector_results
        if source["status"] == "error"
    )

    # ---------------------------------------------
    # BUILD TECHNICAL REPORT
    # ---------------------------------------------

    report = {

        # Research information
        "market": [
            "United States",
            "United Kingdom",
            "Germany",
            "France",
            "Global"
        ],

        "categories": "All physical product categories",

        "source_item_count": len(unique),
        "source_items": unique,

        "analysis": analysis,

        # AI telemetry
        "ai_telemetry": ai_telemetry,

        # Execution information
        "execution": {
            "started_at_utc": run_started_at,
            "completed_at_utc": run_completed_at,
            "duration_seconds": duration,
            "status": (
                "success"
                if ai_telemetry.get("status") == "success"
                else "partial_or_failed"
            )
        },

        # Collector monitoring
        "collector_metrics": {
            "total_collectors": len(collectors),
            "successful_collectors": successful_sources,
            "failed_collectors": failed_sources,
            "total_raw_items": len(items),
            "unique_items": len(unique),
            "collectors": collector_results
        },

        # Technical environment
        "environment": {
            "python_version": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "platform": platform.platform(),
        },

        # AI configuration
        "ai_configuration": {
            "requested_model": (
                os.getenv("OPENROUTER_MODEL") or "openrouter/free"
            ),
            "temperature": 0.2,
            "max_items_for_ai": int(
                os.getenv("MAX_ITEMS_FOR_AI", "35")
            ),
            "actual_items_sent": min(
                len(unique),
                int(os.getenv("MAX_ITEMS_FOR_AI", "35"))
            )
        }
    }

    # ---------------------------------------------
    # SAVE REPORT
    # ---------------------------------------------

    path = save_report(report)

    print("=" * 55)
    print("RESEARCH EXECUTION COMPLETED")
    print("=" * 55)

    print(f"Report: {path}")
    print(f"Duration: {duration} seconds")
    print(f"Collected items: {len(unique)}")

    print(f"AI status: {ai_telemetry.get('status')}")
    print(f"Requested model: {ai_telemetry.get('requested_model')}")
    print(f"Actual model: {ai_telemetry.get('actual_model')}")
    print(f"Input tokens: {ai_telemetry.get('input_tokens')}")
    print(f"Output tokens: {ai_telemetry.get('output_tokens')}")
    print(f"Total tokens: {ai_telemetry.get('total_tokens')}")
    print(f"API cost: {ai_telemetry.get('api_cost_usd')}")

    print("=" * 55)

    # ---------------------------------------------
    # TELEGRAM NOTIFICATION
    # ---------------------------------------------

    try:
        send_telegram(report)
        print("[NOTIFICATION] Telegram notification processed.")
    except Exception as exc:
        print(f"[NOTIFICATION ERROR] {exc}")


if __name__ == "__main__":
    main()
