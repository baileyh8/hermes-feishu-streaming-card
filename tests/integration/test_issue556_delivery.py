"""Synthetic background completion through Hermes drain/Base and the signed HTTP sidecar."""
import asyncio
import json
import logging
import sys
from contextlib import nullcontext
from functools import partial
from types import SimpleNamespace
from urllib.error import HTTPError

import pytest
from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer
from test_session_authority_completion import (
    Event, Source, V0226_FIXTURE, deliver, functions, harness, load_sources,  # noqa: F401
)

from hermes_feishu_card import hook_runtime as hooks
from hermes_feishu_card.server import DIAGNOSTICS_KEY, SESSIONS_KEY, create_app


class VisibleCards:
    def __init__(self):
        self.cards = {}
        self.update_count = 0

    async def send_card(self, *args, **kwargs):
        message_id = f"om_synthetic_card_{len(self.cards)}"
        self.cards[message_id] = args[1]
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


class DisconnectServer(TestServer):
    async def _make_runner(self, **kwargs):
        # Match the production aiohttp runner: peer timeout does not cancel the handler.
        return web.AppRunner(self.app, handler_cancellation=False)


@pytest.fixture(scope="module")
def finalize_obligation():
    # Preserve the actual Base ledger boundary, including to_thread.
    namespace = {"asyncio": asyncio, "logger": logging.getLogger(__name__)}
    path = "gateway/platforms/base.py"
    functions(load_sources(V0226_FIXTURE)[path], {"_finalize_delivery_obligation"}, namespace, path)
    return namespace["_finalize_delivery_obligation"]


def bind_native_receipts(harness, monkeypatch, port, outcome, finalize_obligation):
    adapter = harness.adapter
    ledger = SimpleNamespace(
        RECOVERED_MARKER="Recovered: ",
        _hfc_original_mark_delivered=lambda oid: harness.ledger.append(("delivered", oid, True)),
        _hfc_original_mark_failed=lambda oid, error="": harness.ledger.append(("failed", oid, False)),
        mark_delivered=hooks._hfc_mark_delivery_ledger_delivered_then_ack,
        mark_failed=hooks._hfc_mark_delivery_ledger_failed_then_clear,
        is_reconnect_only=lambda error: False,
    )
    monkeypatch.setitem(sys.modules, "gateway.delivery_ledger", ledger)
    monkeypatch.setitem(sys.modules, "gateway.dead_targets", SimpleNamespace(classify_dead_error=lambda error: None))
    monkeypatch.setattr(adapter, "gateway_runner", SimpleNamespace(), raising=False)

    async def platform_send(self, **kwargs):
        if outcome[0] in {"success", "lost_ack"}:
            harness.native.append(kwargs["payload"])
        return SimpleNamespace(success=lambda: outcome[0] == "success")

    async def send_text(self, chat_id, content, reply_to, metadata):
        receipt = await hooks._hfc_feishu_send_with_native_handoff_tracking(
            self, chat_id=chat_id, msg_type="text", payload=content, reply_to=reply_to, metadata=metadata
        )
        return SimpleNamespace(success=receipt.success(), message_id="synthetic" if receipt.success() else "")

    async def send(**kwargs):
        context = hooks._HFC_NATIVE_HANDOFF_CONTEXT.get()
        if context is None or context.get("provisional"):
            if outcome[0] == "success":
                harness.native.append(kwargs["content"])
            return SimpleNamespace(success=outcome[0] == "success", message_id="synthetic")
        assert port.containing(harness.body) == 1 or port.containing("prefix") == 1
        return await hooks._hfc_send_with_native_command_result_card(adapter, **kwargs)

    monkeypatch.setattr(type(adapter), "_hfc_original_send", send_text, raising=False)
    monkeypatch.setattr(type(adapter), "_hfc_original_feishu_send_with_retry", platform_send, raising=False)
    monkeypatch.setattr(adapter, "_send_with_retry", send)
    monkeypatch.setattr(adapter, "_finalize_delivery_obligation", partial(finalize_obligation, adapter))
    monkeypatch.setattr(adapter, "send", send, raising=False)


