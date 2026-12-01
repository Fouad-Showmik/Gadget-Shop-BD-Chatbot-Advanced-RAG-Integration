import hashlib
import json
import secrets
import time

from app.clients.redis_client import redis_client
from app.core.config import settings


class SessionStore:

    @staticmethod
    def get_keys(token: str):

        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

        base = f"gadget:session:{token_hash}"

        return {"metadata": f"{base}:metadata", "messages": f"{base}:messages"}

    def create_session(self) -> str:

        token = secrets.token_urlsafe(32)

        keys = self.get_keys(token)

        metadata = {"created_at": int(time.time())}

        redis_client.set(
            keys["metadata"], json.dumps(metadata), ex=settings.session_idle_ttl
        )

        return token

    def validate_and_refresh(self, token: str) -> bool:

        keys = self.get_keys(token)

        raw = redis_client.get(keys["metadata"])

        if not raw:
            return False

        metadata = json.loads(raw)

        now = int(time.time())

        created_at = metadata["created_at"]

        remaining = settings.session_max_lifetime - (now - created_at)

        if remaining <= 0:
            self.delete_session(token)
            return False

        ttl = min(settings.session_idle_ttl, remaining)

        # Refresh metadata TTL without recreating an expired key.
        if not redis_client.expire(keys["metadata"], ttl):
            return False

        # Refresh conversation history TTL.
        redis_client.expire(keys["messages"], ttl)

        return True

    def get_messages(self, token: str) -> list[dict]:

        keys = self.get_keys(token)

        messages = redis_client.lrange(
            keys["messages"], -settings.max_history_messages, -1
        )

        return [json.loads(item) for item in messages]

    def add_message(self, token: str, role: str, content: str) -> bool:

        # Validate before modifying conversation history.
        if not self.validate_and_refresh(token):
            return False

        keys = self.get_keys(token)

        message = {"role": role, "content": content, "timestamp": int(time.time())}

        redis_client.rpush(keys["messages"], json.dumps(message))

        redis_client.ltrim(keys["messages"], -settings.max_history_messages, -1)

        return True

    def clear_messages(self, token: str) -> None:

        keys = self.get_keys(token)

        redis_client.delete(keys["messages"])

    def delete_session(self, token: str) -> None:

        keys = self.get_keys(token)

        redis_client.delete(keys["metadata"], keys["messages"])


session_store = SessionStore()
