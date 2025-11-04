import asyncio, uuid
from aio_pika import connect_robust, IncomingMessage

from common.core.config import settings
from common.core.database import async_session_maker
from common.core.logger import setup_logger
from common.services.task_service import TaskService
from common.models.task import TaskStatus


logger = setup_logger(__name__)


async def handle_message(message: IncomingMessage, semaphore: asyncio.Semaphore):
    """Обрабатывает сообщение из очереди: выполняет задачу, обновляет статус, логирует результат."""
    async def process():
        try:
            task_id = uuid.UUID(message.body.decode())
            logger.info(f'Получено сообщение с task_id={task_id}')
            async with async_session_maker() as session:
                service = TaskService(session)
                task = await service.get_task(task_id)

                if not task:
                    logger.warning(f'Задача {task_id} не найдена в БД.')
                    return

                if task.status == TaskStatus.CANCELLED:
                    logger.info(f'Задача {task_id} была отменена до начала выполнения.')
                    return

                await service.update_task_status(task_id, TaskStatus.IN_PROGRESS)
                logger.info(f'Задача {task_id} запущена (приоритет={task.priority.name}).')

            # имитация бурной деятельности
            await asyncio.sleep(settings.SIMULATION_TIME)

            # новая сессия, что бы подтянуть изменение статуса (если было)
            async with async_session_maker() as session:
                service = TaskService(session)
                task = await service.get_task(task_id)
                if task.status == TaskStatus.CANCELLED:
                    logger.info(f'Задача {task_id} была отменена во время выполнения.')
                    return

                await service.update_task_status(task_id, TaskStatus.COMPLETED, result='Task completed successfully')
                logger.info(f'Задача {task_id} успешно завершена.')
        except Exception as e:
            logger.error(f'Ошибка при обработке задачи: {e}')
            task_id = None
            try:
                task_id = uuid.UUID(message.body.decode())
                async with async_session_maker() as session:
                    service = TaskService(session)
                    await service.update_task_status(task_id, TaskStatus.FAILED, error_info=str(e))
            except Exception as inner_e:
                logger.error(f'Ошибка при установке статуса FAILED для {task_id}: {inner_e}')
        finally:
            try:
                await message.ack()
                logger.debug(f'ACK отправлен для {task_id}')
            except Exception as e:
                logger.error(f'Не удалось отправить ACK для {task_id}: {e}')
            semaphore.release()

    asyncio.create_task(process())


async def connect_with_retry(url):
    """Подключение к RabbitMQ с retry и экспоненциальной задержкой"""
    max_retries = settings.MAX_RETRIES
    for attempt in range(1, max_retries + 1):
        try:
            connection = await connect_robust(url)
            return connection
        except Exception as e:
            delay = settings.BASE_DELAY * 2 ** (attempt - 1)
            logger.warning(f'Ошибка подключения к RabbitMQ: {e}. Попытка {attempt}/{max_retries}, задержка {delay}s')
            await asyncio.sleep(delay)
    raise ConnectionError(f'Не удалось подключиться к RabbitMQ после {max_retries} попыток')


async def main():
    try:
        connection = await connect_with_retry(settings.RABBITMQ_URL)
        if connection:
            logger.info('Выполнено подключение к RabbitMQ')
        channel = await connection.channel()
        await channel.declare_queue(settings.TASK_QUEUE, durable=True, arguments={'x-max-priority': 3})
        await channel.set_qos(prefetch_count=settings.MAX_WORKERS)
        queue = await channel.get_queue(settings.TASK_QUEUE)

        semaphore = asyncio.Semaphore(settings.MAX_WORKERS)
        try:
            async with queue.iterator() as queue_iter:
                async for message in queue_iter:
                    await semaphore.acquire()
                    asyncio.create_task(handle_message(message, semaphore))
        except asyncio.CancelledError:
            logger.info('Итерация по очереди была отменена.')
        except Exception as e:
            logger.error(f'Ошибка при обработке очереди: {e}')
    except ConnectionError as e:
        logger.error(f'Worker завершил работу из-за ошибки подключения: {e}')
    except Exception as e:
        logger.error(f'Неожиданная ошибка в воркере: {e}')

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info('Воркер остановлен вручную')
    except Exception as e:
        logger.error(f'Неожиданная ошибка в воркере: {e}')