@pytest.mark.parametrize("harness", [(V0226_FIXTURE, True)], indirect=True)
@pytest.mark.parametrize(("fault", "diagnostic"), [
    ("slow_patch", "ack-transport-disconnected/resolution-not-applied"),
    ("slow_recovery", "ack-transport-disconnected/resolution-not-applied"),
    ("failed_recovery_notice", "ack-transport-disconnected/resolution-not-applied"),
    ("ack_bypassed", "ack-transport-disconnected/resolution-not-applied"),
    ("compaction_failure", "ack-transport-disconnected/resolution-not-applied"),
    ("partial_stream", "ack-transport-disconnected/resolution-not-applied"),
    ("outer_error", "ack-transport-disconnected/resolution-unconfirmed"),
    ("wrong_digest", "ack-transport-disconnected/resolution-unconfirmed"),
    ("nested_error", "ack-transport-disconnected/resolution-unconfirmed"),
    ("nested_wrong_event", "ack-transport-disconnected/resolution-unconfirmed"),
    ("first_empty", "ack-empty-response/resolution-applied"),
    ("native_failed", "ack-transport-disconnected/resolution-not-applied"),
    ("native_unknown", "ack-transport-disconnected/resolution-not-applied"),
    ("retry_after_failure", "ack-transport-disconnected/resolution-not-applied"),
    ("no_ledger", "ack-transport-disconnected/resolution-not-applied"),
    ("late_native_failure", "ack-transport-disconnected/resolution-unreachable"),
    ("invalid_envelope", "ack-transport-disconnected/resolution-unconfirmed"),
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
async def test_background_delivery_fault(harness, monkeypatch, caplog, fault, diagnostic, finalize_obligation):  # noqa: F811
    event = Event(source=Source(user_id="current-sender"),
                  message_id='["async_delegation","test-work",""]', internal=True)
    port = VisibleCards()
    terminal_posts = []
    resolutions = []
    inject_fault = True
    invalid = fault in {"invalid_envelope", "outer_error", "nested_error", "wrong_digest", "nested_wrong_event"}
    slow = fault in {"slow_patch", "slow_recovery", "failed_recovery_notice"}
    missed = slow or invalid or fault in {"before_handler", "all_routes_down", "empty_retry_missed", "native_failed", "ack_bypassed", "partial_stream", "compaction_failure",
                       "native_unknown", "retry_after_failure", "no_ledger", "late_native_failure", "invalid_envelope"}
    outcome = ["failure" if fault in {"native_failed", "retry_after_failure", "no_ledger", "late_native_failure", "partial_stream"}
               else "lost_ack" if fault == "native_unknown" else "success"]
    bind_native_receipts(harness, monkeypatch, port, outcome, finalize_obligation)
    if fault == "no_ledger":
        async def skip_record(*args):
            return None
        monkeypatch.setattr(harness.adapter, "_record_delivery_obligation", skip_record)
    release = asyncio.Event()
    resolved_late = asyncio.Event()
    stream_body = "prefix" if invalid or fault == "partial_stream" else harness.body
    if fault == "ack_bypassed":
        async def untracked_success(**kwargs):
            return SimpleNamespace(success=True, message_id="unverified")
        monkeypatch.setattr(harness.adapter, "_send_with_retry", untracked_success)
    if slow:
        update = port.update_card_message
        async def pending_write(mid, card):
            if (port.containing(harness.body) and harness.body in json.dumps(card, ensure_ascii=False)
                    and terminal_posts):
                await release.wait()
                if fault != "slow_patch":
                    raise OSError("synthetic failed terminal PATCH")
            if (fault == "failed_recovery_notice" and mid == "om_synthetic_card_1"
                    and "已转原生回复" in json.dumps(card, ensure_ascii=False)):
                raise OSError("synthetic refused second notice")
            await update(mid, card)
        monkeypatch.setattr(port, "update_card_message", pending_write)
    if fault == "compaction_failure":
        update = port.update_card_message
        async def fail_notice(message_id, card):
            if "已转原生回复" in json.dumps(card, ensure_ascii=False):
                raise OSError("synthetic update failure")
            await update(message_id, card)
        monkeypatch.setattr(port, "update_card_message", fail_notice)
    secret = b"x" * 32
    app = create_app(port, event_auth_required=True, operations_transport_root_secret=secret)
    monkeypatch.setattr(hooks, "read_transport_root_secret", lambda: secret)

    @web.middleware
    async def drop(request, handler):
        payload = await request.json()
        if inject_fault and request.path == "/events/resolve-terminal":
            resolutions.append(payload)
            if invalid:
                receipt = {"ok": fault != "nested_error", "applied": True, "delivery": {"outcome": "delivered"},
                           "event_id": payload["event_id"], "request_digest": hooks.terminal_request_digest(payload)}
                if fault == "nested_wrong_event":
                    receipt["event_id"] = "other"
                return web.json_response({"ok": fault != "outer_error", "event_id": payload["event_id"],
                    "request_digest": "other" if fault == "wrong_digest" else hooks.terminal_request_digest(payload),
                    "terminal_resolution": receipt}, status=503 if fault == "invalid_envelope" else 200)
            if fault == "late_native_failure":
                await release.wait()
                response = await handler(request)
                resolved_late.set()
                return response
            if fault == "empty_retry_wrong_event":
                return web.json_response({
                    "ok": True, "event_id": "other", "request_digest": hooks.terminal_request_digest(payload),
                    "terminal_resolution": {"ok": True, "applied": True, "event_id": payload["event_id"],
                                            "request_digest": hooks.terminal_request_digest(payload),
                                            "delivery": {"outcome": "delivered"}},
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
            if empty_retry or fault == "first_empty":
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
    async with DisconnectServer(app) as server:
        url = str(server.make_url("/events"))
        config = SimpleNamespace(enabled=True, event_url=url, timeout_seconds=5)
        monkeypatch.setattr(hooks, "load_runtime_config", lambda: config)
        monkeypatch.setattr(hooks, "_post_json_response", harness.real_post)

        async def stream(runner, current, source):
            values = {"event": current, "source": source, "message_id": current.message_id,
                      "text": stream_body}
            for kind in ("message.started", "answer.delta"):
                response = await harness.real_post(url, hooks.build_event(kind, values), 3)
                assert response["applied"] is True
            await wait_until(lambda: port.containing(stream_body) == 1)

        harness.before_response = stream
        await deliver(harness, event=event)
        assert harness.staged == [True]
        assert len(terminal_posts) == (1 if fault == "first_empty" else 2)
        original = terminal_posts[0]
        assert all(p == original for p in terminal_posts)
        if slow:
            try:
                await wait_until(lambda: app[DIAGNOSTICS_KEY].get("last_stream_compaction") == "awaiting-card-write")
                assert harness.native == [harness.body] and port.containing(harness.body) == 1
            finally:
                release.set()
            async def settled():
                while app[DIAGNOSTICS_KEY].get("last_stream_compaction") not in {"delivered", "partial"}:
                    await asyncio.sleep(.01)
            await asyncio.wait_for(settled(), 15)
            assert len(port.cards) == (1 if fault == "slow_patch" else 2)
            remaining = int(fault == "failed_recovery_notice")
            assert port.containing(harness.body) == remaining and harness.native == [harness.body]
            assert port.containing("已转原生回复") == len(port.cards) - remaining
            updates = port.update_count
            descriptor = (await harness.real_post(url + "/resolve-terminal", original, 3))["terminal_resolution"]["native_handoff"]
            assert all(await asyncio.gather(*(hooks._ack_native_handoff(descriptor) for _ in range(2))))
            assert port.update_count == updates and harness.native == [harness.body]
            return
        if fault == "late_native_failure":
            release.set()
            await asyncio.wait_for(resolved_late.wait(), 3)
        assert resolutions == [original]
        assert [record.getMessage() for record in caplog.records
                if record.name == "hermes_feishu_card.completion_diagnostics"] == [
            f"[hermes-feishu-card] admission completion attempt: {diagnostic}"
        ]
        owner, = app[SESSIONS_KEY].values()
        assert len(port.cards) == 1
        if invalid:
            assert port.containing(harness.body) == 0 and harness.native == [harness.body]
            return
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
        if fault == "ack_bypassed":
            assert harness.ledger[-1][-1] is True and not harness.native
            assert port.containing(harness.body) == 1
            return
        if fault == "compaction_failure":
            await wait_until(lambda: app[DIAGNOSTICS_KEY].get("last_stream_compaction") == "unconfirmed")
            assert harness.native == [harness.body] and port.containing(harness.body) == 1
            return
        if fault == "partial_stream":
            assert port.containing(harness.body) == 1 and not harness.native
            assert harness.ledger[-1][-1] is False
            return
        if outcome[0] != "success":
            # Recipient-side invariant from the original native failure reproduction.
            assert port.containing(harness.body) + len(harness.native) >= 1
            assert port.containing(harness.body) == 1
            assert not port.containing("已转原生回复")
            assert len(harness.native) == int(outcome[0] == "lost_ack")
            if fault == "no_ledger":
                assert not harness.ledger
            else:
                assert harness.ledger[-1][-1] is False
            if fault != "retry_after_failure":
                return

            # Only the matching failed obligation can rebind this recipient.
            oid = "obligation-" + event.message_id
            target = original["chat_id"]
            outcome[0] = "success"
            wrong = await hooks.prepare_native_handoff_recovery(
                adapter=harness.adapter, obligation_id=oid, chat_id=target,
                thread_id=original["thread_id"], content="recovered", original_content="different")
            assert wrong is None
            async def choose_adapter(row):
                return harness.adapter
            runner = SimpleNamespace(_obligation_adapter=choose_adapter,
                                     _arm_flood_timers_for_waiting_rows=lambda: asyncio.sleep(0))
            namespace = {"asyncio": asyncio, "logging": logging, "logger": logging.getLogger(__name__),
                         "_log_suppressed": lambda *args, **kwargs: nullcontext()}
            path = "gateway/run_startup.py"
            functions(harness.rendered[path].decode(), {"_redeliver_claimed_obligations"}, namespace, path)
            row = dict(obligation_id=oid, content=harness.body, chat_id=target, thread_id=original["thread_id"],
                       platform="feishu", attempts=2, needs_marker=True)
            assert await namespace["_redeliver_claimed_obligations"](runner, [row]) == 1
            assert harness.ledger[-1] == ("delivered", oid, True)
        if missed:
            await wait_until(lambda: port.containing("已转原生回复") == 1)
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
        assert receipt["ok"] is True and receipt["event_id"] == original["event_id"]
        assert receipt["request_digest"] == hooks.terminal_request_digest(original)
        assert receipt["terminal_resolution"]["ok"] is True
        assert receipt["terminal_resolution"]["applied"] is applied
        conflict = {**original, "data": {**original["data"], "answer": "different"}}
        with pytest.raises(HTTPError) as rejected:
            await harness.real_post(resolution_url, conflict, 3)
        assert rejected.value.code == 409
        if missed:
            descriptor = receipt["terminal_resolution"]["native_handoff"]
            assert all(await asyncio.gather(*(hooks._ack_native_handoff(descriptor) for _ in range(2))))
        # An /events proof cannot authorize the separate settlement endpoint.
        body = json.dumps(original).encode()
        async with ClientSession() as client:
            async with client.post(resolution_url, data=body,
                                   headers=hooks._post_headers(url, body)) as response:
                assert response.status == 401
        assert port.update_count == updates


@pytest.mark.parametrize("harness", [(V0226_FIXTURE, True)], indirect=True)
@pytest.mark.parametrize(("first_empty", "recovery"), [
    (True, "not_sent"), (False, "not_sent"), (True, "unknown"), (True, "delivered"),
])
async def test_terminal_receipt_reports_the_platform_write(harness, monkeypatch, first_empty, recovery):
    from hermes_feishu_card import server as sidecar
    from hermes_feishu_card.feishu_client import FeishuAPIError

    port = VisibleCards()
    original_update = port.update_card_message
    writes, creates, receipts = [], [], []
    entered, release = asyncio.Event(), asyncio.Event()

    async def update(mid, card):
        if harness.body in json.dumps(card):
            writes.append(mid)
            entered.set()
            await release.wait()
            raise OSError("synthetic terminal PATCH refused")
        await original_update(mid, card)

    async def create(chat_id, card, **kwargs):
        if harness.body in json.dumps(card):
            creates.append(recovery)
            if recovery != "delivered":
                raise FeishuAPIError("synthetic recovery failure", outcome=recovery, retryable=False)
        mid = f"om_synthetic_card_{len(port.cards)}"
        port.cards[mid] = card
        return mid

    async def retry(app, mid, card, bot_id, is_current=None):
        # Keep all write attempts and the real recovery create, omit backoff sleeps.
        for _ in range(3):
            if await sidecar._update_card_for_app(app, mid, card, bot_id, is_current=is_current):
                return True
        return False

    secret = b"f" * 32
    monkeypatch.setattr(hooks, "read_transport_root_secret", lambda: secret)
    monkeypatch.setattr(port, "update_card_message", update)
    monkeypatch.setattr(port, "send_card", create)
    monkeypatch.setattr(sidecar, "_retry_terminal_update", retry)
    app = create_app(port, event_auth_required=True, operations_transport_root_secret=secret)

    @web.middleware
    async def observe(request, handler):
        payload = await request.json()
        response = await handler(request)
        if payload.get("event") == "message.completed":
            receipts.append(json.loads(response.text))
            if first_empty and request.path == "/events":
                return web.Response(body=b"")
        return response

    app.middlewares.append(observe)
    async with DisconnectServer(app) as server:
        url = str(server.make_url("/events"))
        monkeypatch.setattr(hooks, "load_runtime_config",
                            lambda: SimpleNamespace(enabled=True, event_url=url, timeout_seconds=5))
        monkeypatch.setattr(hooks, "_post_json_response", harness.real_post)

        async def stream(runner, current, source):
            values = {"event": current, "source": source, "message_id": current.message_id, "text": "prefix"}
            for kind in ("message.started", "answer.delta"):
                assert (await harness.real_post(url, hooks.build_event(kind, values), 3))["applied"] is True
            await wait_until(lambda: port.containing("prefix") == 1)

        harness.before_response = stream
        event = Event(source=Source(user_id="current-sender"),
                      message_id='["async_delegation","test-work",""]', internal=True)
        delivery = asyncio.create_task(deliver(harness, event=event))
        try:
            await asyncio.wait_for(entered.wait(), 8)
            assert not receipts and not delivery.done() and not harness.native
        finally:
            release.set()
        await delivery
        assert len(writes) == 12 and creates == [recovery]
        first = receipts[0]
        assert first["delivery"] == {"outcome": recovery}
        assert first["applied"] is (recovery == "delivered")
        assert len(receipts) == 1 + first_empty
        if first_empty:
            assert receipts[1]["terminal_resolution"] == first
        assert port.containing(harness.body) == int(recovery == "delivered")
        assert harness.native == ([] if recovery == "delivered" else [harness.body])
