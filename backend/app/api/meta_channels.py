import base64
import hashlib
import hmac
import json
import logging
import secrets
import uuid
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DashboardTenantDep, PlatformAdminDep, get_current_user, get_tenant_from_user
from app.config import settings
from app.core.meta.graph_client import MetaGraphClient
from app.core.meta.oauth_state import create_oauth_state, parse_oauth_state
from app.database import get_db
from app.models import MetaChannelType, Tenant, User
from app.services.meta_channel_service import MetaChannelService
from app.services.meta_channel_store import (
    connection_to_public,
    disconnect_channel,
    get_channel_settings,
    get_connection_by_channel,
    list_tenant_connections,
    save_channel_settings,
)
from app.core.meta.tenant_app_config import (
    get_meta_app_credentials,
    meta_app_config_public,
    save_meta_app_config,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["meta-channels"])


class PageConnectBody(BaseModel):
    page_id: str
    page_name: str | None = None
    page_access_token: str | None = None
    ig_account_id: str | None = None
    expires_in: int | None = None


class WhatsAppExchangeBody(BaseModel):
    code: str
    waba_id: str | None = None
    phone_number_id: str | None = None
    display_phone_number: str | None = None
    redirect_uri: str | None = None


class DisconnectBody(BaseModel):
    channel: str


class ChannelSettingsBody(BaseModel):
    enabled: bool | None = None
    welcome_message: str | None = None
    handoff_keywords: list[str] | None = None
    max_reply_chars: int | None = None


class MetaAppConfigBody(BaseModel):
    app_id: str | None = None
    app_secret: str | None = None
    verify_token: str | None = None
    fb_login_config_id: str | None = None
    wa_embedded_signup_config_id: str | None = None


def _channels_payload(connections: list, tenant: Tenant) -> dict[str, Any]:
    by_channel = {c.channel.value: connection_to_public(c) for c in connections}
    return {
        "connections": by_channel,
        "settings": get_channel_settings(tenant),
        "meta_config": meta_app_config_public(tenant),
    }


@router.get("/meta/setup-info")
async def meta_setup_info():
    """Values to paste into Meta App Dashboard (developers.facebook.com)."""
    configured = bool(settings.meta_app_id and settings.meta_app_secret)
    return {
        "meta_channels_enabled": settings.meta_channels_enabled,
        "app_configured": configured,
        "webhook_callback_url": settings.meta_webhook_public_url,
        "webhook_verify_token": settings.meta_verify_token or "(set META_VERIFY_TOKEN)",
        "data_deletion_callback_url": settings.meta_data_deletion_public_url,
        "oauth_redirect_uri": settings.meta_oauth_redirect,
        "privacy_policy_url": f"{settings.platform_url or settings.site_url}/privacy",
        "dashboard_steps": [
            "developers.facebook.com → Your App → Webhooks → Callback URL + Verify Token",
            "Subscribe: messages (Messenger, Instagram, WhatsApp)",
            "Settings → Basic → Data Deletion Callback URL",
            "Facebook Login for Business → Configurations → copy config IDs",
            "App Review → request pages_messaging, instagram_manage_messages, whatsapp_*",
            "WhatsApp → become Tech Provider + Access Verification",
        ],
        "local_note": (
            "Meta cannot reach localhost. Use ngrok/cloudflared tunnel to port 8001 "
            "and set API_PUBLIC_URL to the public HTTPS URL, then restart API."
            if "localhost" in settings.meta_webhook_public_url
            else None
        ),
    }


@router.put("/dashboard/meta-channels/app-config")
async def put_meta_app_config(
    body: MetaAppConfigBody,
    tenant: Tenant = DashboardTenantDep,
    db: AsyncSession = Depends(get_db),
):
    if not settings.meta_channels_enabled:
        raise HTTPException(status_code=400, detail="Meta channels are disabled")
    updated = save_meta_app_config(tenant, body.model_dump(exclude_none=True))
    await db.commit()
    return {"meta_config": updated}


