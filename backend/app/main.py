import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import (
    connect_to_mongo, close_mongo,
    connect_to_redis, close_redis,
    get_database, get_redis,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await connect_to_mongo()
    await connect_to_redis()

    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    Path("faiss_indices").mkdir(parents=True, exist_ok=True)

    # Initialize singletons on app state
    from app.services.vector_store import VectorStoreService
    from app.services.llm_service import LLMService
    from app.core.database import _redis_client

    app.state.vector_store = VectorStoreService()
    app.state.llm_service = LLMService(app.state.vector_store, _redis_client)

    logger.info("Application startup complete")
    yield

    # Shutdown
    await close_mongo()
    await close_redis()
    logger.info("Application shutdown complete")


app = FastAPI(
    title="AI Multimedia Q&A API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
from app.api import auth, upload, chat, summarize, timestamps

app.include_router(auth.router)
app.include_router(upload.router)
app.include_router(chat.router)
app.include_router(summarize.router)
app.include_router(timestamps.router)


@app.get("/health", tags=["health"])
async def health():
    from app.core.database import _motor_client, _redis_client
    try:
        await _motor_client.admin.command("ping")
        mongo_status = "connected"
    except Exception:
        mongo_status = "error"

    try:
        await _redis_client.ping()
        redis_status = "connected"
    except Exception:
        redis_status = "error"

    return {"status": "ok", "mongo": mongo_status, "redis": redis_status}
