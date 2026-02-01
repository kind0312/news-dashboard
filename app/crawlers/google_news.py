import urllib.parse
from datetime import datetime, timezone

import feedparser


async def crawl_google_news(keyword: str, max_results: int = 10) -> list[dict]:
    """Google News RSS 피드에서 뉴스를 수집합니다."""
    encoded = urllib.parse.quote(keyword)
    url = f"https://news.google.com/rss/search?q={encoded}&hl=ko&gl=KR&ceid=KR:ko"

    feed = feedparser.parse(url)
    articles = []

    for entry in feed.entries[:max_results]:
        published_at = None
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            published_at = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)

        articles.append({
            "title": entry.get("title", ""),
            "url": entry.get("link", ""),
            "source": "google",
            "snippet": entry.get("summary", "").replace("<b>", "").replace("</b>", ""),
            "published_at": published_at,
        })

    return articles
