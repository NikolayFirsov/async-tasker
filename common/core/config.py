from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки проекта (БД, RabbitMQ, очередь, воркеры и т.д.)."""
    # Postgresql
    DATABASE_URL: str = Field(default='', description='Async PostgreSQL URL')
    DATABASE_SYNC_URL: str = Field(default='', description='Sync PostgreSQL URL (для Алембик)')
    # RabbitMQ
    RABBITMQ_URL: str = Field(default='', description='RabbitMQ URL')
    TASK_QUEUE: str = Field(default='task_queue', description='RabbitMQ название очереди')
    # Воркер
    MAX_WORKERS: int = Field(default=5, description='Максимальное число воркеров')
    # Разное
    SIMULATION_TIME: int = Field(default=10, description='Время имитации бурной деятельности')
    MAX_RETRIES: int = Field(default=5, description='Количество повторов подключения')
    BASE_DELAY: float = Field(default=1.0, description='Стандартная задержка подключения')

    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        extra='ignore',
        case_sensitive=False
    )


settings = Settings()
