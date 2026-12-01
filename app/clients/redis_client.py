from upstash_redis import Redis

from app.core.config import settings


redis_client = Redis(
    url=settings.upstash_redis_rest_url,
    token=settings.upstash_redis_rest_token
)