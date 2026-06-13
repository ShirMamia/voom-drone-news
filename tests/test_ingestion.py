from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from sqlalchemy import func, select

from app.ingestion import run_ingestion
from app.models import Article

# Patch target: ingestion.py binds `fetch_articles` into its own namespace via
# `from app.news_client import fetch_articles`, so we patch that bound name.
_PATCH_TARGET = "app.ingestion.fetch_articles"

# All required fields present; title and description contain drone-related terms.
_VALID_RAW = {
    "title": "Drone spotted over airport",
    "url": "https://example.com/drone-airport",
    "publishedAt": "2024-06-01T12:00:00Z",
    "source": {"name": "DroneWatch"},
    "author": "Jane Smith",
    "description": "A drone was spotted near the runway.",
    "urlToImage": "https://example.com/image.jpg",
    "content": "Full article content here.",
}

# Structurally valid but contains no drone-related terms in title, description, or content.
_IRRELEVANT_RAW = {
    "title": "Celebrity news update",
    "url": "https://example.com/celeb-news",
    "publishedAt": "2024-06-01T12:00:00Z",
    "source": {"name": "EntertainmentWeekly"},
    "author": "John Smith",
    "description": "A famous actor attended the premiere.",
    "urlToImage": None,
    "content": "The event was attended by many celebrities.",
}


def _patch_fetch(articles):
    return patch(_PATCH_TARGET, return_value=articles)


def _count_articles(db) -> int:
    return db.execute(select(func.count()).select_from(Article)).scalar_one()


