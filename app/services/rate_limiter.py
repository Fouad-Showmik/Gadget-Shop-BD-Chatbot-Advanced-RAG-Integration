import hashlib

from fastapi import HTTPException

from app.clients.redis_client import redis_client

RATE_LIMIT_SCRIPT = """
local count = redis.call("INCR", KEYS[1])

local ttl = redis.call("TTL", KEYS[1])

if count == 1 or ttl < 0 then
    redis.call("EXPIRE", KEYS[1], tonumber(ARGV[1]))
    ttl = redis.call("TTL", KEYS[1])
end

return {count, ttl}
"""


class RateLimiter:

    def check(
        self, category: str, identity: str, limit: int, window_seconds: int
    ):

        if limit <= 0 or window_seconds <= 0:
            raise ValueError("Limit and window must be positive.")

        identity_hash = hashlib.sha256(identity.encode("utf-8")).hexdigest()

        key = f"gadget:limit:" f"{category}:{identity_hash}"

        count, ttl = redis_client.eval(
            RATE_LIMIT_SCRIPT, keys=[key], args=[window_seconds]
        )

        if count > limit:

            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please try again later.",
                headers={"Retry-After": str(max(int(ttl), 1))},
            )


rate_limiter = RateLimiter()
