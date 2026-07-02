from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import conflicts, items, sources, stats
from app.config import get_settings
from app.db import SessionLocal
from app.seed import seed_if_empty


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with SessionLocal() as session:
        await seed_if_empty(session)
    yield


app = FastAPI(title="OSINT Conflict Aggregator", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(conflicts.router, prefix="/api/conflicts", tags=["conflicts"])
app.include_router(sources.router, prefix="/api/sources", tags=["sources"])
app.include_router(items.router, prefix="/api/items", tags=["items"])
app.include_router(stats.router, prefix="/api/stats", tags=["stats"])


@app.get("/api/health")
async def health() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "ollama_configured": settings.ollama_enabled,
        "telegram_mtproto_available": settings.telegram_enabled,
    }
