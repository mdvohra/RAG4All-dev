import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Collection,
    ConnectionStatus,
    Conversation,
    DataSource,
    Document,
    DocumentStatus,
    Message,
    Tenant,
    User,
)


async def get_platform_stats(db: AsyncSession) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    since_30d = now - timedelta(days=30)
    since_7d = now - timedelta(days=7)

    tenants_total = await db.scalar(
        select(func.count()).select_from(Tenant).where(Tenant.is_system.is_(False))
    )
    users_total = await db.scalar(
        select(func.count()).select_from(User).where(User.is_platform_admin.is_(False))
    )
    conversations_total = await db.scalar(
        select(func.count())
        .select_from(Conversation)
        .join(Tenant, Conversation.tenant_id == Tenant.id)
        .where(Tenant.is_system.is_(False))
    )
    messages_total = await db.scalar(
        select(func.count())
        .select_from(Message)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .join(Tenant, Conversation.tenant_id == Tenant.id)
        .where(Tenant.is_system.is_(False))
    )

    docs_by_status: dict[str, int] = {}
    for status in DocumentStatus:
        count = await db.scalar(
            select(func.count())
            .select_from(Document)
            .join(Collection, Document.collection_id == Collection.id)
            .join(Tenant, Collection.tenant_id == Tenant.id)
            .where(Tenant.is_system.is_(False), Document.status == status)
        )
        docs_by_status[status.value] = count or 0

    connected_ds = await db.scalar(
        select(func.count())
        .select_from(DataSource)
        .join(Tenant, DataSource.tenant_id == Tenant.id)
        .where(
            Tenant.is_system.is_(False),
            DataSource.connection_status == ConnectionStatus.connected,
        )
    )

    active_tenants_7d = await db.scalar(
        select(func.count(func.distinct(Conversation.tenant_id)))
        .select_from(Message)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .join(Tenant, Conversation.tenant_id == Tenant.id)
        .where(Tenant.is_system.is_(False), Message.created_at >= since_7d)
    )

    messages_per_day = await _daily_series(
        db,
        select(func.date(Message.created_at).label("day"), func.count())
        .select_from(Message)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .join(Tenant, Conversation.tenant_id == Tenant.id)
        .where(Tenant.is_system.is_(False), Message.created_at >= since_30d)
        .group_by(func.date(Message.created_at))
        .order_by(func.date(Message.created_at)),
    )

    signups_per_day = await _daily_series(
        db,
        select(func.date(Tenant.created_at).label("day"), func.count())
        .select_from(Tenant)
        .where(Tenant.is_system.is_(False), Tenant.created_at >= since_30d)
        .group_by(func.date(Tenant.created_at))
        .order_by(func.date(Tenant.created_at)),
    )

    return {
        "totals": {
            "tenants": tenants_total or 0,
            "users": users_total or 0,
            "conversations": conversations_total or 0,
            "messages": messages_total or 0,
            "documents": sum(docs_by_status.values()),
            "documents_ready": docs_by_status.get("ready", 0),
            "documents_failed": docs_by_status.get("failed", 0),
            "connected_data_sources": connected_ds or 0,
            "active_tenants_7d": active_tenants_7d or 0,
        },
        "documents_by_status": docs_by_status,
        "messages_per_day": messages_per_day,
        "signups_per_day": signups_per_day,
    }


async def _daily_series(db: AsyncSession, query) -> list[dict[str, Any]]:
    result = await db.execute(query)
    rows = []
    for day, count in result.all():
        rows.append({"date": str(day), "count": count})
    return rows


async def get_tenant_stats(db: AsyncSession, tenant_id: uuid.UUID) -> dict[str, int]:
    users = await db.scalar(select(func.count()).select_from(User).where(User.tenant_id == tenant_id))
    conversations = await db.scalar(
        select(func.count()).select_from(Conversation).where(Conversation.tenant_id == tenant_id)
    )
    messages = await db.scalar(
        select(func.count())
        .select_from(Message)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .where(Conversation.tenant_id == tenant_id)
    )
    docs_total = await db.scalar(
        select(func.count())
        .select_from(Document)
        .join(Collection, Document.collection_id == Collection.id)
        .where(Collection.tenant_id == tenant_id)
    )
    return {
        "users": users or 0,
        "conversations": conversations or 0,
        "messages": messages or 0,
        "documents": docs_total or 0,
    }
