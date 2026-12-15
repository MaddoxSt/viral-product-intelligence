import requests

QUERIES = [
    '"I built" product',
    '"launch" gadget OR device',
    'consumer product startup',
    'new product launch',
]

def collect_hacker_news():
    """Use the public Algolia Hacker News Search API."""
    results = []
    for query in QUERIES:
        try:
            response = requests.get(
                "https://hn.algolia.com/api/v1/search_by_date",
                params={"query": query, "tags": "story", "hitsPerPage": 15},
                timeout=20,
                headers={"User-Agent": "ViralProductResearchBot/1.0"}
            )
            response.raise_for_status()
            for hit in response.json().get("hits", []):
                title = (hit.get("title") or "").strip()
                if not title:
                    continue
                results.append({
                    "source": "Hacker News",
                    "region": "Global",
                    "title": title,
                    "url": hit.get("url") or hit.get("story_url") or
                           f"https://news.ycombinator.com/item?id={hit.get('objectID')}",
                    "published": hit.get("created_at", ""),
                    "summary": (hit.get("story_text") or "")[:1200],
                    "engagement": hit.get("points"),
                })
        except Exception as exc:
            print(f"[Hacker News] collection failed for {query!r}: {exc}")
    # Deduplicate by URL
    seen, unique = set(), []
    for item in results:
        if item["url"] not in seen:
            seen.add(item["url"])
            unique.append(item)
    return unique
