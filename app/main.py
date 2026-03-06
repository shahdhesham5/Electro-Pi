"""Multi-tenant Organization Manager – FastAPI application."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.api import auth, audit, items, organization
from app.database import Base, engine
from app.models import *  # noqa: F401, F403 – register models

from app.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_users_fts
            ON users USING GIN (to_tsvector('english', coalesce(full_name,'') || ' ' || coalesce(email,'')))
        """))
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(organization.router)
app.include_router(items.router)
app.include_router(audit.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
