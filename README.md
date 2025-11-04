# FastAPI Async Tasker

Сервис для асинхронной обработки задач.

## Технологии
- FastAPI;
- OpenAPI (Swagger);
- SQLAlchemy;
- Alembic;
- PostgreSQL;
- RabbitMQ;

### Требования:
- Python (3.10+);
- Docker и Docker Compose



## Быстрый старт

1. Склонируйте репозиторий.
2. Создайте .env файл:
   ```bash
   cp .env.example .env
   ```
3. Запустите сервисы (Docker Compose):
   ```bash
   docker-compose up --build
   ```
   
## API Endpoints
Для удобной работы с запросами можно использовать API документацию [Swagger UI](http://localhost:8000/docs) <br>

   
## Тесты
Для запуска тестов ввести `pytest` в терминале находясь в каталоге `async-tasker`. <br>
После завершения тестов отчет будет находиться в `async-tasker/htmlcov/index.html` (открыть браузером). <br>
<b>Coverage report: 88%</b>
