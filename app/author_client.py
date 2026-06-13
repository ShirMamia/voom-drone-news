import logging
from typing import TypedDict
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)

_WIKIPEDIA_SUMMARY_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
_TIMEOUT = 5.0
_HEADERS = {
    "User-Agent": "voom-drone-news/1.0 (home assignment author lookup)",
}


class AuthorInfo(TypedDict):
    title: str
    summary: str
    url: str


def fetch_author_info(author_name: str) -> AuthorInfo | None:
    """Look up author information via the Wikipedia REST API.

    Returns an AuthorInfo dict when a standard Wikipedia page is found,
    or None when the author is not found, the page is ambiguous,
    or a network error occurs.
    """
    cleaned = author_name.strip()
    if not cleaned:
        return None

    normalized = quote(cleaned.replace(" ", "_"), safe="")
    url = _WIKIPEDIA_SUMMARY_URL.format(title=normalized)

    try:
        response = httpx.get(
            url,
            headers=_HEADERS,
            timeout=_TIMEOUT,
            follow_redirects=True,
        )
    except httpx.RequestError:
        logger.warning("Wikipedia lookup failed for %r: network error", cleaned)
        return None

    if response.status_code == 404:
        return None

    if response.status_code != 200:
        logger.warning(
            "Wikipedia returned HTTP %s for %r", response.status_code, cleaned
        )
        return None

    try:
        data = response.json()
    except ValueError:
        logger.warning("Wikipedia returned invalid JSON for %r", cleaned)
        return None

    # Reject disambiguation pages and non-article types.
    if data.get("type") != "standard":
        return None

    title = data.get("title", "")
    summary = data.get("extract", "")
    desktop_url = data.get("content_urls", {}).get("desktop", {}).get("page", "")

    if not title or not desktop_url:
        return None

    return {
        "title": title,
        "summary": summary,
        "url": desktop_url,
    }
