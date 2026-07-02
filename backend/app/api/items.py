from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Item, Source
from app.schemas import ItemOut, ItemPage

router = APIRouter()


@router.get("", response_model=ItemPage)
async def list_items(
    conflict_id: int | None = None,
    source_id: int | None = None,
    source_type: str | None = None,
    lang: str | None = None,
    translation_status: str | None = None,
    q: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    cursor: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
):
    order_key = func.coalesce(Item.published_at, Item.fetched_at)
    stmt = (
        select(Item, Source)
        .join(Source, Item.source_id == Source.id)
        .order_by(order_key.desc(), Item.id.desc())
        .offset(cursor)
        .limit(limit)
    )
    if conflict_id is not None:
        stmt = stmt.where(Source.conflict_id == conflict_id)
    if source_id is not None:
        stmt = stmt.where(Item.source_id == source_id)
    if source_type is not None:
        stmt = stmt.where(Source.type == source_type)
    if lang is not None:
        stmt = stmt.where(Item.original_lang == lang)
    if translation_status is not None:
        stmt = stmt.where(Item.translation_status == translation_status)
    if since is not None:
        stmt = stmt.where(order_key >= since)
    if until is not None:
        stmt = stmt.where(order_key <= until)
    if q:
        stmt = stmt.where(
            Item.search_vector.op("@@")(func.websearch_to_tsquery("simple", q))
        )

    rows = (await session.execute(stmt)).all()
    items = [
        ItemOut(
            id=item.id,
            source_id=item.source_id,
            source_name=source.name,
            source_type=source.type,
            conflict_id=source.conflict_id,
            external_id=item.external_id,
            url=item.url,
            author=item.author,
            published_at=item.published_at,
            fetched_at=item.fetched_at,
            original_text=item.original_text,
            original_lang=item.original_lang,
            translated_text=item.translated_text,
            translation_status=item.translation_status,
            media=item.media,
        )
        for item, source in rows
    ]
    return ItemPage(
        items=items, next_cursor=cursor + limit if len(items) == limit else None
    )


@router.post("/{item_id}/retranslate")
async def retranslate_item(item_id: int, session: AsyncSession = Depends(get_session)):
    """Re-queue an item for translation (e.g. after fixing the Ollama config)."""
    item = await session.get(Item, item_id)
    if item is None:
        raise HTTPException(404, "item not found")
    item.translation_status = "pending"
    item.translation_attempts = 0
    item.translation_error = None
    await session.commit()
    return {"status": "queued"}
