from app.clients.redis_client import redis_client


try:
    print("Connecting to Upstash Redis...")

    redis_client.set(
        "gadget:test:connection",
        "success",
        ex=60
    )

    result = redis_client.get("gadget:test:connection")
    ttl = redis_client.ttl("gadget:test:connection")

    print("Connection successful!")
    print("Test value:", result)
    print("Key TTL:", ttl)

except Exception as error:
    print("Redis connection failed:", error)

finally:
    redis_client.delete("gadget:test:connection")