@router.put("/platform/tenants/{tenant_id}/meta-channels/app-config")
async def platform_put_meta_app_config(
    tenant_id: uuid.UUID,
    body: MetaAppConfigBody,
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    from app.api.platform import get_tenant_for_platform_admin

    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    updated = save_meta_app_config(tenant, body.model_dump(exclude_none=True))
    await db.commit()
    return {"meta_config": updated}


@router.get("/dashboard/meta-channels")
async def get_meta_channels(
    tenant: Tenant = DashboardTenantDep,
    db: AsyncSession = Depends(get_db),
):
    connections = await list_tenant_connections(db, tenant.id)
    return _channels_payload(connections, tenant)


@router.put("/dashboard/meta-channels/settings")
async def put_meta_channel_settings(
    body: ChannelSettingsBody,
    tenant: Tenant = DashboardTenantDep,
    db: AsyncSession = Depends(get_db),
):
    updated = save_channel_settings(tenant, body.model_dump(exclude_none=True))
    await db.commit()
    return {"settings": updated}


@router.get("/dashboard/meta-channels/pending-pages")
async def get_pending_pages(
    tenant: Tenant = DashboardTenantDep,
    db: AsyncSession = Depends(get_db),
):
    pending = (tenant.settings or {}).get("meta_oauth_pending_pages")
    if not pending:
        return {"pages": []}
    return pending


@router.post("/dashboard/meta-channels/connect-page")
async def connect_page(
    body: PageConnectBody,
    tenant: Tenant = DashboardTenantDep,
    db: AsyncSession = Depends(get_db),
):
    if not settings.meta_channels_enabled:
        raise HTTPException(status_code=400, detail="Meta channels are disabled")
    page_name = body.page_name
    page_token = body.page_access_token
    ig_account_id = body.ig_account_id
    expires_in = body.expires_in

    pending = (tenant.settings or {}).get("meta_oauth_pending_pages")
    if pending and not page_token:
        for p in pending.get("pages") or []:
            if str(p.get("id")) == body.page_id:
                page_name = page_name or p.get("name") or "Facebook Page"
                page_token = p.get("access_token")
                ig_account_id = ig_account_id or p.get("ig_account_id")
                expires_in = expires_in or pending.get("expires_in")
                break

    if not page_token or not page_name:
        raise HTTPException(status_code=400, detail="Page token required")

    service = MetaChannelService(db, tenant)
    result = await service.connect_page(
        tenant,
        page_id=body.page_id,
        page_name=page_name,
        page_token=page_token,
        ig_account_id=ig_account_id,
        expires_in=expires_in,
    )
    await db.refresh(tenant)
    settings_dict = dict(tenant.settings or {})
    settings_dict.pop("meta_oauth_pending_pages", None)
    tenant.settings = settings_dict
    await db.commit()
    return result


@router.post("/dashboard/meta-channels/disconnect")
async def disconnect_meta_channel(
    body: DisconnectBody,
    tenant: Tenant = DashboardTenantDep,
    db: AsyncSession = Depends(get_db),
):
    try:
        channel = MetaChannelType(body.channel)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid channel")
    conn = await get_connection_by_channel(db, tenant.id, channel)
    if not conn:
        raise HTTPException(status_code=404, detail="Channel not connected")
    await disconnect_channel(db, conn)
    await db.commit()
    return {"ok": True}


def _meta_oauth_start_url(tenant: Tenant, user: User) -> str:
    creds = get_meta_app_credentials(tenant)
    if not creds:
        raise HTTPException(
            status_code=400,
            detail="Meta app not configured. Add your App ID and App Secret in Channels settings.",
        )
    state = create_oauth_state(tenant.id, user.id, flow="pages")
    return MetaGraphClient(creds).oauth_start_url(state)


@router.get("/dashboard/meta-channels/oauth-start-url")
async def dashboard_meta_oauth_start_url(
    user: User = Depends(get_current_user),
    tenant: Tenant = DashboardTenantDep,
):
    return {"url": _meta_oauth_start_url(tenant, user)}


@router.get("/platform/tenants/{tenant_id}/meta-channels/oauth-start-url")
async def platform_meta_oauth_start_url(
    tenant_id: uuid.UUID,
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    from app.api.platform import get_tenant_for_platform_admin

    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    return {"url": _meta_oauth_start_url(tenant, admin)}


@router.get("/meta/oauth/start")
async def meta_oauth_start(
    user: User = Depends(get_current_user),
    tenant: Tenant = Depends(get_tenant_from_user),
):
    """Legacy browser redirect; prefer /dashboard/meta-channels/oauth-start-url from the UI."""
    return RedirectResponse(_meta_oauth_start_url(tenant, user))


@router.get("/meta/oauth/callback")
async def meta_oauth_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    redirect_base = (settings.platform_url or settings.site_url).rstrip("/")
    channels_url = f"{redirect_base}/app/channels"

    if error or not code or not state:
        return RedirectResponse(f"{channels_url}?meta_error={error or 'oauth_failed'}")

    try:
        state_data = parse_oauth_state(state)
        tenant_id = UUID(state_data["tenant_id"])
    except (ValueError, KeyError):
        return RedirectResponse(f"{channels_url}?meta_error=invalid_state")

    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        return RedirectResponse(f"{channels_url}?meta_error=tenant_not_found")

    service = MetaChannelService(db, tenant)
    try:
        data = await service.exchange_oauth_code(tenant, code)
    except Exception as e:
        logger.exception("OAuth exchange failed")
        return RedirectResponse(f"{channels_url}?meta_error={str(e)[:80]}")

    pages = data.get("pages") or []
    if not pages:
        return RedirectResponse(f"{channels_url}?meta_error=no_pages")

    if len(pages) == 1:
        page = pages[0]
        ig = (page.get("instagram_business_account") or {}).get("id")
        await service.connect_page(
            tenant,
            page_id=str(page["id"]),
            page_name=page.get("name", "Facebook Page"),
            page_token=page["access_token"],
            ig_account_id=str(ig) if ig else None,
            expires_in=data.get("expires_in"),
        )
        return RedirectResponse(f"{channels_url}?meta_connected=1")

    settings_dict = dict(tenant.settings or {})
    settings_dict["meta_oauth_pending_pages"] = {
        "pages": [
            {
                "id": str(p["id"]),
                "name": p.get("name"),
                "access_token": p["access_token"],
                "ig_account_id": str((p.get("instagram_business_account") or {}).get("id") or "") or None,
            }
            for p in pages
        ],
        "expires_in": data.get("expires_in"),
    }
    tenant.settings = settings_dict
    await db.commit()
    return RedirectResponse(f"{channels_url}?meta_pick_page=1")


@router.post("/meta/whatsapp/exchange")
async def whatsapp_exchange(
    body: WhatsAppExchangeBody,
    tenant: Tenant = DashboardTenantDep,
    db: AsyncSession = Depends(get_db),
):
    if not settings.meta_channels_enabled:
        raise HTTPException(status_code=400, detail="Meta channels are disabled")
    service = MetaChannelService(db, tenant)
    try:
        token_data = await service.exchange_whatsapp_code(
            tenant, body.code, redirect_uri=body.redirect_uri
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    access_token = token_data["access_token"]
    waba_id = body.waba_id
    phone_number_id = body.phone_number_id
    display_name = body.display_phone_number or "WhatsApp"

    if waba_id and not phone_number_id:
        numbers = await service.graph.get_waba_phone_numbers(waba_id, access_token)
        if numbers:
            phone_number_id = str(numbers[0].get("id", ""))
            display_name = numbers[0].get("display_phone_number") or display_name

    if not waba_id or not phone_number_id:
        raise HTTPException(
            status_code=400,
            detail="waba_id and phone_number_id required (from Embedded Signup event)",
        )

    result = await service.connect_whatsapp(
        tenant,
        waba_id=waba_id,
        phone_number_id=phone_number_id,
        display_name=display_name,
        access_token=access_token,
        expires_in=token_data.get("expires_in"),
    )
    return result


@router.post("/meta/data-deletion")
async def meta_data_deletion(request: Request, db: AsyncSession = Depends(get_db)):
    form = await request.form()
    signed_request = form.get("signed_request")
    if not signed_request:
        raise HTTPException(status_code=400, detail="Missing signed_request")

    user_id = _parse_signed_request(str(signed_request), settings.meta_app_secret or settings.secret_key)
    code = secrets.token_urlsafe(16)
    status_url = f"{(settings.platform_url or settings.site_url).rstrip('/')}/data-deletion/{code}"
    logger.info("Meta data deletion request for user %s code=%s", user_id, code)
    return {"url": status_url, "confirmation_code": code}


def _parse_signed_request(signed_request: str, secret: str) -> str:
    encoded_sig, payload = signed_request.split(".", 1)
    sig = base64.urlsafe_b64decode(_pad_b64(encoded_sig))
    data = json.loads(base64.urlsafe_b64decode(_pad_b64(payload)).decode())
    expected = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(sig, expected):
        raise HTTPException(status_code=403, detail="Invalid signed_request")
    return str(data.get("user_id", ""))


def _pad_b64(s: str) -> str:
    return s + "=" * (-len(s) % 4)


# Platform admin mirror
@router.get("/platform/tenants/{tenant_id}/meta-channels")
async def platform_get_meta_channels(
    tenant_id: uuid.UUID,
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    from app.api.platform import get_tenant_for_platform_admin

    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    connections = await list_tenant_connections(db, tenant.id)
    return _channels_payload(connections, tenant)


@router.put("/platform/tenants/{tenant_id}/meta-channels/settings")
async def platform_put_meta_settings(
    tenant_id: uuid.UUID,
    body: ChannelSettingsBody,
    admin: User = PlatformAdminDep,
    db: AsyncSession = Depends(get_db),
):
    from app.api.platform import get_tenant_for_platform_admin

    tenant = await get_tenant_for_platform_admin(db, tenant_id)
    updated = save_channel_settings(tenant, body.model_dump(exclude_none=True))
    await db.commit()
    return {"settings": updated}
