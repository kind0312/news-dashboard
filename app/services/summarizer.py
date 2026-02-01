import re

import httpx
from bs4 import BeautifulSoup

from app.config import ANTHROPIC_API_KEY

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
}


async def fetch_article_text(url: str) -> str:
    """기사 URL에서 본문 텍스트를 추출합니다."""
    try:
        async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=15) as client:
            resp = await client.get(url)
            resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")

        # 스크립트/스타일 태그 제거
        for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
            tag.decompose()

        # 일반적인 뉴스 본문 셀렉터 시도
        selectors = [
            "article",
            "#articleBodyContents",  # 네이버
            "#dic_area",  # 네이버 신형
            ".article_body",
            "#harmonyContainer",
            ".news_end",
            "#newsViewArea",
            "div[itemprop='articleBody']",
            ".article-body",
            ".story-body",
        ]
        for sel in selectors:
            el = soup.select_one(sel)
            if el and len(el.get_text(strip=True)) > 100:
                return el.get_text(separator="\n", strip=True)

        # 폴백: <p> 태그들에서 추출
        paragraphs = soup.find_all("p")
        text = "\n".join(p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 20)
        if len(text) > 100:
            return text

        # 최종 폴백
        return soup.get_text(separator="\n", strip=True)[:3000]
    except Exception as e:
        return f"본문을 가져올 수 없습니다: {e}"


def extract_summary(text: str, num_sentences: int = 3) -> str:
    """텍스트에서 앞 N문장을 발췌합니다."""
    # 문장 분리
    sentences = re.split(r"(?<=[.!?。])\s+", text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 10]
    if not sentences:
        return text[:500] if text else "요약할 내용이 없습니다."
    return " ".join(sentences[:num_sentences])


async def summarize_with_claude(text: str) -> str:
    """Claude API를 사용하여 기사를 요약합니다."""
    try:
        import anthropic

        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        # 본문이 너무 길면 자르기
        truncated = text[:4000]

        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=500,
            messages=[
                {
                    "role": "user",
                    "content": f"다음 뉴스 기사를 한국어로 3-4문장으로 핵심 내용만 요약해주세요:\n\n{truncated}",
                }
            ],
        )
        return message.content[0].text
    except Exception as e:
        return f"AI 요약 실패: {e}"


async def generate_summary(url: str, snippet: str = "") -> str:
    """기사 URL에서 본문을 추출하고 요약을 생성합니다."""
    text = await fetch_article_text(url)

    if text.startswith("본문을 가져올 수 없습니다"):
        # 본문 추출 실패 시 snippet 사용
        if snippet:
            text = snippet
        else:
            return "요약을 생성할 수 없습니다."

    if ANTHROPIC_API_KEY:
        return await summarize_with_claude(text)
    else:
        return extract_summary(text)
