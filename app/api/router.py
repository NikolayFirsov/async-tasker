from fastapi import APIRouter

from app.api.endpoints.tasks import router as tasks_router

api_router = APIRouter()
api_router.include_router(tasks_router, prefix='/api/v1', tags=['Tasks'])
