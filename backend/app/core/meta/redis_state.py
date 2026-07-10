from redis.asyncio import Redis

from app.config import settings

DEDUP_TTL_SEC = 300
HANDOFF_TTL_SEC = 3600


async def _redis() -> Redis:
    return Redis.from_url(settings.redis_url, decode_responses=True)


async def is_duplicate_message(message_id: str) -> bool:
    if not message_id:
        return False
    r = await _redis()
    try:
        key = f"meta:mid:{message_id}"
        created = await r.set(key, "1", nx=True, ex=DEDUP_TTL_SEC)
        return not created
    finally:
        await r.aclose()


async def is_handoff(channel: str, external_user_id: str) -> bool:
    r = await _redis()
    try:
        return bool(await r.get(f"meta:handoff:{channel}:{external_user_id}"))
    finally:
        await r.aclose()


async def set_handoff(channel: str, external_user_id: str) -> None:
    r = await _redis()
    try:
        await r.setex(f"meta:handoff:{channel}:{external_user_id}", HANDOFF_TTL_SEC, "1")
    finally:
        await r.aclose()


async def clear_handoff(channel: str, external_user_id: str) -> None:
    r = await _redis()
    try:
        await r.delete(f"meta:handoff:{channel}:{external_user_id}")
    finally:
        await r.aclose()
