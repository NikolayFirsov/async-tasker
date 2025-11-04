import pytest, pytest_asyncio
from uuid import uuid4
from datetime import datetime, timezone
from unittest.mock import AsyncMock

from common.models.task import TaskStatus, TaskPriority
from common.schemas.task import TaskResponse


class TestEndpoints:
    """Unit-тесты для API эндпоинтов."""
    @pytest_asyncio.fixture
    def mock_task_service(self, mocker):
        """Мокает TaskService."""
        mock = mocker.patch('app.api.endpoints.tasks.TaskService')
        mock.return_value = AsyncMock()
        return mock.return_value

    @pytest_asyncio.fixture
    def sample_task_response(self):
        """Создает пример ответа задачи."""
        return TaskResponse(
            id=uuid4(),
            title='Test Task',
            description='Test Description',
            priority=TaskPriority.MEDIUM,
            status=TaskStatus.NEW,
            created_at=datetime.now(timezone.utc),
            started_at=None,
            completed_at=None,
            result=None,
            error_info=None
        )

    @pytest.mark.asyncio
    async def test_create_task_success(self, test_client, mock_task_service, mock_rabbitmq, sample_task_response):
        """Тест успешного создания задачи."""
        mock_task_service.create_task.return_value = sample_task_response
        mock_task_service.update_task_status.return_value = sample_task_response

        task_data = {
            'title': 'Test Task',
            'description': 'Test Description',
            'priority': 'medium'
        }

        response = await test_client.post('/api/v1/tasks/', json=task_data)

        assert response.status_code == 201
        assert response.json()['title'] == 'Test Task'
        mock_task_service.create_task.assert_called_once()
        mock_rabbitmq.publish_task.assert_called_once()
        mock_task_service.update_task_status.assert_called_once_with(
            sample_task_response.id, TaskStatus.PENDING
        )

    @pytest.mark.asyncio
    async def test_get_tasks_success(self, test_client, mock_task_service, sample_task_response):
        """Тест успешного получения списка задач."""
        mock_task_service.get_tasks.return_value = [sample_task_response]
        mock_task_service.get_tasks_count.return_value = 1

        response = await test_client.get('/api/v1/tasks/?skip=0&limit=10')

        assert response.status_code == 200
        data = response.json()
        assert len(data['tasks']) == 1
        assert data['total'] == 1
        assert data['skip'] == 0
        assert data['limit'] == 10

    @pytest.mark.asyncio
    async def test_get_tasks_pagination_links(self, test_client, mock_task_service, sample_task_response):
        """Тест пагинации."""
        mock_task_service.get_tasks.return_value = [sample_task_response] * 5
        mock_task_service.get_tasks_count.return_value = 10  # Всего 10 задач

        # есть next_url, нет prev_url (первая страница)
        response = await test_client.get('/api/v1/tasks/?skip=0&limit=5')
        assert response.status_code == 200
        data = response.json()
        assert data['next_url'] is not None
        assert data['prev_url'] is None

        # есть и next_url и prev_url (средняя страница)
        response = await test_client.get('/api/v1/tasks/?skip=3&limit=3')
        assert response.status_code == 200
        data = response.json()
        assert data['next_url'] is not None
        assert data['prev_url'] is not None

        # нет next_url, есть prev_url (последняя страница)
        response = await test_client.get('/api/v1/tasks/?skip=8&limit=5')
        assert response.status_code == 200
        data = response.json()
        assert data['next_url'] is None
        assert data['prev_url'] is not None

    @pytest.mark.asyncio
    async def test_get_task_success(self, test_client, mock_task_service, sample_task_response):
        """Тест успешного получения задачи по ID."""
        mock_task_service.get_task.return_value = sample_task_response

        response = await test_client.get(f'/api/v1/tasks/{sample_task_response.id}')

        assert response.status_code == 200
        assert response.json()['id'] == str(sample_task_response.id)

    @pytest.mark.asyncio
    async def test_get_task_not_found(self, test_client, mock_task_service):
        """Тест получения несуществующей задачи."""
        mock_task_service.get_task.return_value = None

        response = await test_client.get(f'/api/v1/tasks/{uuid4()}')

        assert response.status_code == 404
        assert 'not found' in response.json()['detail'].lower()

    @pytest.mark.asyncio
    async def test_get_task_status_success(self, test_client, mock_task_service, sample_task_response):
        """Тест успешного получения статуса задачи."""
        mock_task_service.get_task.return_value = sample_task_response

        response = await test_client.get(f'/api/v1/tasks/{sample_task_response.id}/status')

        assert response.status_code == 200
        assert response.json()['status'] == sample_task_response.status.value

    @pytest.mark.asyncio
    async def test_get_task_status_not_found(self, test_client, mock_task_service):
        """Тест получения статуса несуществующей задачи."""
        mock_task_service.get_task.return_value = None

        response = await test_client.get(f'/api/v1/tasks/{uuid4()}/status')

        assert response.status_code == 404
        assert 'not found' in response.json()['detail'].lower()

    @pytest.mark.asyncio
    async def test_cancel_task_success(self, test_client, mock_task_service, sample_task_response):
        """Тест успешной отмены задачи."""
        sample_task_response.status = TaskStatus.NEW
        mock_task_service.get_task.return_value = sample_task_response
        mock_task_service.cancel_task.return_value = sample_task_response

        response = await test_client.delete(f'/api/v1/tasks/{sample_task_response.id}')

        assert response.status_code == 204
        mock_task_service.cancel_task.assert_called_once_with(sample_task_response.id)

    @pytest.mark.asyncio
    async def test_cancel_task_not_found(self, test_client, mock_task_service):
        """Тест отмены несуществующей задачи."""
        mock_task_service.get_task.return_value = None

        response = await test_client.delete(f'/api/v1/tasks/{uuid4()}')

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_cancel_task_invalid_status(self, test_client, mock_task_service, sample_task_response):
        """Тест отмены задачи в невалидном статусе."""
        sample_task_response.status = TaskStatus.COMPLETED
        mock_task_service.get_task.return_value = sample_task_response

        response = await test_client.delete(f'/api/v1/tasks/{sample_task_response.id}')

        assert response.status_code == 400
        assert 'cannot cancel' in response.json()['detail'].lower()
