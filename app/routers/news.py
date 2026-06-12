import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import crud
from app.database import get_db
from app.ingestion import run_ingestion
from app.news_client import NewsAPIError
from app.schemas import NewsListOut, RefreshResult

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
