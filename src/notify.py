import os
import requests

def send_telegram(report):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("[Telegram] skipped: bot token or chat ID missing")
        return

    products = report.get("analysis", {}).get("products", [])
    lines = ["🛍️ VIRAL PRODUCT INTELLIGENCE", ""]
    for product in sorted(
        products, key=lambda p: p.get("opportunity_score", 0), reverse=True
    )[:8]:
        lines.append(
            f"• {product.get('product_name') or 'Unclassified lead'} "
            f"— {product.get('opportunity_score', 'N/A')}/100"
        )
        lines.append(f"  {product.get('category', 'Unknown category')}")
    if not products:
        lines.append("No validated product candidates in this run.")
    lines += ["", "Open the GitHub repository for the full evidence report."]
    message = "\n".join(lines)[:4000]

    response = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat_id, "text": message, "disable_web_page_preview": True},
        timeout=20,
    )
    response.raise_for_status()
