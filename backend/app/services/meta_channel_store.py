from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.encryption import decrypt_value, encrypt_value
from app.models import MetaChannelConnection, MetaChannelStatus, MetaChannelType, Tenant


def connection_to_public(conn: MetaChannelConnection) -> dict[str, Any]:
    return {
        "id": str(conn.id),
        "channel": conn.channel.value,
        "status": conn.status.value,
        "page_id": conn.page_id,
        "ig_account_id": conn.ig_account_id,
        "phone_number_id": conn.phone_number_id,
        "waba_id": conn.waba_id,
        "webhook_subscribed": conn.webhook_subscribed,
        "display_name": conn.display_name,
        "token_set": bool(conn.access_token_enc),
        "token_expires_at": conn.token_expires_at.isoformat() if conn.token_expires_at else None,
        "last_event_at": conn.last_event_at.isoformat() if conn.last_event_at else None,
        "last_error": conn.last_error,
    }


async def list_tenant_connections(db: AsyncSession, tenant_id: UUID) -> list[MetaChannelConnection]:
    result = await db.execute(
        select(MetaChannelConnection)
        .where(MetaChannelConnection.tenant_id == tenant_id)
        .order_by(MetaChannelConnection.channel)
    )
    return list(result.scalars().all())


async def get_connection_by_channel(
    db: AsyncSession, tenant_id: UUID, channel: MetaChannelType
) -> MetaChannelConnection | None:
    result = await db.execute(
        select(MetaChannelConnection).where(
            MetaChannelConnection.tenant_id == tenant_id,
            MetaChannelConnection.channel == channel,
        )
    )
    return result.scalar_one_or_none()


async def resolve_connection_for_inbound(
    db: AsyncSession,
    channel: str,
    tenant_lookup_id: str,
) -> MetaChannelConnection | None:
    if channel == "instagram":
        result = await db.execute(
            select(MetaChannelConnection).where(
                MetaChannelConnection.channel == MetaChannelType.instagram,
                MetaChannelConnection.ig_account_id == tenant_lookup_id,
                MetaChannelConnection.status == MetaChannelStatus.connected,
            )
        )
        return result.scalar_one_or_none()
    if channel == "messenger":
        result = await db.execute(
            select(MetaChannelConnection).where(
                MetaChannelConnection.channel == MetaChannelType.messenger,
                MetaChannelConnection.page_id == tenant_lookup_id,
                MetaChannelConnection.status == MetaChannelStatus.connected,
            )
        )
        return result.scalar_one_or_none()
    if channel == "whatsapp":
        result = await db.execute(
            select(MetaChannelConnection).where(
                MetaChannelConnection.channel == MetaChannelType.whatsapp,
                MetaChannelConnection.phone_number_id == tenant_lookup_id,
                MetaChannelConnection.status == MetaChannelStatus.connected,
            )
        )
        conn = result.scalar_one_or_none()
        if conn:
            return conn
        result = await db.execute(
            select(MetaChannelConnection).where(
                MetaChannelConnection.channel == MetaChannelType.whatsapp,
                MetaChannelConnection.waba_id == tenant_lookup_id,
                MetaChannelConnection.status == MetaChannelStatus.connected,
            )
        )
        return result.scalar_one_or_none()
    return None


