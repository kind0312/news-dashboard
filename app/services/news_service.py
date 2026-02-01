import asyncio
import json
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher

from sqlalchemy.orm import Session

from app.crawlers import crawl_daum_news, crawl_google_news, crawl_naver_news
from app.database import Article, Keyword


def _similarity(a: str, b: str) -> float:
    """두 문자열의 유사도를 계산합니다."""
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def _deduplicate(articles: list[dict], threshold: float = 0.8) -> list[dict]:
    """제목 유사도 기반으로 중복 기사를 병합합니다."""
    if not articles:
        return []

    merged = []
    used = set()

    for i, art in enumerate(articles):
        if i in used:
            continue

        related = []
        for j in range(i + 1, len(articles)):
            if j in used:
                continue
            if _similarity(art["title"], articles[j]["title"]) >= threshold:
                related.append({"url": articles[j]["url"], "source": articles[j]["source"]})
                used.add(j)

        art["related_urls"] = json.dumps(related, ensure_ascii=False) if related else ""
        merged.append(art)
        used.add(i)

    return merged


def _delete_old_articles(db: Session, keyword_id: int | None = None) -> int:
    """24시간이 지난 기사를 삭제합니다."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    query = db.query(Article).filter(Article.published_at < cutoff)
    if keyword_id:
        query = query.filter(Article.keyword_id == keyword_id)
    count = query.delete()
    db.commit()
    return count


async def refresh_news_for_keyword(db: Session, keyword: Keyword) -> int:
    """특정 키워드에 대해 모든 소스에서 뉴스를 수집합니다."""
    # 24시간 지난 기사 삭제
    deleted = _delete_old_articles(db, keyword.id)
    if deleted:
        print(f"[{keyword.name}] {deleted}개의 오래된 기사 삭제")

    results = await asyncio.gather(
        crawl_google_news(keyword.name),
        crawl_naver_news(keyword.name),
        crawl_daum_news(keyword.name),
        return_exceptions=True,
    )

    all_articles = []
    for result in results:
        if isinstance(result, Exception):
            print(f"크롤링 오류: {result}")
            continue
        all_articles.extend(result)

    # 중복 제거
    deduplicated = _deduplicate(all_articles)

    # 기존 URL 목록 가져오기
    existing_urls = set(
        row[0]
        for row in db.query(Article.url).filter(Article.keyword_id == keyword.id).all()
    )

    count = 0
    for art in deduplicated:
        if art["url"] in existing_urls:
            continue

        article = Article(
            keyword_id=keyword.id,
            title=art["title"],
            url=art["url"],
            source=art["source"],
            snippet=art.get("snippet", ""),
            published_at=art.get("published_at"),
            crawled_at=datetime.now(timezone.utc),
            related_urls=art.get("related_urls", ""),
        )
        db.add(article)
        count += 1

    db.commit()
    return count


async def refresh_all_keywords(db: Session) -> int:
    """모든 키워드에 대해 뉴스를 수집합니다."""
    # 전체 새로고침 시 모든 키워드의 오래된 기사 삭제
    _delete_old_articles(db)
    keywords = db.query(Keyword).all()
    total = 0
    for kw in keywords:
        total += await refresh_news_for_keyword(db, kw)
    return total
