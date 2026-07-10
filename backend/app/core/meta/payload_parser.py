from dataclasses import dataclass
from typing import Any, Iterator, Literal


@dataclass
class InboundMessage:
    channel: Literal["instagram", "messenger", "whatsapp"]
    tenant_lookup_id: str
    external_user_id: str
    message_id: str
    text: str | None
    event_type: str
    raw: dict[str, Any]


def _parse_messaging_event(
    channel: Literal["instagram", "messenger"],
    tenant_lookup_id: str,
    event: dict[str, Any],
) -> InboundMessage | None:
    if event.get("reaction"):
        return None

    if postback := event.get("postback"):
        sender_id = str(event.get("sender", {}).get("id", ""))
        return InboundMessage(
            channel=channel,
            tenant_lookup_id=tenant_lookup_id,
            external_user_id=sender_id,
            message_id=str(postback.get("mid", "")),
            text=postback.get("title") or postback.get("payload"),
            event_type="postback",
            raw=event,
        )

    message = event.get("message")
    if not message:
        return None

    if message.get("is_echo"):
        return None

    sender_id = str(event.get("sender", {}).get("id", ""))
    mid = str(message.get("mid", ""))

    if message.get("reply_to", {}).get("story"):
        return InboundMessage(
            channel=channel,
            tenant_lookup_id=tenant_lookup_id,
            external_user_id=sender_id,
            message_id=mid,
            text=message.get("text"),
            event_type="story_reply",
            raw=event,
        )

    attachments = message.get("attachments") or []
    for att in attachments:
        if att.get("type") == "story_mention":
            return InboundMessage(
                channel=channel,
                tenant_lookup_id=tenant_lookup_id,
                external_user_id=sender_id,
                message_id=mid,
                text=None,
                event_type="story_mention",
                raw=event,
            )

    if attachments and not message.get("text"):
        return InboundMessage(
            channel=channel,
            tenant_lookup_id=tenant_lookup_id,
            external_user_id=sender_id,
            message_id=mid,
            text=None,
            event_type="media",
            raw=event,
        )

    text = message.get("text")
    if not text:
        return None

    return InboundMessage(
        channel=channel,
        tenant_lookup_id=tenant_lookup_id,
        external_user_id=sender_id,
        message_id=mid,
        text=text,
        event_type="text",
        raw=event,
    )


def parse_webhook_payload(body: dict[str, Any]) -> Iterator[InboundMessage]:
    obj = body.get("object")

    if obj in ("instagram", "page"):
        channel: Literal["instagram", "messenger"] = "instagram" if obj == "instagram" else "messenger"
        for entry in body.get("entry") or []:
            tenant_lookup_id = str(entry.get("id", ""))
            for event in entry.get("messaging") or []:
                msg = _parse_messaging_event(channel, tenant_lookup_id, event)
                if msg:
                    yield msg
        return

    if obj == "whatsapp_business_account":
        for entry in body.get("entry") or []:
            waba_id = str(entry.get("id", ""))
            for change in entry.get("changes") or []:
                if change.get("field") != "messages":
                    continue
                value = change.get("value") or {}
                metadata = value.get("metadata") or {}
                phone_number_id = str(metadata.get("phone_number_id", ""))
                for message in value.get("messages") or []:
                    msg_type = message.get("type", "text")
                    text = None
                    if msg_type == "text":
                        text = (message.get("text") or {}).get("body")
                    yield InboundMessage(
                        channel="whatsapp",
                        tenant_lookup_id=phone_number_id or waba_id,
                        external_user_id=str(message.get("from", "")),
                        message_id=str(message.get("id", "")),
                        text=text,
                        event_type=msg_type if msg_type != "text" else "text",
                        raw=message,
                    )