def _as_utc(dt: datetime) -> datetime:
    """Normalise a datetime to UTC regardless of whether SQLite stripped tzinfo."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class TestRunIngestionCounts:
    def test_counts_include_all_expected_keys(self, db):
        with _patch_fetch([_VALID_RAW]):
            counts = run_ingestion(db)
        assert set(counts.keys()) == {"fetched", "saved", "skipped_duplicates", "skipped_invalid"}

    def test_valid_article_produces_correct_counts(self, db):
        with _patch_fetch([_VALID_RAW]):
            counts = run_ingestion(db)
        assert counts == {
            "fetched": 1,
            "saved": 1,
            "skipped_duplicates": 0,
            "skipped_invalid": 0,
        }


class TestRunIngestionDatabaseState:
    def test_valid_article_fields_are_persisted_correctly(self, db):
        with _patch_fetch([_VALID_RAW]):
            run_ingestion(db)
        articles = db.execute(select(Article)).scalars().all()
        assert len(articles) == 1
        a = articles[0]
        assert a.title == "Drone spotted over airport"
        assert a.url == "https://example.com/drone-airport"
        assert a.source_name == "DroneWatch"
        assert a.author == "Jane Smith"
        assert a.description == "A drone was spotted near the runway."
        assert a.image_url == "https://example.com/image.jpg"
        assert a.content == "Full article content here."

    def test_invalid_article_leaves_db_empty(self, db):
        raw = {**_VALID_RAW, "title": None, "url": "https://example.com/notitle"}
        with _patch_fetch([raw]):
            run_ingestion(db)
        assert _count_articles(db) == 0

    def test_optional_fields_are_none_when_absent(self, db):
        raw = {
            "title": "Minimal drone article",
            "url": "https://example.com/minimal",
            "publishedAt": "2024-06-01T12:00:00Z",
        }
        with _patch_fetch([raw]):
            run_ingestion(db)
        a = db.execute(select(Article)).scalars().one()
        assert a.source_name is None
        assert a.author is None
        assert a.description is None
        assert a.image_url is None
        assert a.content is None

    def test_empty_optional_strings_become_none(self, db):
        raw = {
            "title": "Drone article with blank optionals",
            "url": "https://example.com/blank-optionals",
            "publishedAt": "2024-06-01T12:00:00Z",
            "source": {"name": ""},
            "author": "",
            "description": "",
            "urlToImage": "",
            "content": "",
        }
        with _patch_fetch([raw]):
            run_ingestion(db)
        a = db.execute(select(Article)).scalars().one()
        assert a.source_name is None
        assert a.author is None
        assert a.description is None
        assert a.image_url is None
        assert a.content is None


class TestRunIngestionInvalidArticles:
    def test_missing_title_is_skipped(self, db):
        raw = {**_VALID_RAW, "title": None, "url": "https://example.com/notitle"}
        with _patch_fetch([raw]):
            counts = run_ingestion(db)
        assert counts["skipped_invalid"] == 1
        assert counts["saved"] == 0
        assert _count_articles(db) == 0

    def test_removed_title_is_skipped(self, db):
        raw = {**_VALID_RAW, "title": "[Removed]", "url": "https://example.com/removed"}
        with _patch_fetch([raw]):
            counts = run_ingestion(db)
        assert counts["skipped_invalid"] == 1
        assert counts["saved"] == 0
        assert _count_articles(db) == 0

    def test_missing_url_is_skipped(self, db):
        raw = {**_VALID_RAW, "url": None}
        with _patch_fetch([raw]):
            counts = run_ingestion(db)
        assert counts["skipped_invalid"] == 1
        assert counts["saved"] == 0
        assert _count_articles(db) == 0

    def test_invalid_url_scheme_is_skipped(self, db):
        raw = {**_VALID_RAW, "url": "not-a-url"}
        with _patch_fetch([raw]):
            counts = run_ingestion(db)
        assert counts["skipped_invalid"] == 1
        assert counts["saved"] == 0
        assert _count_articles(db) == 0

    def test_missing_published_at_is_skipped(self, db):
        raw = {**_VALID_RAW, "publishedAt": None, "url": "https://example.com/nodate"}
        with _patch_fetch([raw]):
            counts = run_ingestion(db)
        assert counts["skipped_invalid"] == 1
        assert counts["saved"] == 0
        assert _count_articles(db) == 0

    def test_invalid_published_at_is_skipped(self, db):
        raw = {**_VALID_RAW, "publishedAt": "not-a-date", "url": "https://example.com/baddate"}
        with _patch_fetch([raw]):
            counts = run_ingestion(db)
        assert counts["skipped_invalid"] == 1
        assert counts["saved"] == 0
        assert _count_articles(db) == 0

    def test_non_dict_items_are_skipped(self, db):
        with _patch_fetch(["just a string", 42, None]):
            counts = run_ingestion(db)
        assert counts["fetched"] == 3
        assert counts["skipped_invalid"] == 3
        assert counts["saved"] == 0
        assert _count_articles(db) == 0


class TestRunIngestionPublishedAtParsing:
    def test_utc_z_suffix_is_accepted(self, db):
        raw = {**_VALID_RAW, "publishedAt": "2024-06-01T12:00:00Z"}
        with _patch_fetch([raw]):
            run_ingestion(db)
        a = db.execute(select(Article)).scalars().one()
        assert _as_utc(a.published_at) == datetime(2024, 6, 1, 12, 0, 0, tzinfo=timezone.utc)

    def test_positive_offset_is_normalized_to_utc(self, db):
        # 15:00 +03:00 → subtract 3h → 12:00 UTC
        raw = {**_VALID_RAW, "publishedAt": "2024-06-01T15:00:00+03:00"}
        with _patch_fetch([raw]):
            run_ingestion(db)
        a = db.execute(select(Article)).scalars().one()
        assert _as_utc(a.published_at) == datetime(2024, 6, 1, 12, 0, 0, tzinfo=timezone.utc)

    def test_naive_datetime_is_treated_as_utc(self, db):
        raw = {**_VALID_RAW, "publishedAt": "2024-06-01T12:00:00"}
        with _patch_fetch([raw]):
            run_ingestion(db)
        a = db.execute(select(Article)).scalars().one()
        assert _as_utc(a.published_at) == datetime(2024, 6, 1, 12, 0, 0, tzinfo=timezone.utc)


class TestRunIngestionDuplicates:
    def test_duplicate_url_counted_as_skipped_duplicate(self, db):
        with _patch_fetch([_VALID_RAW, _VALID_RAW]):
            counts = run_ingestion(db)
        assert counts["fetched"] == 2
        assert counts["saved"] == 1
        assert counts["skipped_duplicates"] == 1
        assert _count_articles(db) == 1


class TestRunIngestionMixedBatch:
    def test_mixed_batch_counts_and_db_state(self, db):
        """One valid, one invalid (missing title), one duplicate — exactly one row saved."""
        valid_a = {**_VALID_RAW, "url": "https://example.com/a"}
        invalid = {**_VALID_RAW, "title": None, "url": "https://example.com/invalid"}
        duplicate_a = {**_VALID_RAW, "url": "https://example.com/a", "title": "Drone dupe title"}
        with _patch_fetch([valid_a, invalid, duplicate_a]):
            counts = run_ingestion(db)
        assert counts["fetched"] == 3
        assert counts["saved"] == 1
        assert counts["skipped_invalid"] == 1
        assert counts["skipped_duplicates"] == 1
        assert _count_articles(db) == 1


class TestRunIngestionRelevanceFilter:
    def test_drone_term_in_title_is_saved(self, db):
        raw = {**_IRRELEVANT_RAW, "title": "Military drone strike reported near border"}
        with _patch_fetch([raw]):
            counts = run_ingestion(db)
        assert counts["saved"] == 1
        assert counts["skipped_invalid"] == 0

    def test_uav_in_description_is_saved(self, db):
        raw = {
            **_IRRELEVANT_RAW,
            "title": "Security alert at airfield",
            "description": "A UAV was detected flying at low altitude over the restricted zone.",
        }
        with _patch_fetch([raw]):
            counts = run_ingestion(db)
        assert counts["saved"] == 1
        assert counts["skipped_invalid"] == 0

    def test_plural_uavs_in_description_is_saved(self, db):
        raw = {
            **_IRRELEVANT_RAW,
            "title": "Airspace restriction update",
            "description": "Multiple UAVs were detected in the restricted airspace.",
        }
        with _patch_fetch([raw]):
            counts = run_ingestion(db)
        assert counts["saved"] == 1
        assert counts["skipped_invalid"] == 0

    def test_quadcopter_in_content_is_saved(self, db):
        raw = {
            **_IRRELEVANT_RAW,
            "title": "Technology roundup",
            "description": None,
            "content": "The latest quadcopter models offer improved battery life.",
        }
        with _patch_fetch([raw]):
            counts = run_ingestion(db)
        assert counts["saved"] == 1
        assert counts["skipped_invalid"] == 0

    def test_phrase_term_in_content_is_saved(self, db):
        raw = {
            **_IRRELEVANT_RAW,
            "title": "Aviation weekly",
            "description": None,
            "content": "Regulations on unmanned aerial vehicle usage were updated today.",
        }
        with _patch_fetch([raw]):
            counts = run_ingestion(db)
        assert counts["saved"] == 1
        assert counts["skipped_invalid"] == 0

    def test_irrelevant_article_is_counted_as_skipped_invalid(self, db):
        with _patch_fetch([_IRRELEVANT_RAW]):
            counts = run_ingestion(db)
        assert counts["saved"] == 0
        assert counts["skipped_invalid"] == 1

    def test_irrelevant_article_is_not_persisted(self, db):
        with _patch_fetch([_IRRELEVANT_RAW]):
            run_ingestion(db)
        assert _count_articles(db) == 0

    def test_source_name_alone_does_not_satisfy_relevance(self, db):
        """Drone term in source name must not bypass the title/description/content check."""
        raw = {**_IRRELEVANT_RAW, "source": {"name": "DroneWatch"}}
        with _patch_fetch([raw]):
            counts = run_ingestion(db)
        assert counts["saved"] == 0
        assert counts["skipped_invalid"] == 1
        assert _count_articles(db) == 0

    def test_drone_term_embedded_in_larger_word_is_not_matched(self, db):
        """Word-boundary matching must prevent 'drone' inside 'superdroneology' from matching."""
        raw = {
            **_IRRELEVANT_RAW,
            "title": "The superdroneology conference report",
            "description": "notuavrelated news from this week.",
            "content": "Nothing aerial here.",
        }
        with _patch_fetch([raw]):
            counts = run_ingestion(db)
        assert counts["saved"] == 0
        assert counts["skipped_invalid"] == 1
        assert _count_articles(db) == 0

    def test_mixed_batch_with_irrelevant_article(self, db):
        """One valid drone article, one irrelevant, one drone duplicate — one row saved."""
        drone_a = {**_VALID_RAW, "url": "https://example.com/drone-a"}
        irrelevant = {**_IRRELEVANT_RAW}
        drone_a_dup = {**_VALID_RAW, "url": "https://example.com/drone-a", "title": "Drone dupe"}
        with _patch_fetch([drone_a, irrelevant, drone_a_dup]):
            counts = run_ingestion(db)
        assert counts["fetched"] == 3
        assert counts["saved"] == 1
        assert counts["skipped_invalid"] == 1
        assert counts["skipped_duplicates"] == 1
        assert _count_articles(db) == 1


class TestRunIngestionExceptionPropagation:
    def test_exception_from_fetch_articles_propagates(self, db):
        with patch(_PATCH_TARGET, side_effect=RuntimeError("network failure")):
            with pytest.raises(RuntimeError, match="network failure"):
                run_ingestion(db)


class TestRunIngestionNoRealHttpCalls:
    def test_fetch_articles_is_patched_not_called_for_real(self, db):
        with _patch_fetch([]) as mock_fetch:
            run_ingestion(db)
        mock_fetch.assert_called_once()
