import logging

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Article

logger = logging.getLogger(__name__)


def _escape_like(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


def get_articles(
    db: Session,
    keyword: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[Article], int]:
    """Return a page of articles and the total matching count.

    Keyword is matched case-insensitively against title, description,
    content, author, and source_name. SQL LIKE wildcards are escaped.
    """
    stmt = select(Article)

    kw = (keyword or "").strip()
    if kw:
        pattern = f"%{_escape_like(kw.lower())}%"
        stmt = stmt.where(
            or_(
                func.lower(func.coalesce(Article.title, "")).like(pattern, escape="\\"),
                func.lower(func.coalesce(Article.description, "")).like(pattern, escape="\\"),
                func.lower(func.coalesce(Article.content, "")).like(pattern, escape="\\"),
                func.lower(func.coalesce(Article.author, "")).like(pattern, escape="\\"),
                func.lower(func.coalesce(Article.source_name, "")).like(pattern, escape="\\"),
            )
        )

    total: int = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

    articles = (
        db.execute(stmt.order_by(Article.published_at.desc()).offset(offset).limit(limit))
        .scalars()
        .all()
    )

    return list(articles), total


def save_articles(db: Session, articles: list[Article]) -> dict[str, int]:
    """Persist Article ORM instances, skipping duplicates by URL.

    Returns:
        A dict with ``saved`` and ``skipped_duplicates`` counts.
    """
    saved = 0
    skipped_duplicates = 0

    for article in articles:
        try:
            db.add(article)
            db.commit()
            saved += 1
        except IntegrityError:
            db.rollback()
            skipped_duplicates += 1
            logger.debug("Skipped duplicate URL: %s", article.url)

    return {"saved": saved, "skipped_duplicates": skipped_duplicates}
