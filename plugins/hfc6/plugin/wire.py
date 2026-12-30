"""V5 Markdown and final budgets, transported by the official adapter's SDK."""
from __future__ import annotations

from .delivery import Owner, Receipt
from .display.card_limits import SAFE_CARD_JSON_BYTES, CardLimitExceeded, serialize_card_for_delivery
from .display.content_plan import plan_main_content, render_content_plan


def render_a2(text: str) -> str | None:
    """Only recover a verified pre-upgrade write with the identical original bytes."""
    if not text.strip() or len(text) > SAFE_CARD_JSON_BYTES:
        return None
    elements = render_content_plan(plan_main_content(text))
    if not elements:
        return None
    try:
        return serialize_card_for_delivery({
            "schema": "2.0",
            "config": {"update_multi": True},
            "body": {"elements": elements},
        })
    except CardLimitExceeded:
        return None


class CardWire:
    def __init__(self, adapter):
        self.adapter = adapter

    async def write(self, owner: Owner, payload: str, target: str, nonce: str) -> Receipt:
        from lark_oapi.api.im.v1 import PatchMessageRequest, PatchMessageRequestBody

        adapter = self.adapter
        if not adapter._client or adapter._app_id != owner.app:
            return Receipt("unknown")
        if target:
            body = PatchMessageRequestBody.builder().content(payload).build()
            request = PatchMessageRequest.builder().message_id(target).request_body(body).build()
            response = await adapter._run_blocking(adapter._client.im.v1.message.patch, request)
            if adapter._response_succeeded(response):
                return Receipt("confirmed", target)
            return Receipt("unknown")

        # Only a verified original message may be quoted. _send_raw_message
        # lets the caller reuse a stable UUID across an ambiguous create.
        response = await adapter._send_raw_message(
            chat_id=owner.chat, msg_type="interactive", payload=payload,
            reply_to=owner.anchor or owner.incoming, metadata={"thread_id": owner.thread}, uuid_value=nonce,
        )
        if adapter._response_succeeded(response):
            mid = adapter._extract_response_field(response, "message_id")
            if isinstance(mid, str) and mid.startswith("om_"):
                return Receipt("confirmed", mid)
        # Only explicit invalid-card errors prove there was no external write.
        if getattr(response, "code", None) == 230099:
            return Receipt("rejected")
        return Receipt("unknown")
