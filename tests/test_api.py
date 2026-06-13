from datetime import datetime, timezone
from unittest.mock import patch

from app.crud import save_articles
from app.news_client import NewsAPIError
from tests.conftest import make_article

# Patch target: news.py binds `run_ingestion` via `from app.ingestion import run_ingestion`.
_PATCH_REFRESH = "app.routers.news.run_ingestion"

_MOCK_COUNTS = {
    "fetched": 5,
    "saved": 3,
    "skipped_duplicates": 1,
    "skipped_invalid": 1,
}

# Patch target: news.py binds `fetch_author_info` via `from app.author_client import fetch_author_info`.
_PATCH_AUTHOR = "app.routers.news.fetch_author_info"

_MOCK_AUTHOR_INFO = {
    "title": "Jane Smith",
    "summary": "Jane Smith is a journalist and author.",
    "url": "https://en.wikipedia.org/wiki/Jane_Smith",
}


class TestHealthEndpoint:
    def test_returns_200_with_ok_status(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


class TestFrontendEndpoint:
    def test_returns_200_html_with_drone_news_title(self, client):
        resp = client.get("/")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]
        assert b"Drone News" in resp.content


class TestGetNewsEndpoint:
    def test_empty_db_returns_empty_list_and_zero_total(self, client):
        resp = client.get("/api/news")
        assert resp.status_code == 200
        data = resp.json()
        assert data["articles"] == []
        assert data["total"] == 0

    def test_seeded_article_fields_are_present_in_response(self, client, db):
        save_articles(db, [
            make_article(
                url="https://example.com/1",
                title="Test Drone Article",
                source_name="DroneWatch",
                author="Jane Smith",
            )
        ])
        resp = client.get("/api/news")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        a = data["articles"][0]
        assert "id" in a
        assert a["title"] == "Test Drone Article"
        assert a["url"] == "https://example.com/1"
        assert a["source_name"] == "DroneWatch"
        assert a["author"] == "Jane Smith"
        assert "published_at" in a
        assert "fetched_at" in a

    def test_articles_ordered_by_published_at_desc(self, client, db):
        save_articles(db, [
            make_article(
                url="https://example.com/old",
                title="Older Article",
                published_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
            ),
            make_article(
                url="https://example.com/new",
                title="Newer Article",
                published_at=datetime(2024, 6, 1, tzinfo=timezone.utc),
            ),
        ])
        resp = client.get("/api/news")
        assert resp.status_code == 200
        articles = resp.json()["articles"]
        assert articles[0]["title"] == "Newer Article"
        assert articles[1]["title"] == "Older Article"

    def test_keyword_filter_returns_matching_article(self, client, db):
        save_articles(db, [
            make_article(url="https://example.com/1", title="Military drone strike"),
            make_article(url="https://example.com/2", title="Consumer quadcopter"),
        ])
        resp = client.get("/api/news?keyword=military")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["articles"][0]["title"] == "Military drone strike"

    def test_keyword_no_match_returns_empty_list_and_zero_total(self, client, db):
        save_articles(db, [make_article(url="https://example.com/1")])
        resp = client.get("/api/news?keyword=zzznomatch")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["articles"] == []

    def test_limit_zero_returns_422(self, client):
        assert client.get("/api/news?limit=0").status_code == 422

    def test_limit_above_max_returns_422(self, client):
        assert client.get("/api/news?limit=101").status_code == 422

    def test_negative_offset_returns_422(self, client):
        assert client.get("/api/news?offset=-1").status_code == 422

    def test_keyword_longer_than_200_chars_returns_422(self, client):
        long_keyword = "a" * 201
        assert client.get(f"/api/news?keyword={long_keyword}").status_code == 422


