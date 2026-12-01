import uuid

from fastapi import HTTPException

from app.services.rate_limiter import rate_limiter


# Generate a unique identity for this test
test_identity = f"test-session-{uuid.uuid4().hex}"

limit = 10
window_seconds = 60

print("Testing rate limiter...")
print(f"Maximum requests: {limit}")
print(f"Window: {window_seconds} seconds")
print("-" * 40)


for request_number in range(1, 13):

    try:
        rate_limiter.check(
            category="test_session_minute",
            identity=test_identity,
            limit=limit,
            window_seconds=window_seconds
        )

        print(f"Request {request_number}: ALLOWED")

    except HTTPException as error:

        print(
            f"Request {request_number}: BLOCKED "
            f"| Status: {error.status_code}"
        )

        print(
            "Retry-After:",
            error.headers.get("Retry-After"),
            "seconds"
        )