"""First-run seed: the Russia–Ukraine conflict plus a starter source set.

Runs on API startup only when the conflicts table is empty, so it never
overwrites user changes (including deletions of seeded sources).
"""
import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Conflict, Source

log = logging.getLogger(__name__)

STARTER_SOURCES = [
    # (type, identifier, name, enabled)
    ("rss", "https://meduza.io/rss/en/all", "Meduza (English)", True),
    ("rss", "https://feeds.bbci.co.uk/news/world/rss.xml", "BBC World News", False),
    ("telegram_web", "DeepStateUA", "DeepState UA (Ukrainian)", True),
    ("telegram_web", "wartranslated", "WarTranslated (Dmitri)", True),
    ("telegram_web", "astrapress", "ASTRA (Russian)", True),
]


async def seed_if_empty(session: AsyncSession) -> None:
    count = (await session.execute(select(func.count(Conflict.id)))).scalar_one()
    if count:
        return
    conflict = Conflict(
        slug="ukraine-russia",
        name="Russia–Ukraine War",
        description="Full-scale Russian invasion of Ukraine, ongoing since February 2022.",
    )
    session.add(conflict)
    await session.flush()
    for type_, identifier, name, enabled in STARTER_SOURCES:
        session.add(
            Source(
                conflict_id=conflict.id,
                type=type_,
                identifier=identifier,
                name=name,
                enabled=enabled,
            )
        )
    await session.commit()
    log.info("seeded default conflict and %d starter sources", len(STARTER_SOURCES))
