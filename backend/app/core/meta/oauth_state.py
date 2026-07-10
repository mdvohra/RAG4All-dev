import hashlib
import hmac
import json
import time
from typing import Any
from uuid import UUID

from app.config import settings


def _sign(payload: str) -> str:
    secret = settings.secret_key.encode()
    return hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()


def create_oauth_state(tenant_id: UUID, user_id: UUID, flow: str = "pages") -> str:
    data = {
        "tenant_id": str(tenant_id),
        "user_id": str(user_id),
        "flow": flow,
        "exp": int(time.time()) + 600,
    }
    payload = json.dumps(data, separators=(",", ":"))
    return f"{payload}.{_sign(payload)}"


def parse_oauth_state(state: str) -> dict[str, Any]:
    if "." not in state:
        raise ValueError("Invalid state")
    payload, sig = state.rsplit(".", 1)
    if not hmac.compare_digest(_sign(payload), sig):
        raise ValueError("Invalid state signature")
    data = json.loads(payload)
    if int(data.get("exp", 0)) < int(time.time()):
        raise ValueError("State expired")
    return data
