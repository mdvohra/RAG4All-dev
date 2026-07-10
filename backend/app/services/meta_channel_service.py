import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.conversation import get_or_create_conversation, save_message
from app.core.meta.graph_client import MetaGraphClient
from app.core.meta.payload_parser import InboundMessage
from app.core.meta.redis_state import is_duplicate_message, is_handoff, set_handoff
from app.core.meta.tenant_app_config import get_meta_app_credentials
from app.models import MetaChannelConnection, MetaChannelType, Tenant
from app.services.chat_orchestrator import ChatOrchestrator
from app.services.meta_channel_store import (
    get_access_token,
    get_channel_settings,
    resolve_connection_for_inbound,
    touch_last_event,
)
from app.services.meta_reply_service import collect_chat_reply, should_handoff, truncate_for_channel

logger = logging.getLogger(__name__)


class MetaChannelService:
    def __init__(self, db: AsyncSession, tenant: Tenant | None = None):
        self.db = db
        self.tenant = tenant
        creds = get_meta_app_credentials(tenant) if tenant else None
        self.graph = MetaGraphClient(creds) if creds else MetaGraphClient()

    async def handle_inbound(self, msg: InboundMessage) -> None:
        if not settings.meta_channels_enabled:
            return
        if msg.message_id and await is_duplicate_message(msg.message_id):
            return
        if await is_handoff(msg.channel, msg.external_user_id):
            return

        conn = await resolve_connection_for_inbound(self.db, msg.channel, msg.tenant_lookup_id)
        if not conn:
            logger.warning("No connection for %s lookup=%s", msg.channel, msg.tenant_lookup_id)
            return

        tenant = await self.db.get(Tenant, conn.tenant_id)
        if not tenant:
            return

        channel_settings = get_channel_settings(tenant)
        if not channel_settings.get("enabled", True):
            return

        touch_last_event(conn)

        user_text = msg.text or ""
        if msg.event_type == "story_mention":
            user_text = user_text or "[story mention]"
        elif msg.event_type == "story_reply" and not user_text:
            user_text = "[story reply]"
        elif msg.event_type == "media" and not user_text:
            user_text = "[media message]"

        if not user_text and msg.event_type not in ("story_mention", "media"):
            return

        session_id = self._session_id(msg)
        conv = await get_or_create_conversation(
            self.db,
            tenant.id,
            session_id,
            user_id=msg.external_user_id,
        )
        conv.metadata_ = {
            **(conv.metadata_ or {}),
            "channel": msg.channel,
            "external_user_id": msg.external_user_id,
        }

        await save_message(self.db, conv.id, "user", user_text)

        handoff_kws = channel_settings.get("handoff_keywords") or []
        if should_handoff(user_text, handoff_kws):
            await self._send_handoff(conn, msg)
            await set_handoff(msg.channel, msg.external_user_id)
            await self.db.commit()
            return

        orchestrator = ChatOrchestrator(self.db, tenant)
        reply, _confidence = await collect_chat_reply(orchestrator, conv, user_text)
        if should_handoff(reply, handoff_kws):
            await self._send_handoff(conn, msg)
            await set_handoff(msg.channel, msg.external_user_id)
            await self.db.commit()
            return

        max_chars = int(channel_settings.get("max_reply_chars") or 900)
        reply = truncate_for_channel(reply.replace("[HANDOFF]", "").strip(), msg.channel, max_chars)
        if not reply:
            reply = "Thanks for your message. How can I help you today?"

        await self._send_reply(conn, msg, reply)
        await save_message(self.db, conv.id, "assistant", reply)
        await self.db.commit()

    async def process_webhook_payload(self, body: dict[str, Any]) -> None:
        from app.core.meta.payload_parser import parse_webhook_payload

        tasks = []
        for msg in parse_webhook_payload(body):
            tasks.append(self.handle_inbound(msg))
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    def _session_id(self, msg: InboundMessage) -> str:
        if msg.channel == "instagram":
            return f"meta:ig:{msg.external_user_id}"
        if msg.channel == "messenger":
            return f"meta:fb:{msg.external_user_id}"
        return f"meta:wa:{msg.tenant_lookup_id}:{msg.external_user_id}"

    async def _send_handoff(self, conn: MetaChannelConnection, msg: InboundMessage) -> None:
        text = (
            "Let me connect you with a team member who can help! "
            "Someone will reply as soon as possible."
        )
        await self._send_reply(conn, msg, text)

    async def _send_reply(self, conn: MetaChannelConnection, msg: InboundMessage, text: str) -> None:
        token = get_access_token(conn)
        try:
            if msg.channel == "instagram":
                if conn.page_id:
                    await self.graph.send_typing_on(conn.page_id, token, msg.external_user_id)
                    await self.graph.send_instagram_text(conn.page_id, token, msg.external_user_id, text)
            elif msg.channel == "messenger":
                if conn.page_id:
                    await self.graph.send_messenger_text(conn.page_id, token, msg.external_user_id, text)
            elif msg.channel == "whatsapp":
                if conn.phone_number_id:
                    await self.graph.send_whatsapp_text(
                        conn.phone_number_id, token, msg.external_user_id, text
                    )
        except Exception as e:
            conn.last_error = str(e)
            logger.exception("Failed to send %s reply", msg.channel)

    async def connect_page(
        self,
        tenant: Tenant,
        *,
        page_id: str,
        page_name: str,
        page_token: str,
        ig_account_id: str | None,
        expires_in: int | None = None,
    ) -> dict[str, Any]:
        from app.services.meta_channel_store import upsert_page_connections

        subscribed = False
        try:
            await self.graph.subscribe_page_webhooks(page_id, page_token)
            subscribed = True
        except Exception as e:
            logger.warning("Page webhook subscribe failed: %s", e)

        token_expires_at = None
        if expires_in:
            token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

        messenger, instagram = await upsert_page_connections(
            self.db,
            tenant,
            page_id=page_id,
            page_name=page_name,
            page_token=page_token,
            ig_account_id=ig_account_id,
            webhook_subscribed=subscribed,
            token_expires_at=token_expires_at,
        )
        await self.db.commit()
        return {
            "messenger_id": str(messenger.id),
            "instagram_id": str(instagram.id) if instagram else None,
            "webhook_subscribed": subscribed,
        }

    async def connect_whatsapp(
        self,
        tenant: Tenant,
        *,
        waba_id: str,
        phone_number_id: str,
        display_name: str,
        access_token: str,
        expires_in: int | None = None,
    ) -> dict[str, Any]:
        from app.services.meta_channel_store import upsert_whatsapp_connection

        token_expires_at = None
        if expires_in:
            token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

        conn = await upsert_whatsapp_connection(
            self.db,
            tenant,
            waba_id=waba_id,
            phone_number_id=phone_number_id,
            display_name=display_name,
            access_token=access_token,
            token_expires_at=token_expires_at,
        )
        await self.db.commit()
        return {"whatsapp_id": str(conn.id)}

    async def exchange_oauth_code(self, tenant: Tenant, code: str) -> dict[str, Any]:
        creds = get_meta_app_credentials(tenant)
        if not creds:
            raise ValueError("Meta app not configured")
        graph = MetaGraphClient(creds)
        token_data = await graph.exchange_code(code)
        access_token = token_data.get("access_token")
        if not access_token:
            raise ValueError("No access token in OAuth response")
        try:
            long = await graph.get_long_lived_user_token(access_token)
            access_token = long.get("access_token", access_token)
            expires_in = long.get("expires_in")
        except Exception:
            expires_in = token_data.get("expires_in")
        pages = await graph.get_user_pages(access_token)
        return {"access_token": access_token, "expires_in": expires_in, "pages": pages}

    async def exchange_whatsapp_code(
        self, tenant: Tenant, code: str, redirect_uri: str | None = None
    ) -> dict[str, Any]:
        creds = get_meta_app_credentials(tenant)
        if not creds:
            raise ValueError("Meta app not configured")
        graph = MetaGraphClient(creds)
        token_data = await graph.exchange_code(code, redirect_uri=redirect_uri)
        access_token = token_data.get("access_token")
        if not access_token:
            raise ValueError("No access token in WhatsApp exchange response")
        return {
            "access_token": access_token,
            "expires_in": token_data.get("expires_in"),
        }
