import asyncio
import calendar
from datetime import datetime, timezone

import feedparser
import httpx
from selectolax.parser import HTMLParser

from app.models import Source
from app.sources.base import USER_AGENT, RawItem, SourceError, SourcePlugin


def _strip_html(html: str) -> str:
    if not html:
        return ""
    return HTMLParser(html).text(separator=" ", strip=True)


def _entry_datetime(entry) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    return datetime.fromtimestamp(calendar.timegm(parsed), tz=timezone.utc)


def parse_feed(content: bytes | str) -> list[RawItem]:
    """Parse RSS/Atom bytes into RawItems, oldest first."""
    feed = feedparser.parse(content)
    if feed.bozo and not feed.entries:
        raise SourceError(f"not a valid RSS/Atom feed: {feed.bozo_exception}")

    items: list[RawItem] = []
    for entry in feed.entries:
        external_id = entry.get("id") or entry.get("link")
        if not external_id:
            continue
        title = _strip_html(entry.get("title", ""))
        summary = _strip_html(entry.get("summary", ""))
        # Avoid "Title. Title..." when the summary just repeats the title
        text = title if summary.startswith(title[:80]) else f"{title}\n\n{summary}"
        text = text.strip()
        if not text:
            continue
        items.append(
            RawItem(
                external_id=str(external_id)[:500],
                original_text=text,
                url=entry.get("link"),
                author=entry.get("author"),
                published_at=_entry_datetime(entry),
            )
        )
    # feedparser lists newest first; return newest last for insert order
    items.reverse()
    return items


class RssSource(SourcePlugin):
    type = "rss"

    async def fetch_new(self, source: Source) -> list[RawItem]:
        async with httpx.AsyncClient(
            timeout=30, follow_redirects=True, headers={"User-Agent": USER_AGENT}
        ) as client:
            try:
                resp = await client.get(source.identifier)
                resp.raise_for_status()
            except httpx.HTTPError as exc:
                raise SourceError(f"failed to fetch feed: {exc}") from exc

        return await asyncio.to_thread(parse_feed, resp.content)
