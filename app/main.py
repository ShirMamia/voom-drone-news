import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI

from app import models  # noqa: F401  # Ensures SQLAlchemy models are registered.
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.ingestion import run_ingestion
from app.routers import news
from app.schemas import HealthOut

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables initialized")

    if settings.NEWS_REFRESH_ON_STARTUP:
        api_key = settings.NEWS_API_KEY.strip() if settings.NEWS_API_KEY else ""

        if api_key:
            db = SessionLocal()
            try:
                counts = run_ingestion(db)
                logger.info("Startup news refresh completed: %s", counts)
            except Exception:
                logger.exception("Startup news refresh failed")
            finally:
                db.close()
        else:
            logger.warning(
                "NEWS_REFRESH_ON_STARTUP is true but NEWS_API_KEY is not set; "
                "skipping startup fetch"
            )

    yield


app = FastAPI(
    title="Drone News API",
    description="Latest worldwide drone news, powered by News API.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(news.router)


@app.get("/health", response_model=HealthOut, tags=["meta"])
def health_check() -> HealthOut:
    return HealthOut(status="ok")
