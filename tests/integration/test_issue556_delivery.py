"""Synthetic background completion through Hermes drain/Base and the signed HTTP sidecar."""
import asyncio
import json
from types import SimpleNamespace

import pytest
from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer
from test_session_authority_completion import (
    Event, Source, V0226_FIXTURE, deliver, harness,  # noqa: F401
)

from hermes_feishu_card import hook_runtime as hooks
from hermes_feishu_card.server import SESSIONS_KEY, create_app


class VisibleCards:
    def __init__(self):
        self.cards = {}
        self.update_count = 0

    async def send_card(self, *args, **kwargs):
        message_id = f"om_synthetic_card_{len(self.cards)}"
        self.cards[message_id] = {}
        return message_id

    async def update_card_message(self, message_id, card):
        assert message_id in self.cards
        self.cards[message_id] = card
        self.update_count += 1

    def containing(self, text):
        return sum(text in json.dumps(card, ensure_ascii=False) for card in self.cards.values())


async def wait_until(check):
    async def wait():
        while not check():
            await asyncio.sleep(0.01)
    await asyncio.wait_for(wait(), 3)


@pytest.mark.parametrize("harness", [(V0226_FIXTURE, True)], indirect=True)
@pytest.mark.parametrize(("fault", "diagnostic"), [
    ("before_handler", "ack-transport-disconnected/resolution-not-applied"),
    ("after_handler", "ack-transport-disconnected/resolution-applied"),
    ("all_routes_down", "ack-transport-disconnected/resolution-unreachable"),
    ("all_acks_lost", "ack-transport-disconnected/resolution-unreachable"),
    ("truncated_ack", "ack-transport-incomplete-read/resolution-applied"),
    ("empty_retry_applied", "ack-empty-response/resolution-applied"),
    ("empty_retry_missed", "ack-empty-response/resolution-not-applied"),
    ("empty_retry_unreachable", "ack-empty-response/resolution-unreachable"),
    ("empty_retry_wrong_event", "ack-empty-response/resolution-unconfirmed"),
])
async def test_background_delivery_fault(harness, monkeypatch, caplog, fault, diagnostic):  # noqa: F811
    event = Event(source=Source(user_id="current-sender"),
                  message_id='["async_delegation","test-work",""]', internal=True)
    port = VisibleCards()
    terminal_posts = []
    resolutions = []
    inject_fault = True
    missed = fault in {"before_handler", "all_routes_down", "empty_retry_missed"}
    secret = b"x" * 32
    app = create_app(port, event_auth_required=True, operations_transport_root_secret=secret)
    monkeypatch.setattr(hooks, "read_transport_root_secret", lambda: secret)

    @web.middleware
    async def drop(request, handler):
        payload = await request.json()
        if inject_fault and request.path == "/events/resolve-terminal":
            resolutions.append(payload)
            if fault == "empty_retry_wrong_event":
                return web.json_response({
                    "event_id": "other", "terminal_resolution": {"ok": True, "applied": True},
                })
            if fault in {"all_routes_down", "all_acks_lost", "empty_retry_unreachable"}:
                request.transport.close()
                return web.Response()
        if (inject_fault and request.path == "/events"
                and payload.get("event") == "message.completed"):
            terminal_posts.append(payload)
            empty_retry = fault.startswith("empty_retry_") and len(terminal_posts) == 2
            if missed:
                if empty_retry:
                    return web.Response(status=200, body=b"")
                request.transport.close()
                return web.Response()
            response = await handler(request)
            owner, = app[SESSIONS_KEY].values()
            await wait_until(lambda: owner.terminal_delivery_state == "delivered")
            assert owner.status == "completed"
            assert port.containing(harness.body) == 1
            if empty_retry:
                return web.Response(status=200, body=b"")
            if fault == "truncated_ack":
                partial = web.StreamResponse(headers={"Content-Length": "64"})
                await partial.prepare(request)
                await partial.write(b'{"ok":')
                request.transport.close()
                return partial
            request.transport.close()
            return response
        return await handler(request)

    app.middlewares.append(drop)
    async with TestServer(app) as server:
        url = str(server.make_url("/events"))
        config = SimpleNamespace(enabled=True, event_url=url, timeout_seconds=5)
        monkeypatch.setattr(hooks, "load_runtime_config", lambda: config)
        monkeypatch.setattr(hooks, "_post_json_response", harness.real_post)

        async def stream(runner, current, source):
            values = {"event": current, "source": source, "message_id": current.message_id,
                      "text": harness.body}
            for kind in ("message.started", "answer.delta"):
                response = await harness.real_post(url, hooks.build_event(kind, values), 3)
                assert response["applied"] is True
            await wait_until(lambda: port.containing(harness.body) == 1)

        harness.before_response = stream
        await deliver(harness, event=event)
        assert harness.staged == [True]
        assert len(terminal_posts) == 2
        original, replay = terminal_posts
        assert original == replay
        assert resolutions == [original]
        assert [record.getMessage() for record in caplog.records
                if record.name == "hermes_feishu_card.completion_diagnostics"] == [
            f"[hermes-feishu-card] admission completion attempt: {diagnostic}"
        ]
        owner, = app[SESSIONS_KEY].values()
        assert len(port.cards) == 1
        if fault == "all_routes_down":
            assert (owner.status, owner.terminal_delivery_state) == ("thinking", "idle")
            assert port.containing(harness.body) == 1
            assert harness.native == [harness.body]
            return

        await wait_until(lambda: owner.terminal_delivery_state == "delivered")
        assert owner.status == "completed"
        if fault in {"all_acks_lost", "empty_retry_unreachable", "empty_retry_wrong_event"}:
            # Base has no matching receipt, even when the card already displays the answer.
            assert port.containing(harness.body) == 1
            assert harness.native == [harness.body]
            return
        if missed:
            assert owner.terminal_disposition == "native_fallback"
            assert port.containing("已转原生回复") == 1
            assert harness.native == [harness.body]
        else:
            assert harness.native == []
        assert port.containing(harness.body) + harness.native.count(harness.body) == 1

        inject_fault = False
        updates = port.update_count
        applied = not missed
        assert (await harness.real_post(url, original, 3))["applied"] is applied
        resolution_url = url + "/resolve-terminal"
        receipt = await harness.real_post(resolution_url, original, 3)
        assert receipt == {"event_id": original["event_id"],
                           "terminal_resolution": {"ok": True, "applied": applied}}
        conflict = {**original, "data": {**original["data"], "answer": "different"}}
        assert (await harness.real_post(resolution_url, conflict, 3))["ok"] is False
        # An /events proof cannot authorize the separate settlement endpoint.
        body = json.dumps(original).encode()
        async with ClientSession() as client:
            async with client.post(resolution_url, data=body,
                                   headers=hooks._post_headers(url, body)) as response:
                assert response.status == 401
        assert port.update_count == updates
