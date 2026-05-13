import logging
from typing import Optional
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from redis.asyncio import Redis, from_url
from app.core.config import settings

logger = logging.getLogger(__name__)

# Collection names
USERS_COLLECTION = "users"
DOCUMENTS_COLLECTION = "documents"
TRANSCRIPTS_COLLECTION = "transcripts"
CHAT_SESSIONS_COLLECTION = "chat_sessions"
VECTOR_METADATA_COLLECTION = "vector_metadata"

_motor_client: Optional[AsyncIOMotorClient] = None
_redis_client: Optional[Redis] = None


async def connect_to_mongo() -> None:
    global _motor_client
    _motor_client = AsyncIOMotorClient(settings.MONGODB_URI)
    db = _motor_client[settings.MONGODB_DB_NAME]
    # Create indexes
    await db[USERS_COLLECTION].create_index("email", unique=True)
    await db[DOCUMENTS_COLLECTION].create_index("user_id")
    await db[DOCUMENTS_COLLECTION].create_index("status")
    logger.info("Connected to MongoDB")


async def close_mongo() -> None:
    global _motor_client
    if _motor_client:
        _motor_client.close()
        logger.info("Disconnected from MongoDB")


async def connect_to_redis() -> None:
    global _redis_client
    _redis_client = from_url(settings.REDIS_URL, decode_responses=True)
    await _redis_client.ping()
    logger.info("Connected to Redis")


async def close_redis() -> None:
    global _redis_client
    if _redis_client:
        await _redis_client.aclose()
        logger.info("Disconnected from Redis")


async def get_database() -> AsyncIOMotorDatabase:
    return _motor_client[settings.MONGODB_DB_NAME]


async def get_redis() -> Redis:
    return _redis_client
