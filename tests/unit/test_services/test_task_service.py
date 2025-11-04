import pytest, pytest_asyncio
from uuid import uuid4

from common.services.task_service import TaskService
from common.models.task import TaskStatus, TaskPriority
from common.schemas.task import TaskCreate


class TestTaskService:
    """Unit-тесты для TaskService."""
    @pytest_asyncio.fixture
    async def task_service(self, test_db_session):
        return TaskService(test_db_session)

    @pytest_asyncio.fixture
    async def sample_task_data(self):
        return TaskCreate(
            title='Test Task',
            description='Test Description',
            priority=TaskPriority.MEDIUM
        )

    @pytest.mark.asyncio
    async def test_create_task(self, task_service, sample_task_data):
        """Тест создания задачи."""
        task = await task_service.create_task(sample_task_data)

        assert task.id is not None
        assert task.title == 'Test Task'
        assert task.description == 'Test Description'
        assert task.priority == TaskPriority.MEDIUM
        assert task.status == TaskStatus.NEW

    @pytest.mark.asyncio
    async def test_get_task(self, task_service, sample_task_data):
        """Тест получения задачи по ID."""
        created_task = await task_service.create_task(sample_task_data)

        retrieved_task = await task_service.get_task(created_task.id)

        assert retrieved_task is not None
        assert retrieved_task.id == created_task.id
        assert retrieved_task.title == created_task.title

    @pytest.mark.asyncio
    async def test_get_task_not_found(self, task_service):
        """Тест получения несуществующей задачи."""
        task = await task_service.get_task(uuid4())

        assert task is None

    @pytest.mark.asyncio
    async def test_get_tasks_with_pagination(self, task_service, sample_task_data):
        """Тест получения задач с пагинацией."""
        for i in range(5):
            task_data = TaskCreate(
                title=f'Task {i}',
                description=f'Description {i}',
                priority=TaskPriority.MEDIUM
            )
            await task_service.create_task(task_data)

        tasks = await task_service.get_tasks(skip=2, limit=2)

        assert len(tasks) == 2

    @pytest.mark.asyncio
    async def test_get_tasks_with_filters(self, task_service):
        """Тест фильтрации задач."""
        task_high = TaskCreate(title='High Task', priority=TaskPriority.HIGH, description='Test Description')
        task_low = TaskCreate(title='Low Task', priority=TaskPriority.LOW, description='Test Description')

        await task_service.create_task(task_high)
        await task_service.create_task(task_low)

        high_priority_tasks = await task_service.get_tasks(priority=TaskPriority.HIGH)
        filter_status_task = await task_service.get_tasks(priority=TaskPriority.HIGH, status=TaskStatus.CANCELLED)

        assert len(filter_status_task) == 0
        assert len(high_priority_tasks) == 1
        assert high_priority_tasks[0].priority == TaskPriority.HIGH

    @pytest.mark.asyncio
    async def test_update_task_status(self, task_service, sample_task_data):
        """Тест обновления статуса задачи."""
        task = await task_service.create_task(sample_task_data)

        updated_task = await task_service.update_task_status(
            task.id,
            TaskStatus.IN_PROGRESS,
            result='Processing started'
        )
        non_existent_updated_task = await task_service.update_task_status(
            uuid4(),
            TaskStatus.IN_PROGRESS,
            result='Processing started'
        )

        assert updated_task.status == TaskStatus.IN_PROGRESS
        assert updated_task.started_at is not None
        assert updated_task.result == 'Processing started'
        assert non_existent_updated_task is None

    @pytest.mark.asyncio
    async def test_update_task_status_with_error_info(self, task_service, sample_task_data):
        """Тест обновления статуса задачи с информацией об ошибке."""
        task = await task_service.create_task(sample_task_data)

        updated_task = await task_service.update_task_status(
            task.id,
            TaskStatus.FAILED,
            error_info='Test error occurred'
        )

        assert updated_task.status == TaskStatus.FAILED
        assert updated_task.error_info == 'Test error occurred'
        assert updated_task.completed_at is not None

    @pytest.mark.asyncio
    async def test_cancel_task_success(self, task_service, sample_task_data):
        """Тест отмены задачи."""
        task = await task_service.create_task(sample_task_data)

        cancelled_task = await task_service.cancel_task(task.id)

        assert cancelled_task.status == TaskStatus.CANCELLED
        assert cancelled_task.completed_at is not None

        # еще раз отменяем что бы не пройти по условию
        cancelled_task = await task_service.cancel_task(task.id)

        assert cancelled_task is None

    @pytest.mark.asyncio
    async def test_cancel_task_not_found(self, task_service):
        """Тест отмены несуществующей задачи."""
        result = await task_service.cancel_task(uuid4())

        assert result is None

    @pytest.mark.asyncio
    async def test_get_tasks_count(self, task_service):
        """Тест подсчета задач."""
        for i in range(3):
            task_data = TaskCreate(title=f'Task {i}', priority=TaskPriority.MEDIUM, description='Test Description')
            await task_service.create_task(task_data)

        count = await task_service.get_tasks_count()

        assert count == 3

    @pytest.mark.asyncio
    async def test_get_tasks_count_with_filters(self, task_service):
        """Тест подсчета задач с фильтрами."""
        tasks_data = [
            TaskCreate(title='Task 1', priority=TaskPriority.HIGH, description='Test Description'),
            TaskCreate(title='Task 2', priority=TaskPriority.HIGH, description='Test Description'),
            TaskCreate(title='Task 3', priority=TaskPriority.LOW, description='Test Description'),
        ]

        for task_data in tasks_data:
            await task_service.create_task(task_data)

        high_priority_count = await task_service.get_tasks_count(priority=TaskPriority.HIGH)
        cancelled_count = await task_service.get_tasks_count(status=TaskStatus.CANCELLED)

        assert high_priority_count == 2
        assert cancelled_count == 0
