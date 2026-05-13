import pytest


@pytest.mark.asyncio
async def test_allows_requests_under_limit(mock_redis):
    from app.core.rate_limiter import RateLimiter
    limiter = RateLimiter(mock_redis, max_requests=10, window_seconds=60)

    for i in range(9):
        allowed, retry = await limiter.is_allowed("test:user1")
        assert allowed, f"Request {i+1} should be allowed"
        assert retry == 0


@pytest.mark.asyncio
async def test_blocks_requests_over_limit(mock_redis):
    from app.core.rate_limiter import RateLimiter
    limiter = RateLimiter(mock_redis, max_requests=3, window_seconds=60)

    for _ in range(3):
        await limiter.is_allowed("test:user2")

    allowed, retry_after = await limiter.is_allowed("test:user2")
    assert not allowed


@pytest.mark.asyncio
async def test_retry_after_header(mock_redis):
    from app.core.rate_limiter import RateLimiter
    limiter = RateLimiter(mock_redis, max_requests=1, window_seconds=60)

    await limiter.is_allowed("test:user3")
    allowed, retry_after = await limiter.is_allowed("test:user3")

    assert not allowed
    assert isinstance(retry_after, int)
    assert retry_after > 0
