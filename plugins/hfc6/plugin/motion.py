"""One optional CardKit entity per delivery. IM and auth stay with the SDK."""
from __future__ import annotations

import json
import time
from uuid import UUID, uuid5

from .delivery import Receipt, valid_entity
from .display.card_limits import serialize_card_for_delivery
from .display.cardkit import CardKitTransport, Entity, _normalize_element_ids
from .display.delivery import FeishuAPIError


class Motion:
    def __init__(self, wire, owner, nonce):
        self.wire, self.owner, self.nonce = wire, owner, nonce
        self.transport = CardKitTransport(self)
        self.entity = self.frozen = None
        self.target = ""
        self.static = False
        self.pages = {}

    @classmethod
    def restore(cls, wire, owner, target, nonce, frozen):
        if not target.startswith("om_") or not valid_entity(frozen):
            raise ValueError("invalid CardKit destination")
        item = cls(wire, owner, nonce)
        item.target = target
        item.frozen = tuple(frozen)
        card_id, seq, streaming = frozen
        item.entity = Entity(card_id, {}, time.monotonic(), sequence=seq, streaming=streaming)
        item.transport.entities[target] = item.entity
        return item

    def freeze(self):
        if self.entity and self.target and not self.frozen:
            self.frozen = (self.entity.card_id, self.entity.sequence, self.entity.streaming)
        return self.frozen

    async def _tenant_token(self):
        # The SDK authenticates inside client.request. No token is handed to HFC.
        return None

    async def _request_json(self, method, path, *, token, json_body):
        from lark_oapi.core.enum import AccessTokenType, HttpMethod
        from lark_oapi.core.model import BaseRequest

        adapter = self.wire.adapter
        if adapter._app_id != self.owner.app:
            raise FeishuAPIError("app changed")
        request = BaseRequest()
        request.http_method = HttpMethod[method]
        request.uri = "/open-apis" + path
        request.token_types = {AccessTokenType.TENANT}
        request.body = json_body
        response = await adapter._run_blocking(adapter._client.request, request)
        if not adapter._response_succeeded(response):
            raise FeishuAPIError("CardKit refused operation", api_code=getattr(response, "code", None))
        return json.loads(response.raw.content) if method == "POST" else {}

    async def preview(self, owner, payload, target, nonce):
        if owner != self.owner or nonce != self.nonce or target != self.target or self.frozen:
            return Receipt("unknown")
        if not self.static and not self.entity and not target:
            try:
                card = _normalize_element_ids(json.loads(payload))
                card["config"]["streaming_mode"] = True
                result = await self._request_json("POST", "/cardkit/v1/cards", token=None,
                        json_body={"type": "card_json", "data": serialize_card_for_delivery(card)})
                ident = result["data"]["card_id"]
                if not valid_entity((ident, 0, True)):
                    raise ValueError("bad entity")
                self.entity = Entity(ident, card, time.monotonic())
            except Exception:
                # No IM send yet. Use ordinary patches for the entire turn.
                self.static = True
        if self.static:
            result = await self.wire.write(owner, payload, target, nonce)
            if result.state == "confirmed":
                self.target = result.message_id
            return result
        if not target:
            ref = json.dumps({"type": "card", "data": {"card_id": self.entity.card_id}})
            result = await self.wire.write(owner, ref, "", nonce)
            if result.state == "confirmed" and result.message_id:
                self.target = result.message_id
                self.transport.entities[self.target] = self.entity
            return result
        return await self._update(payload, True)

    async def finish(self, owner, payload, target, nonce):
        if owner != self.owner:
            return Receipt("unknown")
        if self.static or not self.entity:
            return await self.wire.write(owner, payload, target, nonce)
        if target and target == self.target and nonce == self.nonce:
            self.freeze()
            return await self._update(payload, False)
        if nonce != self.nonce:
            # A numbered continuation is a normal IM message. Only patch the
            # exact message acknowledged for that page of the current turn.
            if nonce not in {str(uuid5(UUID(self.nonce), str(i))) for i in range(1, 5)}:
                return Receipt("unknown")
            if target and target != self.pages.get(nonce):
                return Receipt("unknown")
            result = await self.wire.write(owner, payload, target, nonce)
            if not target and result.state == "confirmed" and result.message_id != self.target:
                self.pages[nonce] = result.message_id
            return result
        if not target and not self.target and nonce == self.nonce:
            return await self.preview(owner, payload, target, nonce)
        return Receipt("unknown")

    async def _update(self, payload, streaming):
        try:
            card = json.loads(payload)
            card["config"]["streaming_mode"] = streaming
            if await self.transport.update(self.target, card):
                return Receipt("confirmed", self.target)
        except Exception:
            pass
        return Receipt("unknown")
