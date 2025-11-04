import pytest, asyncio


class TestApiIntegration:
    """Интеграционные тесты API."""
    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_full_task_flow(self, test_client, mock_rabbitmq):
        """Полный тест потока создания и получения задачи."""
        task_data = {
            'title': 'Integration Test Task',
            'description': 'Test Description',
            'priority': 'high'
        }

        create_response = await test_client.post('/api/v1/tasks/', json=task_data)

        assert create_response.status_code == 201
        created_task = create_response.json()
        task_id = created_task['id']

        assert created_task['title'] == task_data['title']
        assert created_task['priority'] == task_data['priority']
        assert created_task['status'] == 'pending'

        mock_rabbitmq.publish_task.assert_called_once()

        get_response = await test_client.get(f'/api/v1/tasks/{task_id}')

        assert get_response.status_code == 200
        retrieved_task = get_response.json()
        assert retrieved_task['id'] == task_id
        assert retrieved_task['title'] == task_data['title']

        status_response = await test_client.get(f'/api/v1/tasks/{task_id}/status')

        assert status_response.status_code == 200
        assert status_response.json()['status'] == 'pending'

        list_response = await test_client.get('/api/v1/tasks/')

        assert list_response.status_code == 200
        tasks_data = list_response.json()
        assert tasks_data['total'] >= 1
        assert any(task['id'] == task_id for task in tasks_data['tasks'])

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_task_pagination(self, test_client, mock_rabbitmq):
        """Тест пагинации задач."""
        tasks_to_create = 5
        created_tasks = []

        for i in range(tasks_to_create):
            task_data = {
                'title': f'Pagination Task {i}',
                'priority': 'medium'
            }
            response = await test_client.post('/api/v1/tasks/', json=task_data)
            assert response.status_code == 201
            created_tasks.append(response.json())

            await asyncio.sleep(0.01)

        assert mock_rabbitmq.publish_task.call_count == tasks_to_create

        response = await test_client.get('/api/v1/tasks/?skip=2&limit=2')

        assert response.status_code == 200
        data = response.json()
        assert len(data['tasks']) == 2
        assert data['skip'] == 2
        assert data['limit'] == 2
        assert data['total'] >= tasks_to_create

        if data['total'] > data['skip'] + data['limit']:
            assert data['next_url'] is not None

        if len(data['tasks']) > 1:
            task1_created = data['tasks'][0]['created_at']
            task2_created = data['tasks'][1]['created_at']
            assert task1_created >= task2_created

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_task_filtering(self, test_client, mock_rabbitmq):
        """Тест фильтрации задач."""
        high_priority_task = {
            'title': 'High Priority Task',
            'priority': 'high'
        }
        low_priority_task = {
            'title': 'Low Priority Task',
            'priority': 'low'
        }

        high_response = await test_client.post('/api/v1/tasks/', json=high_priority_task)
        assert high_response.status_code == 201

        low_response = await test_client.post('/api/v1/tasks/', json=low_priority_task)
        assert low_response.status_code == 201

        assert mock_rabbitmq.publish_task.call_count == 2

        response = await test_client.get('/api/v1/tasks/?priority=high')

        assert response.status_code == 200
        data = response.json()

        for task in data['tasks']:
            assert task['priority'] == 'high'

        high_priority_tasks = [task for task in data['tasks'] if task['priority'] == 'high']
        assert len(high_priority_tasks) >= 1

        response_low = await test_client.get('/api/v1/tasks/?priority=low')

        assert response_low.status_code == 200
        data_low = response_low.json()

        for task in data_low['tasks']:
            assert task['priority'] == 'low'

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_task_cancellation(self, test_client, mock_rabbitmq):
        """Тест отмены задачи."""
        task_data = {
            'title': 'Task to Cancel',
            'priority': 'medium'
        }

        create_response = await test_client.post('/api/v1/tasks/', json=task_data)
        assert create_response.status_code == 201
        task_id = create_response.json()['id']

        cancel_response = await test_client.delete(f'/api/v1/tasks/{task_id}')

        assert cancel_response.status_code == 204

        get_response = await test_client.get(f'/api/v1/tasks/{task_id}')
        assert get_response.status_code == 200
        assert get_response.json()['status'] == 'cancelled'

        cancel_again_response = await test_client.delete(f'/api/v1/tasks/{task_id}')

        assert cancel_again_response.status_code == 400
