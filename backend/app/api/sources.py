import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Conflict, Item, Source
from app.schemas import SourceCreate, SourceOut, SourceUpdate
from app.sources import get_plugins

router = APIRouter()

_TME_RE = re.compile(r"^(?:https?://)?t\.me/(?:s/)?([A-Za-z0-9_]+)/?$")


def normalize_identifier(type_: str, identifier: str) -> str:
    """Accept @handle / t.me links for telegram sources; bare URL for RSS."""
    identifier = identifier.strip()
    if type_ in ("telegram_web", "telegram_mtproto"):
        identifier = identifier.lstrip("@")
        match = _TME_RE.match(identifier)
        if match:
            identifier = match.group(1)
        if not re.fullmatch(r"[A-Za-z0-9_]{3,}", identifier):
            raise HTTPException(422, "invalid telegram channel handle")
    elif type_ == "rss":
        if not identifier.startswith(("http://", "https://")):
            raise HTTPException(422, "RSS identifier must be a feed URL")
    return identifier


def _source_out(source: Source, item_count: int) -> SourceOut:
    out = SourceOut.model_validate(source)
    out.item_count = item_count
    return out


@router.get("", response_model=list[SourceOut])
async def list_sources(
    conflict_id: int | None = None, session: AsyncSession = Depends(get_session)
):
    stmt = (
        select(Source, func.count(Item.id))
        .outerjoin(Item, Item.source_id == Source.id)
        .group_by(Source.id)
        .order_by(Source.id)
    )
    if conflict_id is not None:
        stmt = stmt.where(Source.conflict_id == conflict_id)
    result = await session.execute(stmt)
    return [_source_out(source, count) for source, count in result.all()]


@router.post("", response_model=SourceOut, status_code=201)
async def create_source(payload: SourceCreate, session: AsyncSession = Depends(get_session)):
    if payload.type not in get_plugins():
        raise HTTPException(
            400,
            "telegram_mtproto is not active: set TELEGRAM_API_ID and "
            "TELEGRAM_API_HASH (free at https://my.telegram.org), then run the "
            "one-time login (see README). The keyless telegram_web type works "
            "without credentials.",
        )
    if await session.get(Conflict, payload.conflict_id) is None:
        raise HTTPException(404, "conflict not found")

    identifier = normalize_identifier(payload.type, payload.identifier)
    source = Source(
        conflict_id=payload.conflict_id,
        type=payload.type,
        identifier=identifier,
        name=payload.name or identifier,
        enabled=payload.enabled,
        poll_interval_seconds=payload.poll_interval_seconds,
    )
    session.add(source)
    try:
        await session.commit()
    except IntegrityError:
        raise HTTPException(409, f"source {payload.type}:{identifier} already exists")
    await session.refresh(source)
    return _source_out(source, 0)


@router.patch("/{source_id}", response_model=SourceOut)
async def update_source(
    source_id: int, payload: SourceUpdate, session: AsyncSession = Depends(get_session)
):
    source = await session.get(Source, source_id)
    if source is None:
        raise HTTPException(404, "source not found")
    updates = payload.model_dump(exclude_unset=True)
    if "conflict_id" in updates and await session.get(Conflict, updates["conflict_id"]) is None:
        raise HTTPException(404, "conflict not found")
    for key, value in updates.items():
        setattr(source, key, value)
    await session.commit()
    count = (
        await session.execute(
            select(func.count(Item.id)).where(Item.source_id == source.id)
        )
    ).scalar_one()
    return _source_out(source, count)


@router.delete("/{source_id}", status_code=204)
async def delete_source(source_id: int, session: AsyncSession = Depends(get_session)):
    source = await session.get(Source, source_id)
    if source is None:
        raise HTTPException(404, "source not found")
    await session.delete(source)
    await session.commit()


@router.post("/{source_id}/poll")
async def poll_source_now(source_id: int, session: AsyncSession = Depends(get_session)):
    """Mark a source due for immediate polling (picked up on the next worker tick)."""
    source = await session.get(Source, source_id)
    if source is None:
        raise HTTPException(404, "source not found")
    source.last_polled_at = None
    await session.commit()
    return {"status": "scheduled", "detail": "source will be polled within ~15 seconds"}
