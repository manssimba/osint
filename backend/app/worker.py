"""Background worker: polls sources on schedule and translates via Ollama.

Run as: python -m app.worker
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update

from app.config import get_settings
from app.db import SessionLocal
from app.enrich.translate import TranslationError, translate_to_english
from app.ingest import poll_source
from app.models import Item, Source

log = logging.getLogger("worker")


async def poll_due_sources() -> None:
    async with SessionLocal() as session:
        now = datetime.now(timezone.utc)
        sources = (
            (await session.execute(select(Source).where(Source.enabled.is_(True))))
            .scalars()
            .all()
        )
        due = [
            s
            for s in sources
            if s.last_polled_at is None
            or s.last_polled_at + timedelta(seconds=s.poll_interval_seconds) <= now
        ]
        for i, source in enumerate(due):
            if i:
                await asyncio.sleep(1)  # be polite between outbound fetches
            inserted, error = await poll_source(session, source)
            await session.commit()
            if error:
                log.warning("source %s (%s): %s", source.id, source.name, error)
            elif inserted:
                log.info("source %s (%s): %d new items", source.id, source.name, inserted)


async def poll_loop() -> None:
    tick = get_settings().poll_tick_seconds
    while True:
        try:
            await poll_due_sources()
        except Exception:  # noqa: BLE001
            log.exception("poll loop iteration failed")
        await asyncio.sleep(tick)


async def translate_batch() -> int:
    """Translate one batch of pending items, newest first. Returns batch size."""
    settings = get_settings()
    async with SessionLocal() as session:
        items = (
            (
                await session.execute(
                    select(Item)
                    .where(
                        Item.translation_status == "pending",
                        Item.translation_attempts < settings.translate_max_attempts,
                    )
                    .order_by(Item.id.desc())
                    .limit(settings.translate_batch_size)
                )
            )
            .scalars()
            .all()
        )
        if not items:
            return 0
        for item in items:
            item.translation_status = "processing"
        await session.commit()

        for item in items:
            try:
                item.translated_text = await translate_to_english(
                    item.original_text, item.original_lang
                )
                item.translation_status = "done"
                item.translation_error = None
            except TranslationError as exc:
                item.translation_attempts += 1
                item.translation_error = str(exc)[:2000]
                item.translation_status = (
                    "pending"
                    if item.translation_attempts < settings.translate_max_attempts
                    else "failed"
                )
                log.warning("translation failed for item %s: %s", item.id, exc)
            await session.commit()
        return len(items)


async def translate_loop() -> None:
    settings = get_settings()
    while True:
        if not settings.ollama_enabled:
            await asyncio.sleep(30)
            continue
        try:
            processed = await translate_batch()
        except Exception:  # noqa: BLE001
            log.exception("translate loop iteration failed")
            processed = 0
            await asyncio.sleep(10)
        await asyncio.sleep(0.5 if processed else 5)


async def reset_stuck_translations() -> None:
    """Items left 'processing' by a previous worker crash go back to pending."""
    async with SessionLocal() as session:
        await session.execute(
            update(Item)
            .where(Item.translation_status == "processing")
            .values(translation_status="pending")
        )
        await session.commit()


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    settings = get_settings()
    log.info(
        "worker starting (ollama: %s, telegram_mtproto: %s)",
        "enabled" if settings.ollama_enabled else "disabled",
        "enabled" if settings.telegram_enabled else "disabled",
    )
    await reset_stuck_translations()
    await asyncio.gather(poll_loop(), translate_loop())


if __name__ == "__main__":
    asyncio.run(main())
