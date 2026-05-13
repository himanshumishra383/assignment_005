
import time
import uuid
from fastapi import Depends, HTTPException, Request, status
from app.core.database import get_redis


class RateLimiter:
    def __init__(self, redis, max_requests: int, window_seconds: int):
        self.redis = redis
        self.max_requests = max_requests
        self.window_seconds = window_seconds

    async def is_allowed(self, key: str) -> tuple[bool, int]:
        now = time.time()
        window_start = now - self.window_seconds
        full_key = f"rate_limit:{key}"
        member = f"{now}:{uuid.uuid4()}"

        pipe = self.redis.pipeline()
        pipe.zremrangebyscore(full_key, 0, window_start)
        pipe.zadd(full_key, {member: now})
        pipe.zcard(full_key)
        pipe.expire(full_key, self.window_seconds)
        results = await pipe.execute()

        count = results[2]
        if count > self.max_requests:
            oldest = await self.redis.zrange(full_key, 0, 0, withscores=True)
            if oldest:
                retry_after = int(oldest[0][1] + self.window_seconds - now) + 1
            else:
                retry_after = self.window_seconds
            return False, retry_after
        return True, 0


def rate_limit(max_requests: int, window_seconds: int):
    async def dependency(
        request: Request,
        current_user=Depends(lambda: None),
        redis=Depends(get_redis),
    ):
        if redis is None:
            return  # No rate limiting without Redis

        # Get user identity from request state or fall back to IP
        try:
            from app.core.security import get_current_user, oauth2_scheme
            token = await oauth2_scheme(request)
            from app.core.security import verify_token
            payload = verify_token(token)
            user_key = payload.get("sub", request.client.host)
        except Exception:
            user_key = request.client.host if request.client else "unknown"

        key = f"{request.url.path}:{user_key}"
        limiter = RateLimiter(redis, max_requests, window_seconds)
        allowed, retry_after = await limiter.is_allowed(key)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Retry after {retry_after}s",
                headers={"Retry-After": str(retry_after)},
            )

    return dependency
