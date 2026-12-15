import feedparser
import requests

REGIONS = {
    "US": "United States",
    "GB": "United Kingdom",
    "DE": "Germany",
    "FR": "France",
}

def collect_google_trends():
    """Collect trending search topics from Google's public Trending Now RSS feeds.
    These are search trends, not proof of product sales or social virality.
    """
    results = []
    for geo, label in REGIONS.items():
        url = f"https://trends.google.com/trending/rss?geo={geo}"
        try:
            response = requests.get(
                url,
                timeout=20,
                headers={"User-Agent": "ViralProductResearchBot/1.0 (personal research project)"}
            )
            response.raise_for_status()
            feed = feedparser.parse(response.content)
            for entry in feed.entries[:30]:
                results.append({
                    "source": "Google Trends",
                    "region": label,
                    "title": entry.get("title", "").strip(),
                    "url": entry.get("link", url),
                    "published": entry.get("published", ""),
                    "summary": entry.get("summary", "")[:1200],
                    "engagement": None,
                })
        except Exception as exc:
            print(f"[Google Trends:{geo}] collection failed: {exc}")
    return results
