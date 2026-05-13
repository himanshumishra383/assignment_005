from typing import Optional


class CacheService:
    def __init__(self, redis):
        self.redis = redis

    async def get(self, key: str) -> Optional[str]:
        if not self.redis:
            return None
        return await self.redis.get(key)

    async def set(self, key: str, value: str, ttl: int) -> None:
        if not self.redis:
            return
        await self.redis.setex(key, ttl, value)

    async def delete(self, key: str) -> None:
        if not self.redis:
            return
        await self.redis.delete(key)
