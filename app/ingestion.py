import logging
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app import crud
from app.models import Article
from app.news_client import fetch_articles

logger = logging.getLogger(__name__)

# Single-word terms use word-boundary matching to avoid false substring matches.
# Phrase terms use simple lowercase substring matching.
_DRONE_WORD_PATTERN = re.compile(
    r'\b(?:drone|drones|uav|uavs|quadcopter|multicopter)\b',
)
_DRONE_PHRASE_TERMS = (
    "unmanned aerial vehicle",
    "unmanned aircraft",
)


def _is_drone_related(*values: str | None) -> bool:
    combined = " ".join(v for v in values if v).lower()
    if _DRONE_WORD_PATTERN.search(combined):
        return True
    return any(phrase in combined for phrase in _DRONE_PHRASE_TERMS)


def run_ingestion(db: Session) -> dict[str, int]:
    """Fetch articles from News API and persist new ones to the database.

    Returns:
        A dict with fetched, saved, skipped_duplicates, skipped_invalid counts.

    Raises:
        Exceptions from ``news_client.fetch_articles`` if fetching fails.
    """
    raw_articles = fetch_articles()
    fetched = len(raw_articles)

    valid_articles: list[Article] = []
    skipped_invalid = 0

    for raw in raw_articles:
        article = _parse_article(raw)
        if article is None:
            skipped_invalid += 1
        else:
            valid_articles.append(article)

    counts = crud.save_articles(db, valid_articles)

    return {
        "fetched": fetched,
        "saved": counts["saved"],
        "skipped_duplicates": counts["skipped_duplicates"],
        "skipped_invalid": skipped_invalid,
    }


def _clean_optional_str(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


def _parse_published_at(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        logger.warning("Unparseable publishedAt: %r", value)
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt


def _is_valid_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _parse_article(raw: Any) -> Article | None:
    if not isinstance(raw, dict):
        return None

    title = _clean_optional_str(raw.get("title"))
    if not title or title == "[Removed]":
        return None

    url = _clean_optional_str(raw.get("url"))
    if not url or not _is_valid_url(url):
        return None

    published_at = _parse_published_at(raw.get("publishedAt"))
    if published_at is None:
        return None

    description = _clean_optional_str(raw.get("description"))
    content = _clean_optional_str(raw.get("content"))

    if not _is_drone_related(title, description, content):
        return None

    source = raw.get("source")
    source_name = _clean_optional_str(source.get("name") if isinstance(source, dict) else None)

    return Article(
        title=title,
        description=description,
        url=url,
        source_name=source_name,
        author=_clean_optional_str(raw.get("author")),
        published_at=published_at,
        image_url=_clean_optional_str(raw.get("urlToImage")),
        content=content,
        fetched_at=datetime.now(timezone.utc),
    )
