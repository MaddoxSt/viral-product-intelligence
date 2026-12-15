import json
from dotenv import load_dotenv

from src.sources.google_trends import collect_google_trends
from src.sources.hackernews import collect_hacker_news
from src.sources.youtube import collect_youtube
from src.ai_analysis import analyse_items
from src.storage import save_report
from src.notify import send_telegram

def main():
    load_dotenv()
    print("Starting Viral Product Intelligence research...")
    items = []
    for collector in (
        collect_google_trends,
        collect_hacker_news,
        collect_youtube,
    ):
        try:
            batch = collector()
            print(f"{collector.__name__}: collected {len(batch)} items")
            items.extend(batch)
        except Exception as exc:
            print(f"{collector.__name__} failed: {exc}")

    # Deduplicate across collectors using canonical URL.
    seen, unique = set(), []
    for item in items:
        url = item.get("url")
        if url and url not in seen:
            seen.add(url)
            unique.append(item)

    analysis = analyse_items(unique)
    report = {
        "market": ["United States", "United Kingdom", "Germany", "France", "Global"],
        "categories": "All physical product categories",
        "source_item_count": len(unique),
        "source_items": unique,
        "analysis": analysis,
    }
    path = save_report(report)
    print(f"Saved report: {path}")
    print(json.dumps(analysis, indent=2, ensure_ascii=False))
    send_telegram(report)

if __name__ == "__main__":
    main()
