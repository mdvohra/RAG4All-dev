"""Resolve Meta webhook verify token and HMAC secret across tenants."""

import json
import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.encryption import decrypt_value
from app.core.meta.payload_parser import parse_webhook_payload
from app.core.meta.tenant_app_config import get_meta_app_credentials
from app.core.meta.webhook_verify import verify_hub_signature
from app.models import Tenant
from app.services.meta_channel_store import resolve_connection_for_inbound

logger = logging.getLogger(__name__)


async def webhook_verify_token_matches(db: AsyncSession, token: str | None) -> bool:
    if not token:
        return False
    if settings.meta_verify_token and token == settings.meta_verify_token:
        return True
    result = await db.execute(select(Tenant))
    for tenant in result.scalars():
        cfg = (tenant.settings or {}).get("meta_app_config") or {}
        if cfg.get("verify_token") and cfg["verify_token"] == token:
            return True
    return False


def _tenant_secrets(tenant: Tenant) -> list[str]:
    secrets: list[str] = []
    creds = get_meta_app_credentials(tenant)
    if creds and creds.app_secret:
        secrets.append(creds.app_secret)
    stored = (tenant.settings or {}).get("meta_app_config") or {}
    if stored.get("app_secret_enc"):
        try:
            secrets.append(decrypt_value(stored["app_secret_enc"]))
        except Exception:
            pass
    return list(dict.fromkeys(secrets))


async def _secrets_for_payload(db: AsyncSession, body: dict[str, Any]) -> list[str]:
    secrets: list[str] = []
    if settings.meta_app_secret:
        secrets.append(settings.meta_app_secret)

    for msg in parse_webhook_payload(body):
        conn = await resolve_connection_for_inbound(db, msg.channel, msg.tenant_lookup_id)
        if not conn:
            continue
        tenant = await db.get(Tenant, conn.tenant_id)
        if tenant:
            secrets.extend(_tenant_secrets(tenant))

    if secrets:
        return list(dict.fromkeys(secrets))

    result = await db.execute(select(Tenant))
    for tenant in result.scalars():
        secrets.extend(_tenant_secrets(tenant))
    return list(dict.fromkeys(secrets))


async def verify_webhook_signature(db: AsyncSession, raw_body: bytes, signature: str | None) -> bool:
    if not signature:
        return False
    try:
        body = json.loads(raw_body.decode("utf-8"))
    except json.JSONDecodeError:
        return False

    for secret in await _secrets_for_payload(db, body):
        if verify_hub_signature(raw_body, signature, secret):
            return True
    return False
