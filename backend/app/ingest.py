import logging
from datetime import datetime, timezone

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.enrich.language import detect_language, initial_translation_status
from app.models import Item, Source
from app.sources import RawItem, SourceError, get_plugins

log = logging.getLogger(__name__)


async def insert_items(
    session: AsyncSession, source: Source, raw_items: list[RawItem]
) -> int:
    """Insert fetched items, deduplicating on (source_id, external_id)."""
    if not raw_items:
        return 0
    rows = []
    for raw in raw_items:
        lang = detect_language(raw.original_text)
        rows.append(
            {
                "source_id": source.id,
                "external_id": raw.external_id[:500],
                "url": raw.url[:1000] if raw.url else None,
                "author": raw.author[:300] if raw.author else None,
                "published_at": raw.published_at,
                "original_text": raw.original_text,
                "original_lang": lang,
                "translation_status": initial_translation_status(lang),
                "translation_attempts": 0,
                "media": raw.media,
            }
        )
    stmt = (
        pg_insert(Item)
        .values(rows)
        .on_conflict_do_nothing(index_elements=["source_id", "external_id"])
        .returning(Item.id)
    )
    result = await session.execute(stmt)
    return len(result.scalars().all())


async def poll_source(session: AsyncSession, source: Source) -> tuple[int, str | None]:
    """Poll one source and insert new items. Returns (inserted_count, error).

    Errors are recorded on the source row rather than raised, so one broken
    source never takes down the poll loop.
    """
    now = datetime.now(timezone.utc)
    source.last_polled_at = now
    plugin = get_plugins().get(source.type)
    if plugin is None:
        error = (
            f"source type '{source.type}' is not active"
            + (" (set TELEGRAM_API_ID/TELEGRAM_API_HASH to enable it)"
               if source.type == "telegram_mtproto" else "")
        )
        source.last_error, source.last_error_at = error, now
        return 0, error

    try:
        raw_items = await plugin.fetch_new(source)
    except SourceError as exc:
        source.last_error, source.last_error_at = str(exc), now
        return 0, str(exc)
    except Exception as exc:  # noqa: BLE001 - keep the poll loop alive
        log.exception("unexpected error polling source %s", source.id)
        error = f"unexpected error: {exc}"
        source.last_error, source.last_error_at = error, now
        return 0, error

    inserted = await insert_items(session, source, raw_items)
    source.last_error = None
    source.last_error_at = None
    return inserted, None
