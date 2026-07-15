"""Async SQLAlchemy engine/session setup.

SQLite (aiosqlite) is the zero-setup local default; docker-compose points
DATABASE_URL at PostgreSQL (asyncpg). Tables are created on startup - for a
single-user decision-support tool this beats carrying migrations, and the
schema can move to Alembic later without code changes.
"""
from __future__ import annotations

import os
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class Database:
    def __init__(self, url: str) -> None:
        if url.startswith("sqlite"):
            # Make sure the parent directory for the SQLite file exists.
            path = url.split("///", 1)[-1]
            directory = os.path.dirname(path)
            if directory:
                os.makedirs(directory, exist_ok=True)
        self.engine = create_async_engine(url, echo=False)
        self.session_factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def create_all(self) -> None:
        from app.db import models  # noqa: F401  (register mappings)

        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def dispose(self) -> None:
        await self.engine.dispose()

    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self.session_factory() as session:
            yield session
