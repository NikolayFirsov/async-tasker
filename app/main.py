from fastapi import FastAPI
from contextlib import asynccontextmanager

from app.api.router import api_router
from common.core.logger import setup_logger
from common.core.rabbitmq import rabbitmq


logger = setup_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info('Starting Task Manager API')
    await rabbitmq.connect()
    yield
    await rabbitmq.close()
    logger.info('Task Manager API stopped')


app = FastAPI(
    title='Task Manager API',
    description='Асинхронный сервис управления задачами',
    version='0.0.1',
    lifespan=lifespan
)


app.include_router(api_router)


@app.get('/health')
async def health_check():
    """Простая точка для проверки статуса API."""
    return {'status': 'ok'}


# для локального запуска
if __name__ == '__main__':
    import uvicorn

    uvicorn.run(app, host='127.0.0.1', port=8000)
