"""Per-tenant Meta app credentials (stored in tenant.settings, encrypted secret)."""

from dataclasses import dataclass
from typing import Any

from app.config import settings
from app.core.encryption import decrypt_value, encrypt_value
from app.models import Tenant


@dataclass(frozen=True)
class MetaAppCredentials:
    app_id: str
    app_secret: str
    verify_token: str
    fb_login_config_id: str
    wa_embedded_signup_config_id: str
    oauth_redirect: str
    graph_version: str

    @classmethod
    def from_settings(cls) -> "MetaAppCredentials":
        return cls(
            app_id=settings.meta_app_id,
            app_secret=settings.meta_app_secret,
            verify_token=settings.meta_verify_token,
            fb_login_config_id=settings.meta_fb_login_config_id,
            wa_embedded_signup_config_id=settings.meta_wa_embedded_signup_config_id,
            oauth_redirect=settings.meta_oauth_redirect,
            graph_version=settings.meta_graph_version,
        )


def _stored_config(tenant: Tenant) -> dict[str, Any]:
    return (tenant.settings or {}).get("meta_app_config") or {}


def get_meta_app_credentials(tenant: Tenant) -> MetaAppCredentials | None:
    stored = _stored_config(tenant)
    app_id = (stored.get("app_id") or settings.meta_app_id or "").strip()
    app_secret = ""
    if stored.get("app_secret_enc"):
        try:
            app_secret = decrypt_value(stored["app_secret_enc"])
        except Exception:
            app_secret = ""
    if not app_secret:
        app_secret = settings.meta_app_secret or ""

    if not app_id or not app_secret:
        return None

    verify_token = (stored.get("verify_token") or settings.meta_verify_token or "").strip()
    return MetaAppCredentials(
        app_id=app_id,
        app_secret=app_secret,
        verify_token=verify_token,
        fb_login_config_id=(
            stored.get("fb_login_config_id") or settings.meta_fb_login_config_id or ""
        ).strip(),
        wa_embedded_signup_config_id=(
            stored.get("wa_embedded_signup_config_id")
            or settings.meta_wa_embedded_signup_config_id
            or ""
        ).strip(),
        oauth_redirect=settings.meta_oauth_redirect,
        graph_version=settings.meta_graph_version,
    )


def meta_app_config_public(tenant: Tenant) -> dict[str, Any]:
    stored = _stored_config(tenant)
    creds = get_meta_app_credentials(tenant)
    verify_token = (stored.get("verify_token") or settings.meta_verify_token or "").strip()
    return {
        "enabled": settings.meta_channels_enabled,
        "app_id": (stored.get("app_id") or settings.meta_app_id or None) or None,
        "app_configured": creds is not None,
        "app_secret_set": bool(stored.get("app_secret_enc") or settings.meta_app_secret),
        "verify_token": verify_token or None,
        "fb_login_config_id": (
            stored.get("fb_login_config_id") or settings.meta_fb_login_config_id or None
        )
        or None,
        "wa_embedded_signup_config_id": (
            stored.get("wa_embedded_signup_config_id")
            or settings.meta_wa_embedded_signup_config_id
            or None
        )
        or None,
        "fb_sdk_version": settings.meta_fb_sdk_version,
        "webhook_callback_url": settings.meta_webhook_public_url,
        "data_deletion_callback_url": settings.meta_data_deletion_public_url,
        "oauth_redirect_uri": settings.meta_oauth_redirect,
    }


def save_meta_app_config(tenant: Tenant, body: dict[str, Any]) -> dict[str, Any]:
    settings_dict = dict(tenant.settings or {})
    current = dict(_stored_config(tenant))

    for key in ("app_id", "verify_token", "fb_login_config_id", "wa_embedded_signup_config_id"):
        if key in body and body[key] is not None:
            current[key] = str(body[key]).strip()

    if body.get("app_secret"):
        current["app_secret_enc"] = encrypt_value(str(body["app_secret"]).strip())

    if not current.get("verify_token"):
        import secrets

        current["verify_token"] = secrets.token_urlsafe(24)

    settings_dict["meta_app_config"] = current
    tenant.settings = settings_dict
    return meta_app_config_public(tenant)
