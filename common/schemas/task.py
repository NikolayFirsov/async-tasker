import uuid
from datetime import datetime
from typing import Optional, Sequence
from pydantic import BaseModel, Field, ConfigDict

from common.models.task import TaskPriority, TaskStatus


class TaskBase(BaseModel):
    """Базовая модель задачи. Содержит общие поля."""
    title: str = Field(..., description='Название задачи', examples=['Some title'])
    description: Optional[str] = Field(None, description='Подробное описание задачи', examples=['Some description'])
    priority: TaskPriority = Field(TaskPriority.MEDIUM, description='Приоритет задачи')


class TaskCreate(TaskBase):
    """Схема запроса для создания новой задачи."""
    pass


class TaskResponse(TaskBase):
    """Ответ API с полной информацией о задаче."""
    id: uuid.UUID = Field(..., description='UUID задачи', examples=['a0eebc99-9c0b-4ef8-b2d9-c0f5e3a1f0c5'])
    status: TaskStatus = Field(..., description='Текущий статус задачи', examples=[TaskStatus.COMPLETED.value])
    created_at: datetime = Field(..., description='Дата и время создания задачи')
    started_at: Optional[datetime] = Field(None, description='Дата и время начала выполнения')
    completed_at: Optional[datetime] = Field(None, description='Дата и время завершения')
    result: Optional[str] = Field(None, description='Результат выполнения задачи', examples=['Some result'])
    error_info: Optional[str] = Field(None, description='Информация об ошибке (если есть)', examples=['Some error'])

    model_config = ConfigDict(from_attributes=True)


class PaginatedResponse(BaseModel):
    """Пагинированный ответ API со списком задач."""
    tasks: Sequence[TaskResponse] = Field(..., description='Список задач на текущей странице', examples=[])
    total: int = Field(..., description='Общее количество задач', examples=[123])
    skip: int = Field(..., description='Смещение (skip) для пагинации', examples=[0])
    limit: int = Field(..., description='Лимит (limit) для пагинации', examples=[10])
    next_url: Optional[str] = Field(
        None,
        description='URL следующей страницы (если есть)',
        examples=['http://127.0.0.1:8000/api/v1/tasks?skip=10&limit=10']
    )
    prev_url: Optional[str] = Field(None, description='URL предыдущей страницы (если есть)', examples=[None])

    model_config = ConfigDict(from_attributes=True)
