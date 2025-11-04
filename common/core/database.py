from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from common.core.config import settings


engine = create_async_engine(settings.DATABASE_URL)

async_session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_async_db_session() -> AsyncSession:
    """Асинхронная сессия БД (через dependency injection FastAPI)."""
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()
