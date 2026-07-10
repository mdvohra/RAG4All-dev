import hashlib
import hmac
import json

import pytest

from app.core.meta.oauth_state import create_oauth_state, parse_oauth_state
from app.core.meta.payload_parser import parse_webhook_payload
from app.core.meta.webhook_verify import verify_hub_signature
from app.services.meta_reply_service import should_handoff, truncate_for_channel
from uuid import uuid4


def test_verify_hub_signature_valid():
    secret = "test_secret"
    body = b'{"object":"page"}'
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert verify_hub_signature(body, sig, secret)


def test_verify_hub_signature_invalid():
    assert not verify_hub_signature(b"{}", "sha256=bad", "secret")


def test_parse_instagram_text():
    body = {
        "object": "instagram",
        "entry": [{
            "id": "IG123",
            "messaging": [{
                "sender": {"id": "USER1"},
                "message": {"mid": "m1", "text": "Hello"},
            }],
        }],
    }
    msgs = list(parse_webhook_payload(body))
    assert len(msgs) == 1
    assert msgs[0].channel == "instagram"
    assert msgs[0].text == "Hello"
    assert msgs[0].tenant_lookup_id == "IG123"


def test_parse_instagram_skips_echo():
    body = {
        "object": "instagram",
        "entry": [{
            "id": "IG123",
            "messaging": [{
                "sender": {"id": "USER1"},
                "message": {"mid": "m1", "text": "Hi", "is_echo": True},
            }],
        }],
    }
    assert list(parse_webhook_payload(body)) == []


def test_parse_story_mention():
    body = {
        "object": "instagram",
        "entry": [{
            "id": "IG123",
            "messaging": [{
                "sender": {"id": "USER1"},
                "message": {
                    "mid": "m2",
                    "attachments": [{"type": "story_mention", "payload": {"url": "https://example.com"}}],
                },
            }],
        }],
    }
    msgs = list(parse_webhook_payload(body))
    assert msgs[0].event_type == "story_mention"


def test_parse_messenger_page():
    body = {
        "object": "page",
        "entry": [{
            "id": "PAGE1",
            "messaging": [{
                "sender": {"id": "PSID1"},
                "message": {"mid": "m3", "text": "Hey"},
            }],
        }],
    }
    msgs = list(parse_webhook_payload(body))
    assert msgs[0].channel == "messenger"
    assert msgs[0].external_user_id == "PSID1"


def test_parse_whatsapp_nested():
    body = {
        "object": "whatsapp_business_account",
        "entry": [{
            "id": "WABA1",
            "changes": [{
                "field": "messages",
                "value": {
                    "metadata": {"phone_number_id": "PHONE1"},
                    "messages": [{
                        "from": "15551234567",
                        "id": "wamid.abc",
                        "type": "text",
                        "text": {"body": "Order status?"},
                    }],
                },
            }],
        }],
    }
    msgs = list(parse_webhook_payload(body))
    assert msgs[0].channel == "whatsapp"
    assert msgs[0].tenant_lookup_id == "PHONE1"
    assert msgs[0].text == "Order status?"


def test_oauth_state_roundtrip():
    tenant_id = uuid4()
    user_id = uuid4()
    state = create_oauth_state(tenant_id, user_id)
    parsed = parse_oauth_state(state)
    assert parsed["tenant_id"] == str(tenant_id)
    assert parsed["flow"] == "pages"


def test_should_handoff():
    assert should_handoff("I need a human", ["human"])
    assert should_handoff("ok", ["human"]) is False


def test_truncate_for_channel():
    long_text = "x" * 2000
    assert len(truncate_for_channel(long_text, "instagram", 900)) <= 1004
