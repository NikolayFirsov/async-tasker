import pytest, pytest_asyncio
from httpx import AsyncClient
from unittest.mock import AsyncMock
from sqlalchemy.pool import StaticPool
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.main import app
from common.models.task import Base
from common.core.database import get_async_db_session


@pytest_asyncio.fixture(scope='function')
async def test_db_session():
    """
    Создает тестовую сессию БД с SQLite в памяти.
    Автоматически создает и удаляет таблицы для каждого теста.
    """
    # движок для SQLite в памяти
    engine = create_async_engine(
        'sqlite+aiosqlite:///:memory:',
        connect_args={'check_same_thread': False},
        poolclass=StaticPool,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False
    )

    async with async_session() as session:
        yield session

    # после теста очищаем БД
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def test_client(test_db_session):
    """
    Создает тестового клиента FastAPI.
    Не запускает реальный сервер - работает напрямую с приложением.
    """
    async def override_get_db():
        return test_db_session

    app.dependency_overrides[get_async_db_session] = override_get_db

    async with AsyncClient(app=app, base_url='http://test') as client:
        yield client

    app.dependency_overrides.clear()


@pytest.fixture
def mock_rabbitmq(mocker):
    """
    Мокает RabbitMQ для тестов API.
    Заменяет глобальный объект rabbitmq на mock и сбрасывает состояние между тестами.
    """
    mock = mocker.patch('app.api.endpoints.tasks.rabbitmq')

    mock.publish_task = AsyncMock()
    mock.connect = AsyncMock()
    mock.close = AsyncMock()

    mock.publish_task.reset_mock()

    return mock
