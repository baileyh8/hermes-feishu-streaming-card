"""V5 Markdown and final budgets, transported by the official adapter's SDK."""
from __future__ import annotations

import asyncio
import json
from uuid import UUID, uuid5

from .display.message_navigation import navigation_from_response, with_continuation_navigation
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

    async def navigation(self, owner: Owner, mid: str):
        """One optional lookup by confirmed ID, never search a conversation."""
        adapter = self.adapter
        try:
            if adapter._app_id != owner.app or not mid.startswith("om_"):
                return None
            request = adapter._build_get_message_request(mid)
            response = await asyncio.wait_for(
                adapter._run_blocking(adapter._client.im.v1.message.get, request), timeout=1.5)
            if not adapter._response_succeeded(response):
                return None
            item, = response.data.items
            if (item.message_id != mid or item.chat_id != owner.chat or item.deleted is not False
                    or (item.thread_id or "") != owner.thread or item.msg_type != "interactive"):
                return None
            data = {k: getattr(item, k, None) for k in (
                "message_id", "chat_id", "message_position", "thread_id", "thread_message_position")}
            base = {"lark": "https://open.larksuite.com", "feishu": "https://open.feishu.cn"}
            return navigation_from_response(data, api_base_url=base.get(adapter._domain_name, ""),
                                            chat_id=owner.chat, thread_id=owner.thread or None)
        except Exception:
            # Missing permission, unsupported fields and timeout leave the confirmed cards intact.
            return None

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
                data = {k: adapter._extract_response_field(response, k) for k in (
                    "message_id", "message_app_link", "chat_id", "message_position",
                    "thread_id", "thread_message_position")}
                brand = getattr(adapter, "_domain_name", "")
                base = {"lark": "https://open.larksuite.com", "feishu": "https://open.feishu.cn"}
                link = navigation_from_response(data, api_base_url=base.get(brand, ""),
                                                chat_id=owner.chat, thread_id=owner.thread or None)
                return Receipt("confirmed", mid, link)
        # Only explicit invalid-card errors prove there was no external write.
        if getattr(response, "code", None) == 230099:
            return Receipt("rejected")
        return Receipt("unknown")


async def send_pages(write, owner, payload, target, nonce, accepted, *, lookup=None):
    """The whole final is one obligation. Never switch carriers after page one."""
    if not payload.startswith("["):
        return await write(owner, payload, target, nonce)
    pages = json.loads(payload)
    if not 2 <= len(pages) <= 5:
        return Receipt("unknown")
    for i, page in enumerate(pages):
        if i in accepted:
            continue
        key = str(uuid5(UUID(nonce), str(i))) if i else nonce
        result = await write(owner, page, "" if i else target, key)
        if result.state != "confirmed" or not result.message_id:
            return result if not i else Receipt("unknown")
        if (not i and target and result.message_id != target
                or any(r.message_id == result.message_id for r in accepted.values())):
            return Receipt("unknown")
        accepted[i] = result
    # Navigation is optional and cannot change an acknowledged delivery.
    for i in range(len(pages) - 1):
        following = accepted[i + 1]
        try:
            navigation = following.navigation
            if navigation is None and lookup:
                navigation = await lookup(owner, following.message_id)
            if navigation is None:
                continue
            card = json.loads(pages[i])
            linked = with_continuation_navigation(card, navigation,
                                                  message_id=following.message_id, chat_id=owner.chat)
            if linked is not card:
                key = str(uuid5(UUID(nonce), str(i))) if i else nonce
                await write(owner, serialize_card_for_delivery(linked), accepted[i].message_id, key)
        except Exception:
            continue
    return accepted[0]
