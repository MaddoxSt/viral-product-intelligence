
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from src.ai_analysis import analyse_items
from src.storage import save_report

from src.sources.google_trends import collect_google_trends
from src.sources.hackernews import collect_hacker_news
from src.sources.youtube import collect_youtube
from src.sources.product_news import collect_product_news

try:
    from src.telegram import send_telegram
except ImportError:
    send_telegram = None


load_dotenv()

ROOT = Path(__file__).resolve().parent
NPT = ZoneInfo("Asia/Kathmandu")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger("viral_product_intelligence")


def current_timestamps():
    now = datetime.now(timezone.utc)

    return {
        "run_at_utc": now.isoformat(),
        "run_at_npt": now.astimezone(NPT).isoformat(),
    }


def collect_all_sources():
    """Collect data from all configured research sources."""

    collected_items = []
    collector_results = {}

    collectors = {
        # Product-focused coverage first so it is prioritised for AI analysis.
        "product_news": collect_product_news,
        "google_trends": collect_google_trends,
        "hacker_news": collect_hacker_news,
        "youtube": collect_youtube,
    }

    for source_name, collector in collectors.items():
        logger.info("Collecting data from %s", source_name)

        start_time = time.time()

        try:
            result = collector()

            if result is None:
                result = []

            if isinstance(result, dict):
                items = result.get("items", [])
            else:
                items = result

            if not isinstance(items, list):
                items = []

            valid_items = [
                item for item in items
                if isinstance(item, dict)
            ]

            collected_items.extend(valid_items)

            collector_results[source_name] = {
                "status": "success",
                "items_collected": len(valid_items),
                "duration_seconds": round(
                    time.time() - start_time, 2
                ),
                "error": None,
            }

            logger.info(
                "%s collected %s items",
                source_name,
                len(valid_items)
            )

        except Exception as exc:
            collector_results[source_name] = {
                "status": "error",
                "items_collected": 0,
                "duration_seconds": round(
                    time.time() - start_time, 2
                ),
                "error": str(exc),
            }

            logger.exception(
                "Collector %s failed",
                source_name
            )

    return collected_items, collector_results


def deduplicate_items(items):
    """Remove duplicate research items without discarding URL-less items."""

    unique_items = []
    seen = set()

    for item in items:
        url = str(item.get("url") or "").strip()

        if url:
            key = ("url", url.lower())
        else:
            title = str(item.get("title") or "").strip().lower()
            source = str(item.get("source") or "").strip().lower()

            key = (
                "content",
                title,
                source,
                json.dumps(item, sort_keys=True, ensure_ascii=False)
            )

        if key in seen:
            continue

        seen.add(key)
        unique_items.append(item)

    return unique_items


def notify_telegram(message):
    """Send a Telegram notification when configured."""

    if send_telegram is None:
        logger.info("Telegram module not available; skipping notification.")
        return

    try:
        send_telegram(message)
    except Exception:
        logger.exception("Telegram notification failed")


def build_notification(report):
    analysis = report.get("analysis", {})
    products = report.get("products", [])

    telemetry = report.get("ai_telemetry", {})

    lines = [
        "Viral Product Intelligence — Research Complete",
        "",
        f"Date: {report.get('run_at_npt', 'N/A')}",
        f"Sources collected: {report.get('total_source_items', 0)}",
        f"Products identified: {len(products)}",
    ]

    if isinstance(telemetry, dict):
        lines.extend([
            "",
            f"AI model: {telemetry.get('actual_model') or telemetry.get('requested_model') or 'N/A'}",
            f"Tokens used: {telemetry.get('total_tokens') or 'N/A'}",
            f"Estimated API cost: ${telemetry.get('api_cost_usd') or telemetry.get('cost') or 0}",
            f"AI status: {telemetry.get('status', 'N/A')}",
        ])

    if isinstance(analysis, dict):
        summary = (
            analysis.get("summary")
            or analysis.get("market_summary")
        )

        if summary:
            lines.extend(["", str(summary)[:700]])

    return "\n".join(lines)


def main():
    run_started = time.time()
    timestamps = current_timestamps()

    logger.info("=" * 60)
    logger.info("Starting Viral Product Intelligence research")
    logger.info("Run time: %s", timestamps["run_at_npt"])
    logger.info("=" * 60)

    # Step 1: Collect source data.
    items, collector_results = collect_all_sources()

    # Step 2: Remove duplicates.
    items = deduplicate_items(items)

    logger.info("Total unique source items: %s", len(items))

    # Step 3: Run AI analysis.
    analysis = {}
    telemetry = {}

    if items:
        logger.info("Starting AI analysis")

        try:
            analysis = analyse_items(items)

            if not isinstance(analysis, dict):
                analysis = {
                    "summary": "AI analysis returned an unexpected result."
                }

            telemetry = analysis.pop("_telemetry", {})

        except Exception as exc:
            logger.exception("AI analysis failed")

            analysis = {
                "summary": "AI analysis failed.",
                "error": str(exc),
            }

            telemetry = {
                "status": "error",
                "error": str(exc),
            }

    else:
        logger.warning("No source items were collected. Skipping AI analysis.")

        analysis = {
            "summary": "No research items were collected during this run.",
            "products": [],
        }

        telemetry = {
            "status": "skipped",
            "error": "No source items available for analysis.",
            "total_tokens": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "duration_seconds": 0,
            "usage_available": False,
        }

    # Step 4: Extract product opportunities.
    products = []

    if isinstance(analysis, dict):
        products = (
            analysis.get("products")
            or analysis.get("opportunities")
            or []
        )

    if not isinstance(products, list):
        products = []

    # Step 5: Prepare the report.
    report = {
        **timestamps,
        "status": "success" if items else "no_data",
        "total_source_items": len(items),
        "collector_results": collector_results,
        "source_items": items,
        "analysis": analysis,
        "products": products,
        "ai_telemetry": telemetry,
        "execution": {
            "duration_seconds": round(
                time.time() - run_started, 2
            ),
        },
    }

    # Step 6: Save the report and historical data.
    report_path = save_report(report)

    logger.info("Report saved to %s", report_path)

    # Step 7: Send optional Telegram notification.
    message = build_notification(report)
    notify_telegram(message)

    total_duration = round(time.time() - run_started, 2)

    logger.info("=" * 60)
    logger.info("Research run completed")
    logger.info("Source items: %s", len(items))
    logger.info("Products: %s", len(products))
    logger.info("Total execution time: %s seconds", total_duration)
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
