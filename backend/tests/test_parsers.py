from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.sources.base import SourceError
from app.sources.rss import parse_feed
from app.sources.telegram_web import parse_channel_page

FIXTURES = Path(__file__).parent / "fixtures"


class TestTelegramWebParser:
    def test_parses_real_channel_page(self):
        html = (FIXTURES / "tme_wartranslated.html").read_text()
        items = parse_channel_page(html, "wartranslated")

        assert len(items) >= 10
        for item in items:
            assert item.external_id.isdigit()
            assert item.url == f"https://t.me/wartranslated/{item.external_id}"
            assert item.original_text
            assert item.published_at is not None
            assert item.published_at.tzinfo is not None

    def test_oldest_first_ordering(self):
        html = (FIXTURES / "tme_wartranslated.html").read_text()
        items = parse_channel_page(html, "wartranslated")
        ids = [int(i.external_id) for i in items]
        assert ids == sorted(ids)

    def test_empty_page_yields_no_items(self):
        assert parse_channel_page("<html><body>Nothing here</body></html>", "x") == []

    def test_media_extraction(self):
        html = (FIXTURES / "tme_wartranslated.html").read_text()
        items = parse_channel_page(html, "wartranslated")
        media = [m for item in items for m in item.media]
        # This channel virtually always has photos/videos in its last 20 posts
        assert media
        assert all(m["type"] in ("photo", "video") for m in media)
        assert any(m.get("url", "").startswith("https://") for m in media)


class TestRssParser:
    def test_parses_sample_feed(self):
        content = (FIXTURES / "sample_feed.xml").read_bytes()
        items = parse_feed(content)

        assert len(items) == 2
        # oldest first
        assert items[0].external_id == "https://example.com/news/1"
        assert items[1].external_id == "https://example.com/news/2"

        newest = items[1]
        assert newest.url == "https://example.com/news/2"
        assert newest.published_at == datetime(2026, 7, 1, 10, 30, tzinfo=timezone.utc)
        assert "Strikes reported near Kharkiv" in newest.original_text
        # HTML stripped from description
        assert "<b>" not in newest.original_text
        assert "several explosions" in newest.original_text

    def test_summary_repeating_title_not_duplicated(self):
        content = (FIXTURES / "sample_feed.xml").read_bytes()
        items = parse_feed(content)
        oldest = items[0]
        assert oldest.original_text.count("Analysis: supply lines under pressure") == 1

    def test_invalid_feed_raises(self):
        with pytest.raises(SourceError):
            parse_feed(b"this is definitely not xml { }")
