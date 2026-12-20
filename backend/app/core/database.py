"""Configuration SQLAlchemy 2.0 asynchrone et gestion de session."""

from collections.abc import AsyncGenerator
from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Classe de base déclarative pour les modèles PostgreSQL."""


@lru_cache
def get_engine() -> AsyncEngine:
    """Construit et met en cache le moteur SQLAlchemy asynchrone."""
    settings = get_settings()
    return create_async_engine(
        settings.database_url,
        pool_pre_ping=True,
    )


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Construit et met en cache la fabrique de sessions asynchrones."""
    return async_sessionmaker(
        bind=get_engine(),
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


async def get_db() -> AsyncGenerator[AsyncSession]:
    """Dépendance FastAPI fournissant une session SQLAlchemy asynchrone."""
    session_factory = get_session_factory()
    async with session_factory() as session:
        yield session
