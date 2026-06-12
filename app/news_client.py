import logging
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_NEWS_API_URL = "https://newsapi.org/v2/everything"
_DRONE_QUERY = 'drone OR drones OR UAV OR "unmanned aerial vehicle" OR "unmanned aircraft"'


class NewsAPIError(Exception):
    """Raised when News API cannot be reached or returns an invalid response."""


def fetch_articles() -> list[dict[str, Any]]:
    """Fetch latest drone-related articles from News API.

    Returns:
        A list of raw article dictionaries from News API.

    Raises:
        NewsAPIError: If the API key is missing, the request fails,
        or the response structure is invalid.
    """
    api_key = settings.NEWS_API_KEY.strip() if settings.NEWS_API_KEY else ""

    if not api_key:
        raise NewsAPIError("NEWS_API_KEY is not configured")

    params = {
        "q": _DRONE_QUERY,
        "searchIn": "title,description,content",
        "language": "en",
        "sortBy": "publishedAt",
        "pageSize": settings.NEWS_API_PAGE_SIZE,
    }

    headers = {
        "X-Api-Key": api_key,
    }

    try:
        response = httpx.get(
            _NEWS_API_URL,
            params=params,
            headers=headers,
            timeout=settings.NEWS_API_TIMEOUT_SECONDS,
        )
    except httpx.RequestError as exc:
        raise NewsAPIError("Network error while contacting News API") from exc

    if response.status_code != 200:
        logger.warning("News API returned HTTP %s", response.status_code)
        raise NewsAPIError(f"News API returned HTTP {response.status_code}")

    try:
        data = response.json()
    except ValueError as exc:
        raise NewsAPIError("News API returned invalid JSON") from exc

    if not isinstance(data, dict):
        raise NewsAPIError("News API returned an invalid response structure")

    if data.get("status") != "ok":
        error_code = data.get("code", "unknown_error")
        logger.warning("News API returned error status: %s", error_code)
        raise NewsAPIError(f"News API returned error status: {error_code}")

    articles = data.get("articles")

    if not isinstance(articles, list):
        raise NewsAPIError("News API response is missing a valid articles list")

    logger.info("News API returned %d articles", len(articles))
    return articles
