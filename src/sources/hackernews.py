import requests

QUERIES = [
    '"physical product" gadget',
    '"consumer hardware" launch',
    '"new gadget" product',
    '"hardware product" Kickstarter',
    '"home gadget" OR "kitchen gadget"',
]


def collect_hacker_news():
    """Collect additional physical-product discussions from Hacker News."""
    results = []
    for query in QUERIES:
        try:
            response = requests.get(
                "https://hn.algolia.com/api/v1/search_by_date",
                params={"query": query, "tags": "story", "hitsPerPage": 20},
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

    seen, unique = set(), []
    for item in results:
        if item["url"] not in seen:
            seen.add(item["url"])
            unique.append(item)
    return unique
