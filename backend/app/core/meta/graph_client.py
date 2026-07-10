import logging
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import settings
from app.core.meta.tenant_app_config import MetaAppCredentials

logger = logging.getLogger(__name__)

FB_SCOPES = ",".join(
    [
        "pages_show_list",
        "pages_messaging",
        "pages_manage_metadata",
        "pages_read_engagement",
        "instagram_basic",
        "instagram_manage_messages",
        "business_management",
    ]
)


class MetaGraphClient:
    def __init__(self, creds: MetaAppCredentials | None = None) -> None:
        self.creds = creds or MetaAppCredentials.from_settings()
        self.base = f"https://graph.facebook.com/{self.creds.graph_version}"

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.get(f"{self.base}{path}", params=params or {})
            res.raise_for_status()
            return res.json()

    async def _post(self, path: str, *, params: dict[str, Any] | None = None, json_body: dict | None = None) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.post(f"{self.base}{path}", params=params or {}, json=json_body)
            if res.status_code >= 400:
                logger.warning("Meta API error %s %s: %s", res.status_code, path, res.text)
                res.raise_for_status()
            return res.json()

    def oauth_start_url(self, state: str) -> str:
        params: dict[str, str] = {
            "client_id": self.creds.app_id,
            "redirect_uri": self.creds.oauth_redirect,
            "state": state,
            "response_type": "code",
        }
        if self.creds.fb_login_config_id:
            params["config_id"] = self.creds.fb_login_config_id
        else:
            params["scope"] = FB_SCOPES
        return f"https://www.facebook.com/{self.creds.graph_version}/dialog/oauth?{urlencode(params)}"

    async def exchange_code(self, code: str, redirect_uri: str | None = None) -> dict[str, Any]:
        redirect = redirect_uri or self.creds.oauth_redirect
        return await self._get(
            "/oauth/access_token",
            {
                "client_id": self.creds.app_id,
                "client_secret": self.creds.app_secret,
                "redirect_uri": redirect,
                "code": code,
            },
        )

    async def get_long_lived_user_token(self, short_token: str) -> dict[str, Any]:
        return await self._get(
            "/oauth/access_token",
            {
                "grant_type": "fb_exchange_token",
                "client_id": self.creds.app_id,
                "client_secret": self.creds.app_secret,
                "fb_exchange_token": short_token,
            },
        )

    async def get_user_pages(self, user_token: str) -> list[dict[str, Any]]:
        data = await self._get(
            "/me/accounts",
            {
                "access_token": user_token,
                "fields": "id,name,access_token,instagram_business_account",
            },
        )
        return data.get("data") or []

    async def subscribe_page_webhooks(self, page_id: str, page_token: str) -> dict[str, Any]:
        return await self._post(
            f"/{page_id}/subscribed_apps",
            params={
                "subscribed_fields": "messages,messaging_postbacks,messaging_referrals",
                "access_token": page_token,
            },
        )

    async def send_instagram_text(self, page_id: str, page_token: str, igsid: str, text: str) -> dict[str, Any]:
        return await self._post(
            f"/{page_id}/messages",
            params={"access_token": page_token},
            json_body={"recipient": {"id": igsid}, "message": {"text": text[:1000]}},
        )

    async def send_messenger_text(self, page_id: str, page_token: str, psid: str, text: str) -> dict[str, Any]:
        return await self._post(
            f"/{page_id}/messages",
            params={"access_token": page_token},
            json_body={
                "messaging_type": "RESPONSE",
                "recipient": {"id": psid},
                "message": {"text": text[:2000]},
            },
        )

    async def send_whatsapp_text(self, phone_number_id: str, token: str, wa_id: str, text: str) -> dict[str, Any]:
        return await self._post(
            f"/{phone_number_id}/messages",
            params={"access_token": token},
            json_body={
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": wa_id,
                "type": "text",
                "text": {"body": text[:4096]},
            },
        )

    async def send_typing_on(self, page_id: str, page_token: str, recipient_id: str) -> None:
        try:
            await self._post(
                f"/{page_id}/messages",
                params={"access_token": page_token},
                json_body={"recipient": {"id": recipient_id}, "sender_action": "typing_on"},
            )
        except Exception:
            logger.debug("typing_on failed", exc_info=True)

    async def get_waba_phone_numbers(self, waba_id: str, token: str) -> list[dict[str, Any]]:
        data = await self._get(
            f"/{waba_id}/phone_numbers",
            {"access_token": token},
        )
        return data.get("data") or []
