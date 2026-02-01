import re
import urllib.parse
from datetime import datetime, timedelta, timezone

import httpx
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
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


async def crawl_daum_news(keyword: str, max_results: int = 10) -> list[dict]:
    """다음 뉴스 검색 결과를 스크래핑합니다."""
    encoded = urllib.parse.quote(keyword)
    url = f"https://search.daum.net/search?w=news&q={encoded}&sort=recency"

    articles = []
    try:
        async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=15) as client:
            resp = await client.get(url)
            resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")

        # 다음 뉴스: li[data-docid] > div.c-item-content 안에 기사 정보
        news_items = soup.select("li[data-docid]")
        for item in news_items[:max_results]:
            # 제목: div.item-title > strong.tit-g > a
            title_el = item.select_one("div.item-title a")
            if not title_el:
                continue

            title = title_el.get_text(strip=True)
            link = title_el.get("href", "")

            # snippet: p.conts-desc > a
            snippet_el = item.select_one("p.conts-desc")
            snippet = snippet_el.get_text(strip=True) if snippet_el else ""

            # 시간: span.gem-subinfo > span.txt_info (예: "32분전", "3시간전", "2025.01.15.")
            time_el = item.select_one("span.gem-subinfo span.txt_info")
            published_at = None
            if time_el:
                published_at = _parse_time(time_el.get_text(strip=True))
            if not published_at:
                published_at = datetime.now(timezone.utc)

            articles.append({
                "title": title,
                "url": link,
                "source": "daum",
                "snippet": snippet[:300],
                "published_at": published_at,
            })
    except Exception as e:
        print(f"[Daum] 크롤링 오류: {e}")

    return articles
