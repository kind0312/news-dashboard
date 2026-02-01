import re
import urllib.parse
from datetime import datetime, timedelta, timezone

import httpx
from bs4 import BeautifulSoup

# 모바일 UA 사용 - 네이버 PC 뉴스 검색은 JS 렌더링이라 httpx로 불가
HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Accept-Language": "ko-KR,ko;q=0.9",
}

_RELATIVE_TIME_RE = re.compile(r"(\d+)\s*(초|분|시간|일|주|개월|년)\s*전")
_ABSOLUTE_DATE_RE = re.compile(r"(\d{4})\.(\d{1,2})\.(\d{1,2})")


def _parse_time(text: str) -> datetime | None:
    """'N분 전', 'N시간 전', '2025.01.15.' 등의 시간 텍스트를 파싱합니다."""
    now = datetime.now(timezone.utc)

    m = _RELATIVE_TIME_RE.search(text)
    if m:
        value = int(m.group(1))
        unit = m.group(2)
        if unit == "초":
            return now - timedelta(seconds=value)
        elif unit == "분":
            return now - timedelta(minutes=value)
        elif unit == "시간":
            return now - timedelta(hours=value)
        elif unit == "일":
            return now - timedelta(days=value)
        elif unit == "주":
            return now - timedelta(weeks=value)
        elif unit == "개월":
            return now - timedelta(days=value * 30)
        elif unit == "년":
            return now - timedelta(days=value * 365)

    m = _ABSOLUTE_DATE_RE.search(text)
    if m:
        try:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=timezone.utc)
        except ValueError:
            pass

    return None


async def crawl_naver_news(keyword: str, max_results: int = 10) -> list[dict]:
    """네이버 모바일 뉴스 검색 결과를 스크래핑합니다."""
    encoded = urllib.parse.quote(keyword)
    url = f"https://m.search.naver.com/search.naver?where=m_news&query={encoded}&sort=1"

    articles = []
    try:
        async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=15) as client:
            resp = await client.get(url)
            resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")

        # 뉴스 목록 컨테이너 하위의 아이템별 파싱
        news_list = soup.select_one("div.fds-news-item-list-tab")
        if not news_list:
            return articles

        # 각 아이템 컨테이너를 순회
        item_containers = [
            c for c in news_list.children
            if hasattr(c, "name") and c.name
        ]

        seen_urls = set()
        for container in item_containers:
            # 뉴스 링크 추출 (텍스트 10자 이상, http로 시작)
            all_links = container.find_all("a", href=True)
            news_links = [
                a for a in all_links
                if a.get("href", "").startswith("http") and len(a.get_text(strip=True)) > 10
            ]
            if not news_links:
                continue

            # URL별로 그룹핑하여 제목/snippet 분리
            from collections import defaultdict
            by_href = defaultdict(list)
            for a in news_links:
                by_href[a.get("href", "")].append(a.get_text(strip=True))

            for href, texts in by_href.items():
                if href in seen_urls:
                    continue
                seen_urls.add(href)

                texts_sorted = sorted(texts, key=len)
                title = texts_sorted[0]
                snippet = texts_sorted[-1] if len(texts_sorted) > 1 and texts_sorted[-1] != title else ""

                # 시간 추출
                time_el = container.select_one("span.sds-comps-profile-info-subtext")
                published_at = None
                if time_el:
                    published_at = _parse_time(time_el.get_text(strip=True))
                if not published_at:
                    published_at = datetime.now(timezone.utc)

                articles.append({
                    "title": title,
                    "url": href,
                    "source": "naver",
                    "snippet": snippet[:300],
                    "published_at": published_at,
                })

            if len(articles) >= max_results:
                break

    except Exception as e:
        print(f"[Naver] 크롤링 오류: {e}")

    return articles[:max_results]
