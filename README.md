# 뉴스 대시보드

키워드를 등록하면 **구글뉴스, 네이버뉴스, 다음뉴스**에서 최신 뉴스를 수집하고, AI 요약과 함께 한곳에서 볼 수 있는 웹 대시보드입니다.

## 주요 기능

- **멀티소스 뉴스 수집** - Google News RSS, 네이버 뉴스, 다음 뉴스 동시 크롤링
- **키워드 관리** - 관심 키워드 추가/삭제
- **AI 요약** - Claude API 키 설정 시 AI 요약 자동 활성화, 미설정 시 본문 발췌 요약
- **중복 제거** - 제목 유사도(80%) 기반 중복 기사 병합, 다른 출처 링크 표시
- **필터링** - 키워드별, 소스별 필터
- **자동 정리** - 새로고침 시 24시간 지난 기사 자동 삭제
- **다크 모드 UI** - HTMX + TailwindCSS 기반 SPA 스타일 인터페이스

## 기술 스택

| 구분 | 기술 |
|------|------|
| Backend | Python 3.11+, FastAPI |
| DB | SQLite (SQLAlchemy ORM) |
| 크롤링 | httpx + BeautifulSoup4, feedparser (Google RSS) |
| AI 요약 | Anthropic Claude API (선택) |
| Frontend | Jinja2 + HTMX + TailwindCSS CDN |

## 설치 및 실행

```bash
# 의존성 설치
pip install -r requirements.txt

# (선택) .env 파일에 Claude API 키 설정
echo "ANTHROPIC_API_KEY=sk-ant-..." > .env

# 서버 실행
python run.py
```

브라우저에서 `http://localhost:8000` 접속

## 사용 방법

1. **키워드 관리** 페이지에서 관심 키워드 등록 (예: 인공지능, 삼성전자)
2. **대시보드**에서 새로고침 버튼 클릭하여 뉴스 수집
3. 키워드별 탭, 소스별 필터로 원하는 뉴스 탐색
4. 기사의 **요약** 버튼 클릭하여 AI 요약 확인

## 프로젝트 구조

```
news-dashboard/
├── app/
│   ├── main.py              # FastAPI 라우터
│   ├── config.py            # 환경변수 설정
│   ├── database.py          # SQLAlchemy 모델
│   ├── crawlers/
│   │   ├── google_news.py   # Google News RSS 크롤러
│   │   ├── naver_news.py    # 네이버 뉴스 크롤러
│   │   └── daum_news.py     # 다음 뉴스 크롤러
│   ├── services/
│   │   ├── news_service.py  # 뉴스 수집/중복제거/정리
│   │   └── summarizer.py    # AI 요약 서비스
│   └── templates/           # Jinja2 + HTMX 템플릿
├── requirements.txt
├── .env                     # API 키 (gitignore)
└── run.py                   # 서버 실행
```