class TestAuthorInfoEndpoint:
    def test_missing_article_returns_404(self, client):
        resp = client.get("/api/news/999/author")

        assert resp.status_code == 404
        assert "Article not found" in resp.json()["detail"]

    def test_article_with_null_author_returns_unavailable(self, client, db):
        save_articles(db, [
            make_article(url="https://example.com/null-author", author=None)
        ])

        article = client.get("/api/news").json()["articles"][0]
        resp = client.get(f"/api/news/{article['id']}/author")

        assert resp.status_code == 200
        data = resp.json()
        assert data["article_id"] == article["id"]
        assert data["author"] is None
        assert data["available"] is False
        assert data["source"] is None
        assert data["title"] is None
        assert data["summary"] is None
        assert data["url"] is None

    def test_article_with_blank_author_returns_unavailable(self, client, db):
        save_articles(db, [
            make_article(url="https://example.com/blank-author", author="   ")
        ])

        article = client.get("/api/news").json()["articles"][0]
        resp = client.get(f"/api/news/{article['id']}/author")

        assert resp.status_code == 200
        data = resp.json()
        assert data["article_id"] == article["id"]
        assert data["author"] is None
        assert data["available"] is False
        assert data["source"] is None
        assert data["title"] is None
        assert data["summary"] is None
        assert data["url"] is None

    def test_author_lookup_success_returns_wikipedia_info(self, client, db):
        save_articles(db, [
            make_article(
                url="https://example.com/author-success",
                author="  Jane Smith  ",
            )
        ])

        article = client.get("/api/news").json()["articles"][0]
        with patch(_PATCH_AUTHOR, return_value=_MOCK_AUTHOR_INFO) as mock_lookup:
            resp = client.get(f"/api/news/{article['id']}/author")

        assert resp.status_code == 200
        data = resp.json()
        assert data["article_id"] == article["id"]
        assert data["author"] == "Jane Smith"
        assert data["available"] is True
        assert data["source"] == "wikipedia"
        assert data["title"] == _MOCK_AUTHOR_INFO["title"]
        assert data["summary"] == _MOCK_AUTHOR_INFO["summary"]
        assert data["url"] == _MOCK_AUTHOR_INFO["url"]
        mock_lookup.assert_called_once_with("Jane Smith")

    def test_author_lookup_none_returns_unavailable(self, client, db):
        save_articles(db, [
            make_article(url="https://example.com/author-none", author="Jane Smith")
        ])

        article = client.get("/api/news").json()["articles"][0]
        with patch(_PATCH_AUTHOR, return_value=None) as mock_lookup:
            resp = client.get(f"/api/news/{article['id']}/author")

        assert resp.status_code == 200
        data = resp.json()
        assert data["article_id"] == article["id"]
        assert data["author"] == "Jane Smith"
        assert data["available"] is False
        assert data["source"] == "wikipedia"
        assert data["title"] is None
        assert data["summary"] is None
        assert data["url"] is None
        mock_lookup.assert_called_once_with("Jane Smith")

    def test_author_lookup_exception_returns_unavailable(self, client, db):
        save_articles(db, [
            make_article(
                url="https://example.com/author-exception",
                author="Jane Smith",
            )
        ])

        article = client.get("/api/news").json()["articles"][0]
        with patch(_PATCH_AUTHOR, side_effect=RuntimeError("boom")) as mock_lookup:
            resp = client.get(f"/api/news/{article['id']}/author")

        assert resp.status_code == 200
        data = resp.json()
        assert data["article_id"] == article["id"]
        assert data["author"] == "Jane Smith"
        assert data["available"] is False
        assert data["source"] == "wikipedia"
        assert data["title"] is None
        assert data["summary"] is None
        assert data["url"] is None
        mock_lookup.assert_called_once_with("Jane Smith")


class TestRefreshEndpoint:
    def test_success_returns_200_with_full_counts(self, client):
        with patch(_PATCH_REFRESH, return_value=_MOCK_COUNTS) as mock_refresh:
            resp = client.post("/api/news/refresh")
        assert resp.status_code == 200
        assert resp.json() == _MOCK_COUNTS
        mock_refresh.assert_called_once()

    def test_news_api_error_returns_503_with_message_in_detail(self, client):
        with patch(_PATCH_REFRESH, side_effect=NewsAPIError("key missing")):
            resp = client.post("/api/news/refresh")
        assert resp.status_code == 503
        assert "key missing" in resp.json()["detail"]

    def test_unexpected_error_returns_500_with_message_in_detail(self, client):
        with patch(_PATCH_REFRESH, side_effect=RuntimeError("unexpected")):
            resp = client.post("/api/news/refresh")
        assert resp.status_code == 500
        assert "Unexpected error during news refresh" in resp.json()["detail"]
