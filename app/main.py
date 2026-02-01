import json
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import ANTHROPIC_API_KEY
from app.database import Article, Keyword, get_db, init_db
from app.services.news_service import refresh_all_keywords, refresh_news_for_keyword
from app.services.summarizer import generate_summary

app = FastAPI(title="뉴스 대시보드")

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def json_loads_filter(s: str):
    try:
        return json.loads(s) if s else []
    except (json.JSONDecodeError, TypeError):
        return []


templates.env.filters["from_json"] = json_loads_filter
templates.env.globals["ANTHROPIC_API_KEY"] = ANTHROPIC_API_KEY


@app.on_event("startup")
def startup():
    init_db()


# --- 대시보드 ---

@app.get("/", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    keyword_id: Optional[int] = Query(None),
    source: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    keywords = db.query(Keyword).order_by(Keyword.created_at.desc()).all()
    query = db.query(Article)

    if keyword_id:
        query = query.filter(Article.keyword_id == keyword_id)
    if source:
        query = query.filter(Article.source == source)

    articles = query.order_by(Article.published_at.desc()).limit(100).all()

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "keywords": keywords,
        "articles": articles,
        "current_keyword_id": keyword_id,
        "current_source": source,
    })


# --- HTMX 부분 렌더링: 뉴스 목록 ---

@app.get("/articles", response_class=HTMLResponse)
async def get_articles(
    request: Request,
    keyword_id: Optional[int] = Query(None),
    source: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(Article)
    if keyword_id:
        query = query.filter(Article.keyword_id == keyword_id)
    if source:
        query = query.filter(Article.source == source)

    articles = query.order_by(Article.published_at.desc()).limit(100).all()

    return templates.TemplateResponse("partials/news_list.html", {
        "request": request,
        "articles": articles,
    })


# --- 뉴스 상세 / 요약 ---

@app.get("/articles/{article_id}/summary", response_class=HTMLResponse)
async def article_summary(
    request: Request,
    article_id: int,
    db: Session = Depends(get_db),
):
    article = db.query(Article).filter(Article.id == article_id).first()
    if not article:
        return HTMLResponse("<p class='text-red-400'>기사를 찾을 수 없습니다.</p>")

    if not article.summary:
        article.summary = await generate_summary(article.url, article.snippet)
        db.commit()

    return templates.TemplateResponse("partials/news_detail.html", {
        "request": request,
        "article": article,
    })


# --- 키워드 관리 ---

@app.get("/keywords", response_class=HTMLResponse)
async def keywords_page(request: Request, db: Session = Depends(get_db)):
    keywords = db.query(Keyword).order_by(Keyword.created_at.desc()).all()
    return templates.TemplateResponse("keywords.html", {
        "request": request,
        "keywords": keywords,
    })


@app.post("/keywords", response_class=HTMLResponse)
async def add_keyword(
    request: Request,
    name: str = Form(...),
    db: Session = Depends(get_db),
):
    name = name.strip()
    if not name:
        return HTMLResponse("<p class='text-red-400'>키워드를 입력하세요.</p>")

    existing = db.query(Keyword).filter(Keyword.name == name).first()
    if existing:
        return HTMLResponse(f"<p class='text-yellow-400'>'{name}'은(는) 이미 등록된 키워드입니다.</p>")

    keyword = Keyword(name=name)
    db.add(keyword)
    db.commit()

    # HTMX 요청이면 부분 렌더링
    if request.headers.get("HX-Request"):
        keywords = db.query(Keyword).order_by(Keyword.created_at.desc()).all()
        return templates.TemplateResponse("partials/keyword_form.html", {
            "request": request,
            "keywords": keywords,
            "message": f"'{name}' 키워드가 추가되었습니다.",
        })

    return RedirectResponse("/keywords", status_code=303)


@app.delete("/keywords/{keyword_id}", response_class=HTMLResponse)
async def delete_keyword(
    request: Request,
    keyword_id: int,
    db: Session = Depends(get_db),
):
    keyword = db.query(Keyword).filter(Keyword.id == keyword_id).first()
    if keyword:
        db.delete(keyword)
        db.commit()

    if request.headers.get("HX-Request"):
        keywords = db.query(Keyword).order_by(Keyword.created_at.desc()).all()
        return templates.TemplateResponse("partials/keyword_form.html", {
            "request": request,
            "keywords": keywords,
            "message": "키워드가 삭제되었습니다.",
        })

    return RedirectResponse("/keywords", status_code=303)


# --- 새로고침 ---

@app.post("/refresh", response_class=HTMLResponse)
async def refresh_all(request: Request, db: Session = Depends(get_db)):
    count = await refresh_all_keywords(db)

    if request.headers.get("HX-Request"):
        query = db.query(Article)
        articles = query.order_by(Article.published_at.desc()).limit(100).all()
        return templates.TemplateResponse("partials/news_list.html", {
            "request": request,
            "articles": articles,
            "message": f"{count}개의 새 기사를 수집했습니다.",
        })

    return RedirectResponse("/", status_code=303)


@app.post("/refresh/{keyword_id}", response_class=HTMLResponse)
async def refresh_keyword(
    request: Request,
    keyword_id: int,
    db: Session = Depends(get_db),
):
    keyword = db.query(Keyword).filter(Keyword.id == keyword_id).first()
    if not keyword:
        return HTMLResponse("<p class='text-red-400'>키워드를 찾을 수 없습니다.</p>")

    count = await refresh_news_for_keyword(db, keyword)

    if request.headers.get("HX-Request"):
        articles = db.query(Article).filter(
            Article.keyword_id == keyword_id
        ).order_by(Article.published_at.desc()).limit(100).all()
        return templates.TemplateResponse("partials/news_list.html", {
            "request": request,
            "articles": articles,
            "message": f"'{keyword.name}': {count}개의 새 기사를 수집했습니다.",
        })

    return RedirectResponse("/", status_code=303)
