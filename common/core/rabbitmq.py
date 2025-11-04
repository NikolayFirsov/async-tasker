import aio_pika, asyncio

from common.core.config import settings
from common.core.logger import setup_logger


logger = setup_logger(__name__)


class RabbitMQ:
    """Обёртка для подключения и работы с RabbitMQ."""
    def __init__(self):
        self.connection = None
        self.channel = None

    async def connect(self):
        """Подключается к RabbitMQ и инициализирует очередь с retry."""
        max_retries = settings.MAX_RETRIES
        for attempt in range(1, max_retries + 1):
            try:
                self.connection = await aio_pika.connect_robust(settings.RABBITMQ_URL)
                self.channel = await self.connection.channel()
                await self.channel.declare_queue(
                    settings.TASK_QUEUE,
                    durable=True,
                    arguments={"x-max-priority": 3}
                )
                logger.info('Успешно подключено к RabbitMQ')
                return self
            except Exception as e:
                delay = settings.BASE_DELAY * 2 ** (attempt - 1)
                logger.warning(f'Ошибка подключения к RabbitMQ: {e}. Попытка {attempt}/{max_retries}. Задержка {delay}s')
                await asyncio.sleep(delay)
        logger.error(f'Не удалось подключиться к RabbitMQ после {max_retries} попыток')
        raise ConnectionError(f'Не удалось подключиться к RabbitMQ после {max_retries} попыток')

    async def close(self):
        """Закрывает соединение с RabbitMQ."""
        if self.connection:
            try:
                await self.connection.close()
                logger.info('Соединение с RabbitMQ закрыто')
            except Exception as e:
                logger.error(f'Ошибка при закрытии соединения с RabbitMQ: {e}')

    async def publish_task(self, task_id: str, priority: int = 0):
        """Публикует задачу в очередь RabbitMQ."""
        if not self.channel:
            await self.connect()
        try:
            message = aio_pika.Message(
                body=task_id.encode(),
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                priority=priority
            )
            await self.channel.default_exchange.publish(
                message,
                routing_key=settings.TASK_QUEUE
            )
            logger.info(f'Задача {task_id} опубликована с приоритетом {priority}')
        except Exception as e:
            logger.error(f'Ошибка при публикации задачи {task_id}: {e}')
            raise


rabbitmq = RabbitMQ()
