from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Conflict
from app.schemas import ConflictCreate, ConflictOut

router = APIRouter()


@router.get("", response_model=list[ConflictOut])
async def list_conflicts(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(Conflict).order_by(Conflict.id))
    return result.scalars().all()


@router.post("", response_model=ConflictOut, status_code=201)
async def create_conflict(
    payload: ConflictCreate, session: AsyncSession = Depends(get_session)
):
    conflict = Conflict(**payload.model_dump())
    session.add(conflict)
    try:
        await session.commit()
    except IntegrityError:
        raise HTTPException(409, f"conflict with slug '{payload.slug}' already exists")
    await session.refresh(conflict)
    return conflict


@router.delete("/{conflict_id}", status_code=204)
async def delete_conflict(conflict_id: int, session: AsyncSession = Depends(get_session)):
    conflict = await session.get(Conflict, conflict_id)
    if conflict is None:
        raise HTTPException(404, "conflict not found")
    await session.delete(conflict)
    await session.commit()