async def upsert_page_connections(
    db: AsyncSession,
    tenant: Tenant,
    *,
    page_id: str,
    page_name: str,
    page_token: str,
    ig_account_id: str | None,
    webhook_subscribed: bool,
    token_expires_at: datetime | None = None,
) -> tuple[MetaChannelConnection, MetaChannelConnection | None]:
    token_enc = encrypt_value(page_token)

    messenger = await get_connection_by_channel(db, tenant.id, MetaChannelType.messenger)
    if messenger:
        messenger.page_id = page_id
        messenger.access_token_enc = token_enc
        messenger.display_name = page_name
        messenger.status = MetaChannelStatus.connected
        messenger.webhook_subscribed = webhook_subscribed
        messenger.token_expires_at = token_expires_at
        messenger.last_error = None
    else:
        messenger = MetaChannelConnection(
            tenant_id=tenant.id,
            channel=MetaChannelType.messenger,
            page_id=page_id,
            access_token_enc=token_enc,
            display_name=page_name,
            status=MetaChannelStatus.connected,
            webhook_subscribed=webhook_subscribed,
            token_expires_at=token_expires_at,
        )
        db.add(messenger)

    instagram: MetaChannelConnection | None = None
    if ig_account_id:
        instagram = await get_connection_by_channel(db, tenant.id, MetaChannelType.instagram)
        if instagram:
            instagram.page_id = page_id
            instagram.ig_account_id = ig_account_id
            instagram.access_token_enc = token_enc
            instagram.display_name = page_name
            instagram.status = MetaChannelStatus.connected
            instagram.webhook_subscribed = webhook_subscribed
            instagram.token_expires_at = token_expires_at
            instagram.last_error = None
        else:
            instagram = MetaChannelConnection(
                tenant_id=tenant.id,
                channel=MetaChannelType.instagram,
                page_id=page_id,
                ig_account_id=ig_account_id,
                access_token_enc=token_enc,
                display_name=page_name,
                status=MetaChannelStatus.connected,
                webhook_subscribed=webhook_subscribed,
                token_expires_at=token_expires_at,
            )
            db.add(instagram)

    return messenger, instagram


async def upsert_whatsapp_connection(
    db: AsyncSession,
    tenant: Tenant,
    *,
    waba_id: str,
    phone_number_id: str,
    display_name: str,
    access_token: str,
    token_expires_at: datetime | None = None,
) -> MetaChannelConnection:
    conn = await get_connection_by_channel(db, tenant.id, MetaChannelType.whatsapp)
    token_enc = encrypt_value(access_token)
    if conn:
        conn.waba_id = waba_id
        conn.phone_number_id = phone_number_id
        conn.display_name = display_name
        conn.access_token_enc = token_enc
        conn.status = MetaChannelStatus.connected
        conn.token_expires_at = token_expires_at
        conn.last_error = None
    else:
        conn = MetaChannelConnection(
            tenant_id=tenant.id,
            channel=MetaChannelType.whatsapp,
            waba_id=waba_id,
            phone_number_id=phone_number_id,
            display_name=display_name,
            access_token_enc=token_enc,
            status=MetaChannelStatus.connected,
            token_expires_at=token_expires_at,
        )
        db.add(conn)
    return conn


def get_access_token(conn: MetaChannelConnection) -> str:
    return decrypt_value(conn.access_token_enc)


async def disconnect_channel(db: AsyncSession, conn: MetaChannelConnection) -> None:
    conn.status = MetaChannelStatus.disconnected
    conn.access_token_enc = ""
    conn.webhook_subscribed = False
    conn.last_error = None


def get_channel_settings(tenant: Tenant) -> dict[str, Any]:
    settings = tenant.settings or {}
    defaults = {
        "enabled": True,
        "welcome_message": "",
        "handoff_keywords": ["human", "agent", "representative"],
        "max_reply_chars": 900,
    }
    stored = settings.get("meta_channel_settings") or {}
    return {**defaults, **stored}


def save_channel_settings(tenant: Tenant, body: dict[str, Any]) -> dict[str, Any]:
    settings = dict(tenant.settings or {})
    current = get_channel_settings(tenant)
    for key in ("enabled", "welcome_message", "handoff_keywords", "max_reply_chars"):
        if key in body:
            current[key] = body[key]
    settings["meta_channel_settings"] = current
    tenant.settings = settings
    return current


def touch_last_event(conn: MetaChannelConnection) -> None:
    conn.last_event_at = datetime.now(timezone.utc)
