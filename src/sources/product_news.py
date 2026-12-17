import html
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote_plus

import feedparser
import requests


MARKETS = {
    "US": ("United States", "en-US", "US:en"),
    "GB": ("United Kingdom", "en-GB", "GB:en"),
    "DE": ("Germany", "en-US", "DE:en"),
    "FR": ("France", "en-US", "FR:en"),
}

# Queries deliberately target physical goods rather than general technology news.
QUERIES = [
    '"new product" gadget launch',
    '"viral product" OR "TikTok made me buy it" gadget',
    '"new home gadget" OR "kitchen gadget" launch',
    '"consumer electronics" new device launch',
    '"new beauty device" OR "beauty gadget"',
    '"pet gadget" OR "new pet product"',
    '"outdoor gear" OR "camping gadget" new product',
    '"wearable device" product launch',
    '"portable power station" OR "solar generator" launch',
    'Kickstarter OR crowdfunding new physical product gadget',
    '"smart home device" product launch',
    '"Amazon finds" trending products gadget',
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; ProductResearchBot/1.0)"
}


def clean_text(value, limit=1200):
    value = html.unescape(str(value or ""))
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value[:limit]


def fetch_feed(market_code, query):
    region, language, edition = MARKETS[market_code]
    url = (
        "https://news.google.com/rss/search?q="
        + quote_plus(query)
        + f"&hl={language}&gl={market_code}&ceid={market_code}:{edition.split(':')[-1]}"
    )

    response = requests.get(url, headers=HEADERS, timeout=15)
    response.raise_for_status()
    feed = feedparser.parse(response.content)

    items = []
    for entry in feed.entries[:8]:
        title = clean_text(entry.get("title"), 350)
        link = entry.get("link")
        if not title or not link:
            continue

        image_url = None
        media_thumbnails = entry.get("media_thumbnail", []) or []
        media_content = entry.get("media_content", []) or []
        enclosures = entry.get("enclosures", []) or []

        for candidate in (
            [item.get("url") for item in media_thumbnails if isinstance(item, dict)]
            + [item.get("url") for item in media_content if isinstance(item, dict)]
            + [item.get("href") for item in enclosures if isinstance(item, dict)]
        ):
            if candidate and str(candidate).startswith(("https://", "http://")):
                image_url = candidate
                break

        if not image_url:
            summary_html = entry.get("summary", "") or ""
            image_match = re.search(
                r"""<img[^>]+src=["']([^"']+)["']""",
                summary_html,
                flags=re.IGNORECASE,
            )
            if image_match:
                candidate = html.unescape(image_match.group(1))
                if candidate.startswith(("https://", "http://")):
                    image_url = candidate

        items.append({
            "source": "Google News Product Discovery",
            "region": region,
            "title": title,
            "url": link,
            "published": entry.get("published", ""),
            "summary": clean_text(entry.get("summary", ""), 1200),
            "image_url": image_url,
            "search_query": query,
            "engagement": None,
        })
    return items


def fetch_article_image(item):
    """Try to obtain a real publisher image when the RSS feed has no thumbnail."""
    if item.get("image_url") or not item.get("url"):
        return item

    try:
        response = requests.get(
            item["url"],
            headers=HEADERS,
            timeout=8,
            allow_redirects=True,
        )
        response.raise_for_status()
        page = response.text[:500000]

        patterns = [
            r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
            r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']twitter:image["\']',
        ]

        for pattern in patterns:
            match = re.search(pattern, page, flags=re.IGNORECASE)
            if match:
                candidate = html.unescape(match.group(1)).strip()
                if candidate.startswith(("https://", "http://")):
                    item["image_url"] = candidate
                    break
    except Exception:
        # Image lookup is optional; never fail the research run because of it.
        pass

    return item


def collect_product_news():
    """Collect product-launch and consumer-goods coverage across four markets."""
    tasks = [
        (market, query)
        for market in MARKETS
        for query in QUERIES
    ]

    results = []
    failures = []

    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = {
            executor.submit(fetch_feed, market, query): (market, query)
            for market, query in tasks
        }

        for future in as_completed(futures):
            market, query = futures[future]
            try:
                results.extend(future.result())
            except Exception as exc:
                failures.append(f"{market} / {query}: {exc}")

    unique = []
    seen = set()
    for item in results:
        key = item["url"].split("?")[0].rstrip("/").lower()
        if key and key not in seen:
            seen.add(key)
            unique.append(item)

    # Publisher pages often expose an Open Graph image even when Google News RSS
    # does not. Resolve images for a small, recent subset to keep runs lightweight.
    image_candidates = unique[:32]
    with ThreadPoolExecutor(max_workers=6) as executor:
        list(executor.map(fetch_article_image, image_candidates))

    image_count = sum(1 for item in unique if item.get("image_url"))

    print(
        f"[Google News Product Discovery] collected {len(unique)} unique "
        f"articles from {len(tasks) - len(failures)}/{len(tasks)} feeds; "
        f"found {image_count} article images"
    )
    if failures:
        print("[Google News Product Discovery] feed failures: " + " | ".join(failures[:8]))

    return unique
