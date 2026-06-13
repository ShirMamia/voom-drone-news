import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import crud
from app.author_client import fetch_author_info
from app.database import get_db
from app.ingestion import run_ingestion
from app.models import Article
from app.news_client import NewsAPIError
from app.schemas import AuthorInfoOut, NewsListOut, RefreshResult

logger = logging.getLogger(__name__)

router = APIRouter(tags=["news"])


@router.get("/api/news", response_model=NewsListOut)
def get_news(
    keyword: str | None = Query(
        default=None,
        max_length=200,
        description="Filter articles by keyword",
    ),
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Number of articles to return",
    ),
    offset: int = Query(
        default=0,
        ge=0,
        description="Pagination offset",
    ),
    db: Session = Depends(get_db),
) -> NewsListOut:
    articles, total = crud.get_articles(
        db,
        keyword=keyword,
        limit=limit,
        offset=offset,
    )
    return NewsListOut(articles=articles, total=total)


@router.get("/api/news/{article_id}/author", response_model=AuthorInfoOut)
def get_article_author_info(
    article_id: int,
    db: Session = Depends(get_db),
) -> AuthorInfoOut:
    article = db.get(Article, article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")

    author = (article.author or "").strip()
    if not author:
        return AuthorInfoOut(article_id=article.id, author=None, available=False)

    try:
        info = fetch_author_info(author)
    except Exception:
        logger.exception("Unexpected error during author lookup for article %d", article.id)
        info = None

    if info is None:
        return AuthorInfoOut(
            article_id=article.id,
            author=author,
            available=False,
            source="wikipedia",
        )

    return AuthorInfoOut(
        article_id=article.id,
        author=author,
        available=True,
        source="wikipedia",
        title=info["title"],
        summary=info["summary"],
        url=info["url"],
    )


@router.post("/api/news/refresh", response_model=RefreshResult)
def refresh_news(db: Session = Depends(get_db)) -> RefreshResult:
    try:
        counts = run_ingestion(db)
    except NewsAPIError as exc:
        logger.warning("News API error during refresh: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected error during news refresh")
        raise HTTPException(
            status_code=500,
            detail="Unexpected error during news refresh",
        ) from exc

    return RefreshResult(**counts)
