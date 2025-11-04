import pytest, pytest_asyncio
from unittest.mock import AsyncMock, patch

from common.core.rabbitmq import RabbitMQ


class TestRabbitMQ:
    """Тесты для RabbitMQ."""

    @pytest_asyncio.fixture
    async def rabbitmq(self):
        return RabbitMQ()

    @pytest_asyncio.fixture
    def mock_connection(self):
        return AsyncMock()

    @pytest_asyncio.fixture
    def mock_channel(self):
        channel = AsyncMock()
        channel.default_exchange = AsyncMock()
        return channel

    @pytest.mark.asyncio
    async def test_connect_success(self, rabbitmq):
        """Тест успешного подключения."""
        with patch('aio_pika.connect_robust') as mock_connect:
            mock_connection, mock_channel = AsyncMock(), AsyncMock()
            mock_connect.return_value = mock_connection
            mock_connection.channel.return_value = mock_channel

            result = await rabbitmq.connect()

            assert result == rabbitmq
            assert rabbitmq.connection == mock_connection
            assert rabbitmq.channel == mock_channel

    @pytest.mark.asyncio
    async def test_connect_with_retries(self, rabbitmq):
        """Тесты повторных попыток подключения."""
        with patch('aio_pika.connect_robust') as mock_connect:
            # тест успешного retry
            mock_connect.side_effect = [Exception('Error'), Exception('Error'), AsyncMock()]
            with patch('asyncio.sleep', return_value=None):
                await rabbitmq.connect()
                assert mock_connect.call_count == 3

            # тест неудачного подключения
            mock_connect.reset_mock()
            mock_connect.side_effect = Exception('Connection failed')
            with patch('asyncio.sleep', return_value=None):
                with pytest.raises(ConnectionError):
                    await rabbitmq.connect()

    @pytest.mark.asyncio
    async def test_publish_scenarios(self, rabbitmq, mock_channel):
        """Тесты различных сценариев публикации."""
        # авто подключение при отсутствии channel
        assert rabbitmq.channel is None
        with patch.object(rabbitmq, 'connect', return_value=rabbitmq) as mock_connect:
            async def connect_side_effect():
                rabbitmq.channel = mock_channel
                return rabbitmq
            mock_connect.side_effect = connect_side_effect

            await rabbitmq.publish_task("test-task")
            mock_connect.assert_called_once()

        # успешная публикация с существующим channel
        rabbitmq.channel = mock_channel
        await rabbitmq.publish_task('test-task-123', priority=2)
        mock_channel.default_exchange.publish.assert_called()

        # обработка ошибки при публикации
        mock_channel.default_exchange.publish.side_effect = Exception('Publish failed')
        with pytest.raises(Exception, match='Publish failed'):
            await rabbitmq.publish_task('test-task')

    @pytest.mark.asyncio
    async def test_close_scenarios(self, rabbitmq, mock_connection):
        """Тесты различных сценариев закрытия соединения."""
        # успешное закрытие
        rabbitmq.connection = mock_connection
        await rabbitmq.close()
        mock_connection.close.assert_called_once()

        # закрытие без активного соединения
        rabbitmq.connection = None
        await rabbitmq.close()  # не должно быть ошикби

        # обработка исключения при закрытии
        rabbitmq.connection = mock_connection
        mock_connection.close.side_effect = Exception('Close failed')
        await rabbitmq.close()
        mock_connection.close.assert_called()
