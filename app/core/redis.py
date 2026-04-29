import redis.asyncio as aioredis #async since we don't want to block the event loop like asyncpg(PostgreSQL)
from app.config import settings

redis_client = aioredis.from_url(
    settings.redis_url,
    decode_responses=True,
)

async def get_redis() -> aioredis.Redis: #similar to get_db(), but it only returns the shared redis client
    return redis_client