from uuid import UUID
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from common.core.database import get_async_db_session
from common.models.task import TaskStatus, TaskPriority
from common.schemas.task import TaskCreate, TaskResponse, PaginatedResponse
from common.services.task_service import TaskService
from common.core.rabbitmq import rabbitmq


router = APIRouter(prefix='/tasks', tags=['Tasks'])


@router.get(
    '/',
    response_model=PaginatedResponse,
    status_code=status.HTTP_200_OK,
    summary='Получить список задач',
    description=(
        'Возвращает список задач с пагинацией и возможностью фильтрации по статусу и приоритету. '
        'В ответе присутствуют ссылки на предыдущую и следующую страницу.'
    ),
    response_description='Список задач с информацией о пагинации',
)
async def get_tasks(
        request: Request,
        skip: int = Query(0, ge=0, description='Количество пропускаемых записей (смещение)'),
        limit: int = Query(100, ge=1, le=1000, description='Количество записей на странице'),
        task_status: Optional[TaskStatus] = Query(None, description='Фильтр по статусу задачи'),
        priority: Optional[TaskPriority] = Query(None, description='Фильтр по приоритету задачи'),
        db: AsyncSession = Depends(get_async_db_session)
):
    """
    Возвращает задачи с поддержкой пагинации и фильтрации.

    - **skip** — пропуск записей (для пагинации)
    - **limit** — количество задач для выборки
    - **task_status** — фильтр по статусу (`NEW`, `IN_PROGRESS`, `COMPLETED`, `FAILED`, `CANCELLED`)
    - **priority** — фильтр по приоритету (`LOW`, `MEDIUM`, `HIGH`)
    """
    service = TaskService(db)

    tasks = await service.get_tasks(skip, limit, task_status, priority)
    total_count = await service.get_tasks_count(task_status, priority)

    next_url = None
    prev_url = None

    if skip + limit < total_count:
        next_skip = skip + limit
        next_url = str(request.url.include_query_params(skip=next_skip, limit=limit))

    if skip > 0:
        prev_skip = max(0, skip - limit)
        prev_url = str(request.url.include_query_params(skip=prev_skip, limit=limit))

    return PaginatedResponse(
        tasks=tasks,
        total=total_count,
        skip=skip,
        limit=limit,
        next_url=next_url,
        prev_url=prev_url
    )

@router.get(
    '/{task_id}',
    response_model=TaskResponse,
    status_code=status.HTTP_200_OK,
    summary='Получить задачу по ID',
    description='Возвращает полную информацию о задаче по её идентификатору.',
    response_description='Детальная информация о задаче'
)
async def get_task(
        task_id: UUID,
        db: AsyncSession = Depends(get_async_db_session)
):
    """
    Получает детальную информацию о задаче по `task_id`.
    """
    service = TaskService(db)
    task = await service.get_task(task_id)
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Task not found'
        )
    return task


@router.get(
    '/{task_id}/status',
    status_code=status.HTTP_200_OK,
    summary='Получить статус задачи',
    description='Возвращает текущий статус задачи по её ID.',
    response_description='Текущий статус задачи'
)
async def get_task_status(
        task_id: UUID,
        db: AsyncSession = Depends(get_async_db_session)
):
    """
    Возвращает текущее состояние задачи.
    """
    service = TaskService(db)
    task = await service.get_task(task_id)
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Task not found'
        )
    return {'status': task.status.value}


@router.post(
    '/',
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary='Создать задачу',
    description=(
            'Создает новую задачу с заданным названием, описанием и приоритетом. '
            'После создания задача отправляется в очередь на асинхронную обработку и переводится в статус PENDING.'
        ),
    response_description='Информация о созданной задаче',
)
async def create_task(
    task_data: TaskCreate,
    db: AsyncSession = Depends(get_async_db_session)
):
    """
    Создает задачу в статусе NEW, публикует в очередь и переводит в PENDING.

    - **title**: название задачи
    - **description**: подробное описание (необязательно)
    - **priority**: приоритет задачи (LOW, MEDIUM, HIGH)
    """
    service = TaskService(db)
    task = await service.create_task(task_data)
    priority_map = {TaskPriority.LOW: 1, TaskPriority.MEDIUM: 2, TaskPriority.HIGH: 3}
    prio_value = priority_map.get(task.priority, 2)
    await rabbitmq.publish_task(str(task.id), priority=prio_value)
    await service.update_task_status(task.id, TaskStatus.PENDING)
    return task


@router.delete(
    '/{task_id}',
    status_code=status.HTTP_204_NO_CONTENT,
    summary='Отменить задачу',
    description=(
        'Отменяет задачу, если она ещё не завершена.  \n\n'
        'Допустимо отменять только задачи в статусах **NEW**, **PENDING** или **IN_PROGRESS**.'
    ),
)
async def cancel_task(
    task_id: UUID,
    db: AsyncSession = Depends(get_async_db_session)
):
    """
    Позволяет отменить задачу, если она ещё не завершена.
    """
    service = TaskService(db)
    task = await service.get_task(task_id)
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Task not found'
        )
    if task.status not in {TaskStatus.NEW, TaskStatus.PENDING, TaskStatus.IN_PROGRESS}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f'Cannot cancel task in {task.status.value} status'
        )
    await service.cancel_task(task_id)
