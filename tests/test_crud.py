from datetime import datetime, timezone

from app.crud import get_articles, save_articles
from tests.conftest import make_article


class TestSaveArticles:
    def test_save_valid_article(self, db):
        result = save_articles(db, [make_article(url="https://example.com/a1")])
        assert result["saved"] == 1
        assert result["skipped_duplicates"] == 0

    def test_save_multiple_returns_correct_count(self, db):
        articles = [make_article(url=f"https://example.com/{i}") for i in range(3)]
        result = save_articles(db, articles)
        assert result["saved"] == 3
        assert result["skipped_duplicates"] == 0

    def test_duplicate_url_is_skipped(self, db):
        save_articles(db, [make_article(url="https://example.com/dup")])
        result = save_articles(db, [make_article(url="https://example.com/dup", title="Other")])
        assert result["saved"] == 0
        assert result["skipped_duplicates"] == 1
        # Exactly one row must exist in the database.
        _, total = get_articles(db)
        assert total == 1


class TestGetArticlesOrdering:
    def test_ordered_by_published_at_desc(self, db):
        older = make_article(
            url="https://example.com/old",
            published_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        newer = make_article(
            url="https://example.com/new",
            published_at=datetime(2024, 6, 1, tzinfo=timezone.utc),
        )
        save_articles(db, [older, newer])
        articles, _ = get_articles(db)
        assert articles[0].url == "https://example.com/new"
        assert articles[1].url == "https://example.com/old"


class TestGetArticlesKeyword:
    def test_blank_keyword_returns_all(self, db):
        save_articles(db, [
            make_article(url="https://example.com/1"),
            make_article(url="https://example.com/2"),
        ])
        articles, total = get_articles(db, keyword="")
        assert total == 2
        assert len(articles) == 2

    def test_whitespace_only_keyword_returns_all(self, db):
        save_articles(db, [
            make_article(url="https://example.com/1"),
            make_article(url="https://example.com/2"),
        ])
        _, total = get_articles(db, keyword="   ")
        assert total == 2

    def test_keyword_filters_title(self, db):
        save_articles(db, [
            make_article(url="https://example.com/1", title="Drone attack news"),
            make_article(url="https://example.com/2", title="Unrelated article"),
        ])
        articles, total = get_articles(db, keyword="drone")
        assert total == 1
        assert articles[0].title == "Drone attack news"

    def test_keyword_is_case_insensitive(self, db):
        save_articles(db, [make_article(url="https://example.com/1", title="DRONE NEWS")])
        _, total = get_articles(db, keyword="drone")
        assert total == 1

    def test_keyword_filters_description(self, db):
        save_articles(db, [
            make_article(url="https://example.com/1", title="T1", description="UAV spotted"),
            make_article(url="https://example.com/2", title="T2", description="Nothing here"),
        ])
        _, total = get_articles(db, keyword="uav")
        assert total == 1

    def test_keyword_filters_content(self, db):
        save_articles(db, [
            make_article(url="https://example.com/1", title="T1", content="drone flight footage"),
            make_article(url="https://example.com/2", title="T2", content="nothing"),
        ])
        _, total = get_articles(db, keyword="flight")
        assert total == 1

    def test_keyword_filters_author(self, db):
        save_articles(db, [
            make_article(url="https://example.com/1", title="T1", author="Jane Drone"),
            make_article(url="https://example.com/2", title="T2", author="John Smith"),
        ])
        _, total = get_articles(db, keyword="jane")
        assert total == 1

    def test_keyword_filters_source_name(self, db):
        save_articles(db, [
            make_article(url="https://example.com/1", title="T1", source_name="DroneZone"),
            make_article(url="https://example.com/2", title="T2", source_name="TechDaily"),
        ])
        _, total = get_articles(db, keyword="dronezone")
        assert total == 1

    def test_no_match_returns_empty(self, db):
        save_articles(db, [make_article(url="https://example.com/1")])
        articles, total = get_articles(db, keyword="zzznomatch")
        assert total == 0
        assert articles == []


class TestGetArticlesWildcardEscaping:
    def test_percent_is_treated_as_literal(self, db):
        """% must match a literal percent sign, not act as a SQL LIKE wildcard."""
        save_articles(db, [
            make_article(url="https://example.com/1", title="100% drone coverage"),
            make_article(url="https://example.com/2", title="Unrelated article"),
        ])
        _, total = get_articles(db, keyword="%")
        assert total == 1

    def test_underscore_is_treated_as_literal(self, db):
        """_ must match a literal underscore, not act as a single-character wildcard."""
        save_articles(db, [
            make_article(url="https://example.com/1", title="snake_case drones"),
            make_article(url="https://example.com/2", title="Unrelated article"),
        ])
        _, total = get_articles(db, keyword="_")
        assert total == 1

    def test_backslash_is_treated_as_literal(self, db):
        """Backslash must match a literal backslash character."""
        save_articles(db, [
            make_article(url="https://example.com/1", title=r"path\to\drone"),
            make_article(url="https://example.com/2", title="Unrelated article"),
        ])
        _, total = get_articles(db, keyword="\\")
        assert total == 1


class TestGetArticlesPagination:
    def test_limit_restricts_results(self, db):
        save_articles(db, [make_article(url=f"https://example.com/{i}") for i in range(5)])
        articles, total = get_articles(db, limit=2)
        assert len(articles) == 2
        assert total == 5

    def test_offset_returns_next_page(self, db):
        for i in range(3):
            save_articles(db, [
                make_article(
                    url=f"https://example.com/{i}",
                    published_at=datetime(2024, 1, i + 1, tzinfo=timezone.utc),
                )
            ])
        page1, _ = get_articles(db, limit=2, offset=0)
        page2, _ = get_articles(db, limit=2, offset=2)
        assert len(page2) == 1
        assert page2[0].url not in {a.url for a in page1}
