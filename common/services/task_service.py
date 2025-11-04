from uuid import UUID
from typing import Sequence
from datetime import datetime, timezone
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from common.models.task import Task, TaskStatus, TaskPriority


class TaskService:
    """Сервис для CRUD-операций над задачами."""
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_task(self, task_data) -> Task:
        """Создаёт новую задачу в БД."""
        task = Task(**task_data.model_dump())
        self.db.add(task)
        await self.db.commit()
        await self.db.refresh(task)
        return task

    async def get_task(self, task_id: UUID) -> Task | None:
        """Возвращает задачу по ID или None."""
        result = await self.db.execute(select(Task).where(Task.id == task_id))
        return result.scalar_one_or_none()

    async def get_tasks(
        self,
        skip: int = 0, limit: int = 100,
        status: TaskStatus = None,
        priority: TaskPriority = None
    ) -> Sequence[Task]:
        """Возвращает список задач с фильтрацией и пагинацией."""
        query = select(Task)
        if status:
            query = query.where(Task.status == status)
        if priority:
            query = query.where(Task.priority == priority)
        result = await self.db.execute(query.order_by(Task.created_at.desc()).offset(skip).limit(limit))
        return result.scalars().all()

    async def update_task_status(
        self,
        task_id: UUID,
        status: TaskStatus,
        result: str = None,
        error_info: str = None
    ) -> Task | None:
        """Обновляет статус задачи и сохраняет изменения."""
        task = await self.get_task(task_id)
        if not task:
            return None

        task.status = status
        now = datetime.now(timezone.utc)

        if status == TaskStatus.IN_PROGRESS and not task.started_at:
            task.started_at = now
        if status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
            task.completed_at = now

        if result is not None:
            task.result = result
        if error_info is not None:
            task.error_info = error_info

        await self.db.commit()
        await self.db.refresh(task)
        return task

    async def cancel_task(self, task_id: UUID) -> Task | None:
        """Отменяет задачу (если возможно)."""
        task = await self.get_task(task_id)
        if not task:
            return None
        if task.status in {TaskStatus.NEW, TaskStatus.PENDING, TaskStatus.IN_PROGRESS}:
            return await self.update_task_status(task_id, TaskStatus.CANCELLED)
        return None

    async def get_tasks_count(self, status: TaskStatus = None, priority: TaskPriority = None) -> int:
        """Возвращает общее количество задач (для пагинации)"""
        query = select(func.count(Task.id))

        if status is not None:
            query = query.where(Task.status == status)
        if priority is not None:
            query = query.where(Task.priority == priority)

        result = await self.db.execute(query)
        return result.scalar_one()
