import os
from datetime import datetime, timedelta, timezone
import requests

SEARCH_TERMS = [
    "viral gadgets worth buying",
    "Amazon finds product review",
    "TikTok made me buy it product",
    "best new home kitchen gadgets",
]

BASE = "https://www.googleapis.com/youtube/v3"

def collect_youtube():
    """Optional official YouTube Data API integration. Requires YOUTUBE_API_KEY.
    Collects recent video metadata and a small sample of public top-level comments.
    """
    key = os.getenv("YOUTUBE_API_KEY")
    if not key:
        print("[YouTube] skipped: YOUTUBE_API_KEY not configured")
        return []

    published_after = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    results = []
    for term in SEARCH_TERMS:
        try:
            response = requests.get(
                f"{BASE}/search",
                params={
                    "key": key,
                    "part": "snippet",
                    "q": term,
                    "type": "video",
                    "order": "viewCount",
                    "publishedAfter": published_after,
                    "maxResults": 10,
                },
                timeout=20,
            )
            response.raise_for_status()
            videos = response.json().get("items", [])
            # CommentThreads.list is inexpensive relative to the daily default quota.
            for item in videos:
                snippet = item.get("snippet", {})
                video_id = item.get("id", {}).get("videoId")
                if not video_id:
                    continue

                comments = []
                try:
                    comment_response = requests.get(
                        f"{BASE}/commentThreads",
                        params={
                            "key": key,
                            "part": "snippet",
                            "videoId": video_id,
                            "maxResults": 15,
                            "order": "relevance",
                            "textFormat": "plainText",
                        },
                        timeout=20,
                    )
                    if comment_response.ok:
                        for thread in comment_response.json().get("items", []):
                            top = thread.get("snippet", {}).get("topLevelComment", {}).get("snippet", {})
                            text = top.get("textDisplay", "").strip()
                            if text:
                                comments.append(text[:400])
                except Exception as exc:
                    print(f"[YouTube] comment collection failed for {video_id}: {exc}")

                results.append({
                    "source": "YouTube",
                    "region": "Global",
                    "title": snippet.get("title", ""),
                    "url": f"https://www.youtube.com/watch?v={video_id}",
                    "published": snippet.get("publishedAt", ""),
                    "summary": snippet.get("description", "")[:700],
                    "comments": comments,
                    "engagement": None,
                })
        except Exception as exc:
            print(f"[YouTube] search failed for {term!r}: {exc}")

    seen, unique = set(), []
    for item in results:
        if item["url"] not in seen:
            seen.add(item["url"])
            unique.append(item)
    return unique
