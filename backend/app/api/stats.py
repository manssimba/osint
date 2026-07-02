from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Item, Source
from app.schemas import StatsOut

router = APIRouter()


@router.get("", response_model=StatsOut)
async def get_stats(session: AsyncSession = Depends(get_session)):
    day_ago = datetime.now(timezone.utc) - timedelta(hours=24)

    total_items = (await session.execute(select(func.count(Item.id)))).scalar_one()
    items_last_24h = (
        await session.execute(select(func.count(Item.id)).where(Item.fetched_at >= day_ago))
    ).scalar_one()
    active_sources = (
        await session.execute(
            select(func.count(Source.id)).where(Source.enabled.is_(True))
        )
    ).scalar_one()
    pending = (
        await session.execute(
            select(func.count(Item.id)).where(
                Item.translation_status.in_(("pending", "processing"))
            )
        )
    ).scalar_one()
    failed = (
        await session.execute(
            select(func.count(Item.id)).where(Item.translation_status == "failed")
        )
    ).scalar_one()

    by_source_rows = (
        await session.execute(
            select(Source.id, Source.name, Source.type, func.count(Item.id))
            .outerjoin(Item, Item.source_id == Source.id)
            .group_by(Source.id)
            .order_by(func.count(Item.id).desc())
            .limit(20)
        )
    ).all()

    return StatsOut(
        total_items=total_items,
        items_last_24h=items_last_24h,
        active_sources=active_sources,
        pending_translations=pending,
        failed_translations=failed,
        by_source=[
            {"id": sid, "name": name, "type": type_, "item_count": count}
            for sid, name, type_, count in by_source_rows
        ],
    )
