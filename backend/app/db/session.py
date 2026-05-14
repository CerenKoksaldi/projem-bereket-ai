from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import BigInteger, Integer
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings

# Portable auto-increment PK: BigInteger on PostgreSQL, plain Integer on SQLite.
# SQLite's ROWID-based autoincrement only kicks in when the column affinity is
# INTEGER, not BIGINT; BigInteger.with_variant keeps PG behaviour unchanged.
BigIntPK = BigInteger().with_variant(Integer(), "sqlite")


class Base(DeclarativeBase):
    pass


_db_url = get_settings().database_url
_engine_kwargs: dict = {"echo": False}
if _db_url.startswith("sqlite"):
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    _engine_kwargs["pool_pre_ping"] = True

_engine = create_async_engine(_db_url, **_engine_kwargs)

_session_factory = async_sessionmaker(_engine, expire_on_commit=False, class_=AsyncSession)


def get_engine():
    return _engine


async def get_db() -> AsyncIterator[AsyncSession]:
    async with _session_factory() as session:
        yield session


DbSession = Annotated[AsyncSession, Depends(get_db)]
