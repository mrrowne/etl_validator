from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import get_settings
from app.core.logger import setup_logging, get_logger
from app.core.database import engine, Base
from app.api import pipeline, dashboard

settings = get_settings()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    logger.info("запуск приложения", env=settings.app_env)
    yield
    await engine.dispose()
    logger.info("приложение остановлено")


app = FastAPI(
    title="ETL Pipeline — LLM Validator",
    description="Агент мониторинга качества данных с LLM-классификацией аномалий",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(pipeline.router)


@app.get("/health")
async def health():
    return {"status": "ok", "env": settings.app_env}
