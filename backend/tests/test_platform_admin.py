"""Platform admin auth and API access tests."""

import os
import uuid

import httpx
import pytest

from app.core.jwt_tokens import create_access_token, decode_access_token


def test_jwt_includes_platform_admin_claim():
    token = create_access_token("user-id", "tenant-id", is_platform_admin=True)
    payload = decode_access_token(token)
    assert payload["sub"] == "user-id"
    assert payload["tenant_id"] == "tenant-id"
    assert payload["is_platform_admin"] is True


def test_jwt_default_not_platform_admin():
    token = create_access_token(str(uuid.uuid4()), str(uuid.uuid4()))
    payload = decode_access_token(token)
    assert payload.get("is_platform_admin") is False


@pytest.mark.integration
def test_platform_stats_requires_admin():
    api_base = os.getenv("TEST_API_URL", "http://localhost:8001")
    try:
        health = httpx.get(f"{api_base}/v1/health", timeout=2.0)
    except httpx.RequestError:
        pytest.skip("API not running")
    if not health.is_success:
        pytest.skip("API not running")

    email = f"user_{os.getpid()}@test.local"
    signup = httpx.post(
        f"{api_base}/v1/auth/signup",
        json={"email": email, "password": "password123", "org_name": "Test Org"},
        timeout=30.0,
    )
    if signup.status_code == 400 and "multi_tenant" in signup.text:
        pytest.skip("API not in multi_tenant mode")
    assert signup.status_code == 200
    token = signup.json()["access_token"]

    denied = httpx.get(
        f"{api_base}/v1/platform/stats",
        headers={"Authorization": f"Bearer {token}"},
        timeout=10.0,
    )
    assert denied.status_code == 403


@pytest.mark.integration
def test_platform_admin_login():
    api_base = os.getenv("TEST_API_URL", "http://localhost:8001")
    admin_email = os.getenv("PLATFORM_ADMIN_EMAIL", "admin@rag4all.local")
    admin_password = os.getenv("PLATFORM_ADMIN_PASSWORD", "change-me-in-production")

    try:
        health = httpx.get(f"{api_base}/v1/health", timeout=2.0)
    except httpx.RequestError:
        pytest.skip("API not running")
    if not health.is_success:
        pytest.skip("API not running")

    login = httpx.post(
        f"{api_base}/v1/auth/login",
        json={"email": admin_email, "password": admin_password},
        timeout=10.0,
    )
    if login.status_code == 400 and "multi_tenant" in login.text:
        pytest.skip("API not in multi_tenant mode")
    if login.status_code == 401:
        pytest.skip("Platform admin not seeded")
    assert login.status_code == 200
    data = login.json()
    assert data.get("is_platform_admin") is True

    stats = httpx.get(
        f"{api_base}/v1/platform/stats",
        headers={"Authorization": f"Bearer {data['access_token']}"},
        timeout=10.0,
    )
    assert stats.status_code == 200
    body = stats.json()
    assert "totals" in body
    assert "tenants" in body["totals"]


@pytest.mark.integration
def test_signup_blocked_for_admin_email():
    api_base = os.getenv("TEST_API_URL", "http://localhost:8001")
    admin_email = os.getenv("PLATFORM_ADMIN_EMAIL", "admin@rag4all.local")

    try:
        health = httpx.get(f"{api_base}/v1/health", timeout=2.0)
    except httpx.RequestError:
        pytest.skip("API not running")
    if not health.is_success:
        pytest.skip("API not running")

    signup = httpx.post(
        f"{api_base}/v1/auth/signup",
        json={"email": admin_email, "password": "password123", "org_name": "Evil"},
        timeout=10.0,
    )
    if signup.status_code == 400 and "multi_tenant" in signup.text:
        pytest.skip("API not in multi_tenant mode")
    assert signup.status_code == 400
