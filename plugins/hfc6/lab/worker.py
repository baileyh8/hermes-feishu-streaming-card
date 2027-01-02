"""Fresh process per plugin configuration. Disallow non-loopback socket use."""
import asyncio
from contextlib import contextmanager
from functools import partial
import hashlib
import importlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import socket
import sqlite3
import sys
import sysconfig
from types import SimpleNamespace
import unittest


def local_only(event, args):
    if event in ("socket.connect", "socket.bind"):
        sock, address = args
        if sock.family in (socket.AF_INET, socket.AF_INET6) and address[0] != "127.0.0.1":
            raise PermissionError("non-loopback socket disabled in the lab")


def bootstrap():
    if not sys.flags.isolated or not sys.flags.no_site or not sys.flags.dont_write_bytecode:
        raise SystemExit("Use verify.py")
    sys.addaudithook(local_only)
    os.environ["FEISHU_REACTIONS"] = "false"
    os.environ["HERMES_FEISHU_TEXT_BATCH_DELAY_SECONDS"] = "0.01"
    core = Path(sys.argv[1]).resolve()
    if Path(os.environ["HERMES_HOME"]).resolve().parent != Path.cwd() or not (Path.cwd() / ".lab").exists():
        raise SystemExit("Expected a new isolated lab")
    sys.path.extend([str(core), sysconfig.get_path("purelib"), str(Path(__file__).resolve().parent)])
    from hermes_cli.plugins import get_plugin_manager
    from gateway.platform_registry import platform_registry
    from tools.registry import registry
    mgr = get_plugin_manager()
    mgr.discover_and_load()
    entry = platform_registry.get("feishu")
    rows = {k["key"]: k for k in mgr.list_plugins() if "feishu" in k["key"]}
    provider = "hfc-feishu" if sys.argv[2] in ("enhanced", "restart") else "feishu"
    if sys.argv[2] in ("baseline", "uninstalled"):
        assert "hfc-feishu" not in rows
    if sys.argv[2] in ("rollback", "restart", "enhanced"):
        assert "hfc-feishu" in rows and "feishu" in rows
    assert entry and entry.plugin_name == provider, rows
    expected = {provider}
    if os.environ.get("HFC_LAB_V5") == "1":
        assert os.environ["HERMES_FEISHU_CARD_ENABLED"] == "0"
        legacy = rows["hermes-feishu-card"]
        assert legacy["source"] == "entrypoint" and legacy["version"] == os.environ["HFC_LAB_COMPAT_VERSION"]
        if provider == "feishu":
            expected.add("hermes-feishu-card")
            assert legacy["hooks"] == 12 and not legacy["error"]
            code = Path(sys.modules["hermes_feishu_card.hermes_plugin"].__file__).resolve()
            assert code.is_relative_to(Path(sysconfig.get_path("purelib")).resolve())
        else:
            assert not legacy["hooks"] and "hermes_feishu_card.hermes_plugin" not in sys.modules
    assert {k for k, v in rows.items() if v["enabled"]} == expected, rows
    hooks = rows[provider]["hooks"]
    assert rows[provider]["tools"] == 5
    if provider == "hfc-feishu":
        from hermes_cli.config import load_config_readonly
        plugins = load_config_readonly()["plugins"]
        settings = plugins.get("entries", {}).get(provider, {}).get("settings", {}).get("card", {})
        expected_hooks = ["pre_llm_call", "post_api_request", "on_tool_start", "post_tool_call"]
        if plugins.get("stream_reasoning_deltas") is True and settings.get("show_reasoning") is True:
            expected_hooks.append("on_stream_delta")
        assert hooks == len(expected_hooks), (hooks, expected_hooks)
        for name in expected_hooks:
            assert sum(cb.__module__.endswith(".observations") for cb in mgr.iter_hook_callbacks(name)) == 1, name
    else:
        assert hooks == 0
    if sys.argv[2] == "conflict":
        assert "disable the official" in rows["hfc-feishu"]["error"]
    assert "hermes_feishu_card.hook_runtime" not in sys.modules
    assert Path(sys.modules["hermes_cli"].__file__).resolve().is_relative_to(core)
    for tool in ["feishu_doc_read", "feishu_drive_list_comments", "feishu_drive_list_comment_replies",
                 "feishu_drive_reply_comment", "feishu_drive_add_comment"]:
        assert registry.get_entry(tool), tool
    assert entry.standalone_sender_fn and entry.thread_reply_anchor
    factory = entry.adapter_factory
    if provider == "hfc-feishu" and os.environ.get("HFC_LAB_SINGLE_LINE") == "1":
        assert isinstance(factory, partial)
        assert factory.keywords["single_line"] and factory.keywords["mist"] == (os.environ.get("HFC_LAB_MIST") == "1")
        assert factory.keywords["settings"]["card"]["layout"] in ("mist", "single_line")
        factory = factory.func
    official = importlib.import_module(factory.__mro__[int(provider == "hfc-feishu")].__module__)
    assert Path(official.__file__).resolve().is_relative_to(Path(os.environ["HERMES_HOME"]) / "plugins" / provider)
    assert official._load_lark_oapi()
    return platform_registry, provider, hooks, rows.get("hermes-feishu-card", {}).get("hooks", 0)


if __name__ != "__main__":
    raise RuntimeError("Run inside the temporary verification home")
registry, provider, hooks, v5_hooks = bootstrap()

from approval import gate, gateway_wait  # noqa: E402
from gateway.config import Platform, PlatformConfig  # noqa: E402
from gateway.platforms.event import MessageEvent  # noqa: E402
from gateway.session import SessionSource, build_session_key  # noqa: E402
from gateway.session_context import set_session_vars, clear_session_vars  # noqa: E402
from gateway.stream_consumer import GatewayStreamConsumer, StreamConsumerConfig  # noqa: E402
from loopback import Inbox, buttons  # noqa: E402
from tools import clarify_gateway  # noqa: E402


CHAT, ROOT, THREAD = "lab_chat", "om_lab_root", "lab_topic"
META = {"thread_id": THREAD, "reply_to_message_id": ROOT}


def event_for(user="member-a", incoming="om_lab_a"):
    source = SessionSource(platform=Platform("feishu"), chat_id=CHAT, chat_type="group",
                           user_id=user, message_id=incoming, thread_id=THREAD, profile="lab")
    return MessageEvent(text="lab", source=source, user_id=user, message_id=incoming, reply_to_message_id=ROOT)


@contextmanager
def bound(event):
    source = event.source
    key = build_session_key(source)
    tokens = set_session_vars(platform="feishu", chat_id=CHAT, chat_type="group", user_id=event.user_id,
                              thread_id=THREAD, session_id="lab", session_key=key, profile=source.profile,
                              message_id=event.message_id, turn_event=event)
    try:
        yield key
    finally:
        clear_session_vars(tokens)


def click(adapter, button, who="member-a", chat=CHAT, **fields):
    mid, value = button
    return adapter._on_webhook_card_action({"event": {
        "operator": {"open_id": who}, "context": {"open_chat_id": chat, "open_message_id": mid},
        "action": {"value": value, **fields}}})


class Native(unittest.IsolatedAsyncioTestCase):
    stock_close_retried = False

    async def asyncSetUp(self):
        self.im = await self.enterAsyncContext(Inbox())
        self.adapter = self.make_adapter("lab-app")

    def make_adapter(self, app):
        rules = {"lab_group": {"allowlist": ["member-a", "member-b"], "require_mention": False}}
        config = PlatformConfig(enabled=True, extra={"app_id": app, "app_secret": "local-only",
                                                     "verification_token": "local-token", "encrypt_key": "local-key",
                                                     "admins": ["member-a"], "group_rules": rules})
        adapter = registry.create_adapter("feishu", config)
        self.assertIsNotNone(adapter)
        self.assertEqual(adapter.platform.value, "feishu")
        adapter._client = adapter._build_lark_client(self.im.domain)
        adapter._loop = asyncio.get_running_loop()
        self.addCleanup(adapter._shutdown_sdk_executor)
        return adapter

    async def asyncTearDown(self):
        self.assertEqual(self.im.uuid_conflicts, 0)

    async def test_exclusive_link_and_rolling_input(self):
        from link import connected

        got = []

        async def answer(event):
            got.append((event.sender_id(), event.text, event.source.thread_id))
            return "reply-" + event.text

        self.adapter.set_message_handler(answer)
        self.addAsyncCleanup(self.adapter.cancel_background_tasks)
        sequence = ["baseline", "conflict", "enhanced", "restart", "rollback", "uninstalled"]
        stage = sequence.index(sys.argv[2])
        async with connected(self.adapter, self.im) as ws:
            if stage and len(sys.argv) == 3:
                await ws.message("member-a", sequence[stage - 1])
            await ws.message("intruder", "invalid-" + sys.argv[2])
            await ws.message("member-a", sys.argv[2])
            await ws.message("member-a", sys.argv[2])
            await self.im.wait_count(1)
            await asyncio.wait_for(asyncio.gather(*self.adapter._background_tasks), 5)
            self.assertEqual(got, [("member-a", sys.argv[2], THREAD)])
            self.assertEqual(len(self.im.messages), 1)
            reply = next(iter(self.im.messages.values()))
            self.assertIn("reply-" + sys.argv[2], reply.content)
            self.assertTrue(reply.threaded)
            self.assertEqual(reply.kind, "interactive" if provider == "hfc-feishu" else "text")
            if provider == "hfc-feishu":
                card = json.loads(reply.content)
                if os.environ.get("HFC_LAB_SINGLE_LINE") == "1":
                    self.assertNotIn("header", card)
                    self.assertEqual(card["body"]["elements"][0]["element_id"], "turn_status")
                    self.assertIn("已完成", reply.content)
                else:
                    self.assertEqual(card["header"]["title"]["content"], "Hermes Agent · 已完成")

        Native.stock_close_retried = ws.stock_retry

    async def test_standalone_cron_text_and_files_stay_in_topic(self):
        from unittest.mock import patch
        send = registry.get("feishu").standalone_sender_fn
        module = importlib.import_module(send.__module__)
        attachment = Path("lab-attachment.txt").resolve()
        attachment.write_bytes(b"test document")
        with patch.object(module, "FEISHU_DOMAIN", self.im.domain):
            for msg in ("scheduled", ""):
                result = await send(self.adapter.config, CHAT, msg, thread_id=THREAD,
                                    media_files=[(str(attachment), False)])
                self.assertTrue(result.get("success"), result)
            self.im.reject_upload = True
            failed = await send(self.adapter.config, CHAT, "text survives", thread_id=THREAD,
                                media_files=[(str(attachment), False)])
        self.assertFalse(failed.get("success"))
        self.assertIn("error", failed)
        self.assertEqual(self.im.uploads, [b"test document"] * 3)
        self.assertEqual([m.kind for m in self.im.messages.values()], ["text", "file", "file", "text"])
        self.assertTrue(all(m.threaded for m in self.im.messages.values()))
        self.assertEqual(self.im.link.links, 0)

    async def test_group_card_operator_obeys_current_group_rule(self):
        from dataclasses import replace
        stock = importlib.import_module(type(self.adapter).__mro__[int(provider == "hfc-feishu")].__module__)
        for policy in ("allowlist", "blacklist", "disabled", "admin_only"):
            with self.subTest(policy=policy):
                self.adapter._group_rules[CHAT] = replace(
                    self.adapter._group_rules["lab_group"], policy=policy,
                    allowlist={"member-a", "member-c"}, blacklist={"member-b"})
                self.adapter._allowed_group_users.update({"member-b", "member-c"})
                actor = SimpleNamespace(open_id="member-b", user_id=None, union_id=None)
                event = SimpleNamespace(operator=actor, context=SimpleNamespace(open_chat_id=CHAT))
                state = {"chat_id": CHAT}
                self.assertFalse(self.adapter._allow_group_message(actor, CHAT))
                self.assertIsNone(stock.validate_card_action(
                    self.adapter, event=event, state=state, label="approval", ident=1))
                states = {1: state}
                self.assertIsNone(stock.pop_validated_prompt_state(
                    self.adapter, states=states, ident=1, label="Approval", open_id="member-b",
                    chat_id=CHAT, unauthorized_fmt="%s %s", operator_repr="member-b"))
                self.assertIs(states[1], state)
                permitted = "member-c" if policy in ("allowlist", "blacklist") else "member-a"
                if permitted == "member-c":
                    self.assertNotIn(permitted, self.adapter._admins)
                event.operator = SimpleNamespace(open_id=permitted, user_id=None, union_id=None)
                self.assertTrue(self.adapter._allow_group_message(event.operator, CHAT))
                self.assertIsNotNone(stock.validate_card_action(
                    self.adapter, event=event, state=state, label="approval", ident=1))
                self.assertIs(stock.pop_validated_prompt_state(
                    self.adapter, states=states, ident=1, label="Approval", open_id=permitted,
                    chat_id=CHAT, unauthorized_fmt="%s %s", operator_repr=permitted), state)
                self.assertFalse(states)

    async def test_named_group_operator_needs_gateway_confirmation(self):
        stock = importlib.import_module(type(self.adapter).__mro__[int(provider == "hfc-feishu")].__module__)
        named = "member-b"
        self.assertNotIn(named, self.adapter._admins)
        self.assertNotIn(named, self.adapter._allowed_group_users)
        chat = "lab_group"
        actor = SimpleNamespace(open_id=named, user_id=None, union_id=None)
        event = SimpleNamespace(operator=actor, context=SimpleNamespace(open_chat_id=chat))
        for verdict in (False, None, True):
            with self.subTest(verdict=verdict):
                self.adapter.set_authorization_check(
                    None if verdict is None else lambda *_, verdict=verdict: verdict)
                state = {"chat_id": chat}
                states = {1: state}
                outcome = stock.validate_card_action(
                    self.adapter, event=event, state=state, label="approval", ident=1)
                if verdict is True:
                    self.assertIsNotNone(outcome)
                else:
                    self.assertIsNone(outcome)
                settled = stock.pop_validated_prompt_state(
                    self.adapter, states=states, ident=1, label="Approval", open_id=named,
                    chat_id=chat, unauthorized_fmt="%s %s", operator_repr=named)
                if verdict is True:
                    self.assertIs(settled, state)
                    self.assertFalse(states)
                else:
                    self.assertIsNone(settled)
                    self.assertIs(states[1], state)

    async def test_named_group_operator_revocation_preserves_original_approval(self):
        from unittest.mock import patch
        from dataclasses import replace

        actor = "member-b"
        event = event_for(actor)
        key = build_session_key(event.source)
        self.adapter._group_rules[CHAT] = replace(
            self.adapter._group_rules["lab_group"], policy="allowlist", allowlist={actor})
        self.adapter._chat_info_cache[CHAT] = {"name": "lab", "type": "group"}
        self.assertNotIn(actor, self.adapter._admins)
        self.assertNotIn(actor, self.adapter._allowed_group_users)
        loop = asyncio.get_running_loop()
        published = loop.create_future()

        def notify(data):
            loop.call_soon_threadsafe(published.set_result, data["request_id"])

        queued, checks = [], []
        verdict = True

        def authorize(user, chat_type, chat_id):
            checks.append((user, chat_type, chat_id))
            return verdict if (user, chat_type, chat_id) == (actor, "group", CHAT) else False

        def hold(loop, coro):
            queued.append(coro)
            return True

        with bound(event):
            waiting = asyncio.create_task(asyncio.to_thread(
                gateway_wait._await_gateway_decision, key, notify,
                {"command": "lab display only", "description": "offline", "pattern_key": "lab",
                 "allow_permanent": False, "allow_session": False}))
            rid = await asyncio.wait_for(published, 5)
            try:
                result = await self.adapter.send_exec_approval(
                    CHAT, "lab display only", key, metadata=META, request_id=rid,
                    allow_permanent=False, allow_session=False)
                self.assertTrue(result.success)
                button = self.im.button("hermes_action", "approve_once")
                ident = button[1]["approval_id"]
                state = self.adapter._approval_state[ident]
                self.assertEqual(state["request_id"], rid)
                with patch.object(self.adapter, "_submit_on_loop", side_effect=hold):
                    # The genuine SDK handler schedules the genuine async resolver;
                    # hold only its scheduling boundary to change the policy first.
                    for revoke in ("deny", "missing"):
                        self.adapter.set_authorization_check(authorize)
                        verdict = True
                        self.assertIn("card", click(self.adapter, button, who=actor))
                        self.assertEqual(len(queued), 1)
                        self.assertFalse(waiting.done())
                        verdict = False
                        if revoke == "missing":
                            self.adapter.set_authorization_check(None)
                        await asyncio.wait_for(queued.pop(), 5)
                        self.assertIs(self.adapter._approval_state[ident], state)
                        self.assertEqual(state["request_id"], rid)
                        self.assertEqual([e["request_id"] for e in gate.list_gateway_approval_authority(key)], [rid])
                        self.assertFalse(waiting.done())
                        self.assertEqual(gate.pending_gateway_approval_count(), 1)
                    verdict = True
                    self.adapter.set_authorization_check(authorize)
                    self.assertIn("card", click(self.adapter, button, who=actor))
                    self.assertEqual(len(queued), 1)
                    self.assertEqual(set(checks), {(actor, "group", CHAT)})
                    self.assertGreaterEqual(len(checks), 4)
                    await asyncio.wait_for(queued.pop(), 5)
                    decision = await asyncio.wait_for(asyncio.shield(waiting), 5)
                    self.assertEqual(decision["choice"], "once")
                    self.assertNotIn(ident, self.adapter._approval_state)
                    self.assertNotIn("card", click(self.adapter, button, who=actor))
                    self.assertFalse(queued)
                    self.assertEqual(gate.pending_gateway_approval_count(), 0)
            finally:
                for coro in queued:
                    coro.close()
                if not waiting.done():
                    gate.withdraw_gateway_approval(key, rid, "session_closed")
                    await asyncio.wait_for(waiting, 4)

    async def test_photo_text_order_preserves_sender_and_does_not_wait_for_download(self):
        from unittest.mock import AsyncMock

        adapter = self.adapter
        self.addAsyncCleanup(adapter.cancel_background_tasks)
        adapter._allow_all_dm = True
        adapter._text_batch_delay_seconds = 0.01
        # Slow enough to prove delivery is due to the correct flush, not timer expiry.
        adapter._media_batch_delay_seconds = 30
        adapter.get_chat_info = AsyncMock(return_value={"name": "DM", "type": "dm"})
        adapter._resolve_sender_profile = AsyncMock(
            side_effect=lambda sender_id, **_: {
                "user_id": sender_id.open_id, "user_name": "lab", "user_id_alt": None})
        received = []
        signal = asyncio.Event()

        async def handle(event):
            received.append((event.sender_id(), event.text or event.message_type.value))
            signal.set()

        async def wait_for_count(count):
            while len(received) < count:
                await asyncio.wait_for(signal.wait(), 3)
                signal.clear()

        def inbound(case, kind, content, sender="photo-owner"):
            ident = f"om_order_{sys.argv[2]}_{case}_{kind}"
            msg = SimpleNamespace(message_id=ident, chat_type="p2p", chat_id=CHAT,
                                  message_type=kind, content=json.dumps(content), mentions=[])
            return SimpleNamespace(event=SimpleNamespace(
                message=msg, sender=SimpleNamespace(sender_type="user",
                                                     sender_id=SimpleNamespace(open_id=sender))))

        async def flush_remaining():
            for key in list(adapter._pending_media_batches):
                task = adapter._pending_media_batch_tasks.pop(key, None)
                if task is not None:
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
                await adapter._flush_media_batch_now(key)

        adapter.handle_message = handle
        adapter._download_feishu_image = AsyncMock(return_value=("photo.jpg", "image/jpeg"))
        await adapter._handle_message_event_data(inbound("ready", "image", {"image_key": "img_ready"}))
        self.assertTrue(adapter._pending_media_batches)
        self.assertFalse(received)
        await adapter._handle_message_event_data(inbound("ready", "text", {"text": "explain"}))
        await wait_for_count(2)
        self.assertEqual(received, [("photo-owner", "photo"), ("photo-owner", "explain")])
        self.assertFalse(adapter._pending_media_batches)

        received.clear()
        await adapter._handle_message_event_data(inbound("other", "image", {"image_key": "img_other"}))
        await adapter._handle_message_event_data(inbound("other", "text", {"text": "hello"}, "other"))
        await wait_for_count(1)
        self.assertEqual(received, [("other", "hello")])
        self.assertTrue(adapter._pending_media_batches)
        await flush_remaining()
        self.assertEqual(received[-1], ("photo-owner", "photo"))

        for case, text in (("slow", "still there?"), ("command", "/stop")):
            with self.subTest(case=case):
                received.clear()
                started, release = asyncio.Event(), asyncio.Event()

                async def download(*, started=started, release=release, **_):
                    started.set()
                    await release.wait()
                    return "photo.jpg", "image/jpeg"

                adapter._download_feishu_image = download
                photo = asyncio.create_task(adapter._handle_message_event_data(
                    inbound(case, "image", {"image_key": "img_slow"})))
                try:
                    await asyncio.wait_for(started.wait(), 3)
                    await asyncio.wait_for(adapter._handle_message_event_data(
                        inbound(case, "text", {"text": text})), 3)
                    await wait_for_count(1)
                    self.assertEqual(received, [("photo-owner", text)])
                finally:
                    release.set()
                    await asyncio.wait_for(photo, 3)
                await flush_remaining()
                self.assertEqual(received[-1], ("photo-owner", "photo"))

    async def test_shared_topic_media_timer_and_text_interleave_once(self):
        from dataclasses import replace
        from unittest.mock import AsyncMock

        adapter = self.adapter
        adapter.config.extra.update(group_sessions_per_user=False, thread_sessions_per_user=False)
        adapter._group_rules[CHAT] = replace(
            adapter._group_rules["lab_group"], policy="allowlist", allowlist={"member-b", "member-c"})
        adapter._text_batch_delay_seconds = 0.01
        adapter._media_batch_delay_seconds = 30
        adapter.get_chat_info = AsyncMock(return_value={"name": "lab", "type": "group"})
        adapter._resolve_sender_profile = AsyncMock(
            side_effect=lambda sender_id, **_: {
                "user_id": sender_id.open_id, "user_name": "lab", "user_id_alt": None})
        adapter._download_feishu_image = AsyncMock(return_value=("photo.jpg", "image/jpeg"))
        self.addAsyncCleanup(adapter.cancel_background_tasks)
        received, keys = [], []
        signal, entered, release = asyncio.Event(), asyncio.Event(), asyncio.Event()

        async def handle(event):
            if event.message_id.endswith("race-image"):
                entered.set()
                await release.wait()
            received.append((event.source.thread_id, event.sender_id(), event.text or event.message_type.value))
            keys.append(adapter._event_session_key(event))
            signal.set()

        async def wait_count(count):
            while len(received) < count:
                await asyncio.wait_for(signal.wait(), 3)
                signal.clear()

        def inbound(case, kind, sender, content):
            msg = SimpleNamespace(message_id=f"om_topic_{sys.argv[2]}_{case}-{kind}", chat_type="group",
                                  chat_id=CHAT, thread_id=THREAD, message_type=kind,
                                  content=json.dumps(content), mentions=[])
            return SimpleNamespace(event=SimpleNamespace(
                message=msg, sender=SimpleNamespace(sender_type="user",
                                                     sender_id=SimpleNamespace(open_id=sender))))

        async def receive(*args):
            await asyncio.wait_for(adapter._handle_message_event_data(inbound(*args)), 3)

        adapter.handle_message = handle
        await receive("shared", "image", "member-b", {"image_key": "img_shared"})
        self.assertEqual(len(adapter._pending_media_batches), 1)
        await receive("shared", "text", "member-c", {"text": "other"})
        await wait_count(1)
        self.assertEqual(received, [(THREAD, "member-c", "other")])
        self.assertEqual(len(adapter._pending_media_batches), 1)
        await receive("shared-owner", "text", "member-b", {"text": "owner"})
        await wait_count(3)
        self.assertEqual(received, [
            (THREAD, "member-c", "other"), (THREAD, "member-b", "photo"), (THREAD, "member-b", "owner")])
        self.assertEqual(len(set(keys)), 1)
        self.assertFalse(adapter._pending_media_batches)

        # Let the actual debounce task take ownership and enter the real chat
        # guard before a subsequent text arrives. The text must not claim or
        # deliver that already-dispatched photo again.
        received.clear()
        keys.clear()
        adapter._media_batch_delay_seconds = 0
        await receive("race", "image", "member-b", {"image_key": "img_race"})
        await asyncio.wait_for(entered.wait(), 3)
        try:
            self.assertFalse(adapter._pending_media_batches)
            await receive("race", "text", "member-b", {"text": "after"})
            self.assertFalse(received)
        finally:
            release.set()
        await wait_count(2)
        self.assertEqual(received, [(THREAD, "member-b", "photo"), (THREAD, "member-b", "after")])
        self.assertEqual(len(set(keys)), 1)
        self.assertFalse(adapter._pending_media_batches)

    async def test_original_sender_and_topic(self):
        result = await self.adapter.send(CHAT, "normal", reply_to=ROOT, metadata=META)
        self.assertTrue(result.success, result.error)
        sent = self.im.messages[result.message_id]
        self.assertEqual((sent.kind, sent.anchor, sent.threaded), ("text", ROOT, True))
        self.assertEqual(json.loads(sent.content)["text"], "normal")
        self.assertEqual(len(self.im.messages), 1)

    async def test_official_inbound_dedup_through_base_delivery(self):
        received = []

        async def answer(event):
            received.append(event)
            return "reply from handler"

        self.adapter.set_message_handler(answer)
        self.addAsyncCleanup(self.adapter.cancel_background_tasks)
        sequence = ["baseline", "conflict", "enhanced", "restart", "rollback", "uninstalled"]
        stage = sequence.index(sys.argv[2])

        async def accept(phase):
            msg = SimpleNamespace(message_id="om_ingress_" + phase, chat_id=CHAT, chat_type="p2p",
                                  message_type="text", content=json.dumps({"text": "inbound"}), mentions=[])
            sender = SimpleNamespace(sender_type="user", sender_id=SimpleNamespace(open_id="ou_lab"))
            await self.adapter._handle_message_event_data(
                SimpleNamespace(event=SimpleNamespace(sender=sender, message=msg)))

        if stage:
            await accept(sequence[stage - 1])
            self.assertFalse(self.adapter._pending_text_batches)
        await accept(sequence[stage])
        await accept(sequence[stage])
        await self.im.wait_count(1)
        if self.adapter._background_tasks:
            await asyncio.wait_for(asyncio.gather(*self.adapter._background_tasks), 5)
        self.assertEqual(len(received), 1)
        event = received[0]
        self.assertEqual((event.text, event.sender_id()), ("inbound", "ou_lab"))
        self.assertEqual(len(self.im.messages), 1)
        sent = next(iter(self.im.messages.values()))
        self.assertEqual(sent.anchor, event.message_id)
        self.assertFalse(sent.threaded)
        if provider == "hfc-feishu":
            self.assertEqual(self.im.answers(), ["reply from handler"])
        else:
            self.assertEqual(json.loads(sent.content)["text"], "reply from handler")


class Enhanced(Native):
    async def test_queued_native_cron_v628(self):
        """Actual host queue/drain, not a manually installed CronExecution."""
        from cron import delivery_queue, scheduler
        from cron.execution_identity import current_cron_execution
        from uuid import uuid4

        chat = "oc_cron_dm"
        identity = uuid4().hex
        job = {"id": "cron-queue-628", "name": "Queue check", "execution_id": identity,
               "_run_session_id": "session-" + identity, "deliver": "origin",
               "origin": {"platform": "feishu", "chat_id": chat, "chat_type": "dm"},
               "wrap_response": False, "attach_to_session": False}
        report = "Queue report\n\n| Item | State |\n| --- | --- |\n| CPU | OK |"
        self.assertIsNone(current_cron_execution())
        self.assertEqual(delivery_queue.enqueue(identity, job, report)["status"], "pending")
        self.assertEqual(await asyncio.to_thread(scheduler.drain_delivery_queue,
                         {Platform("feishu"): self.adapter}, asyncio.get_running_loop()), 1)
        self.assertEqual(delivery_queue.get_status(identity)["status"], "delivered")
        self.assertEqual(len(self.im.messages), 1)
        msg = next(iter(self.im.messages.values()))
        self.assertIsNone(current_cron_execution())
        self.assertEqual(msg.kind, "interactive",
                         "real queue drain reverted to native text instead of HFC Cron card")

    async def test_queued_cron_uncertain_ack_no_plain_fallback(self):
        from cron import delivery_queue, scheduler
        from gateway.config import GatewayConfig
        from unittest.mock import patch
        from uuid import uuid4

        identity = uuid4().hex
        chat = "oc_queue_uncertain"
        report = "queued report with uncertain acknowledgement"
        job = {"id": "queue-uncertain", "name": "Queue uncertainty", "execution_id": identity,
               "_run_session_id": "session-" + identity, "deliver": "origin",
               "origin": {"platform": "feishu", "chat_id": chat, "chat_type": "dm"},
               "wrap_response": False, "attach_to_session": False}
        cron = importlib.import_module(type(self.adapter).__module__.rsplit(".", 1)[0] + ".cron_delivery")
        stock = importlib.import_module(registry.get("feishu").standalone_sender_fn.__module__)
        config = GatewayConfig(platforms={Platform("feishu"): self.adapter.config})
        actual_rows = cron.cron_queue_scope._rows
        calls = []
        fallback_calls = []
        fallback_scope = cron.cron_queue_scope.fallback_scope
        def saw_fallback(*args, **kwargs):
            fallback_calls.append(1)
            return fallback_scope(*args, **kwargs)
        def lost_queue(*args, **kwargs):
            calls.append(1)
            # First live send proves the claim; during the actual host
            # standalone fallback, SQLite is unavailable. The memory receipt
            # for that exact still-active fire must still prevent replay.
            if len(calls) > 1:
                raise sqlite3.OperationalError("synthetic queue unavailability")
            return actual_rows(*args, **kwargs)
        self.im.drop = 5
        with (patch("gateway.config.load_gateway_config", return_value=config),
              patch.object(stock, "FEISHU_DOMAIN", self.im.domain),
              patch.object(cron.cron_queue_scope, "_rows", lost_queue),
              patch.object(cron.cron_queue_scope, "fallback_scope", saw_fallback)):
            delivery_queue.enqueue(identity, job, report)
            self.assertEqual(await asyncio.to_thread(scheduler.drain_delivery_queue,
                             {Platform("feishu"): self.adapter}, asyncio.get_running_loop()), 1)
        self.assertTrue(fallback_calls, "host fallback must reach the queue receipt wrapper")
        self.assertTrue(calls, "the actual adapter proved the queue row before the card write")
        self.assertEqual(len(self.im.messages), 1)
        self.assertEqual(next(iter(self.im.messages.values())).kind, "interactive")
        self.assertEqual(len(self.im.by_uuid), 1)
        self.im.drop = 0
        # The active claim ended; an unrelated identical direct send is not
        # blocked or mistaken for the old report.
        result = await self.adapter.send(chat, report, metadata={
            "job_id": job["id"], "session_id": job["_run_session_id"], "notify": True})
        self.assertTrue(result.success)
        self.assertNotEqual(self.im.messages[result.message_id].kind, "interactive")
        self.assertEqual(len(self.im.messages), 2)

    async def test_queue_cron_actual_distinct_fires_and_policy_routes(self):
        from cron import delivery_queue, scheduler
        from unittest.mock import AsyncMock, patch
        from uuid import uuid4

        chat = "oc_cron_dm"
        report = "Daily summary\n\n| Item | Result |\n| --- | --- |\n| CPU | good |"
        def enqueue(*, target=chat, thread=None, failure=False, wrap=False, deliver="origin"):
            identity = uuid4().hex
            origin = {"platform": "feishu", "chat_id": target, "chat_type": "group" if thread else "dm"}
            if thread:
                origin["thread_id"] = thread
            job = {"id": "same-cron-job", "name": "Daily report", "execution_id": identity,
                   "_run_session_id": "session-" + identity, "deliver": deliver, "origin": origin,
                   "wrap_response": wrap, "attach_to_session": False}
            delivery_queue.enqueue(identity, job, report, for_failure=failure)
            return identity

        async def drain(count):
            self.assertEqual(await asyncio.to_thread(scheduler.drain_delivery_queue,
                             {Platform("feishu"): self.adapter}, asyncio.get_running_loop()), count)

        first, second = enqueue(), enqueue(wrap=True)
        await drain(2)
        self.assertEqual(len(self.im.messages), 2)
        self.assertEqual(len(self.im.by_uuid), 2)
        self.assertTrue(all(m.kind == "interactive" for m in self.im.messages.values()))
        self.assertIn("Daily report", list(self.im.messages.values())[-1].content)
        self.assertTrue(all(delivery_queue.get_status(i)["status"] == "delivered" for i in (first, second)))
        # All the following actual scheduler deliveries must retain stock.
        self.adapter._settings = {"cron": {"enabled": False}}
        enqueue()
        await drain(1)
        self.adapter._settings = {}
        with patch("cron.scheduler.load_config", return_value={"cron": {"delivery": {"notify": False}}}):
            enqueue()
            await drain(1)
        enqueue(failure=True)
        await drain(1)
        self.assertTrue(all(m.kind != "interactive" for m in list(self.im.messages.values())[2:]))
        # Explicit ID and exact existing topic route may use the native card;
        # host retains attachments/routing and HFC verifies the actual anchor.
        enqueue(deliver="feishu:" + chat)
        await drain(1)
        self.assertEqual(list(self.im.messages.values())[-1].kind, "interactive")
        with patch.object(self.adapter, "_thread_anchor_for", AsyncMock(return_value="om_cron_root")):
            enqueue(target="oc_cron_lab", thread="omt_cron_lab")
            await drain(1)
        last = list(self.im.messages.values())[-1]
        self.assertEqual((last.kind, last.anchor, last.threaded), ("interactive", "om_cron_root", True))

    async def test_native_final_cron_card_default_and_replay(self):
        from cron.execution_identity import enter_cron_execution, exit_cron_execution, current_cron_execution
        from unittest.mock import AsyncMock, patch
        from uuid import uuid4

        chat, thread, root = "oc_cron_lab", "omt_cron_lab", "om_cron_root"
        metadata = {"job_id": "cron-job", "session_id": "run-session", "notify": True, "thread_id": thread}
        entry = registry.get("feishu")
        report = "巡检报告\n\n| 项目 | 状态 |\n| --- | --- |\n| CPU | 正常 |\n| Disk | 正常 |"
        self.adapter._settings = {}
        topic = AsyncMock(return_value=root)
        prefix = uuid4().hex

        @contextmanager
        def fire(identity):
            token = enter_cron_execution({"id": "cron-job", "name": "Cron test", "deliver": "local"},
                                         prefix + identity, {"source": "direct"})
            self.adapter._owner_profile = current_cron_execution().profile
            try:
                yield
            finally:
                exit_cron_execution(token)

        with patch.object(self.adapter, "_thread_anchor_for", topic):
            with fire("cron-one"):
                result = await self.adapter.send(chat, report, metadata=metadata)
                self.assertTrue(result.success)
                self.assertEqual(len(self.im.messages), 1)
                first = self.im.messages[result.message_id]
                self.assertEqual((first.kind, first.anchor, first.threaded), ("interactive", root, True))
                self.assertIn("巡检报告", first.content)
                self.assertIn("| CPU | 正常 |", first.content)
                self.assertIn("| Disk | 正常 |", first.content)
                prior = await entry.standalone_sender_fn(self.adapter.config, chat, report, thread_id=thread)
                self.assertEqual(prior.get("message_id"), result.message_id)
                self.assertEqual(len(self.im.messages), 1)
            with fire("cron-two"):
                result = await self.adapter.send(chat, report, metadata=metadata)
                self.assertTrue(result.success)
                self.assertEqual(len(self.im.messages), 2)
                self.assertEqual(len(self.im.by_uuid), 2)
            # One write reaches Feishu, but the HTTP response is lost.
            with fire("cron-lost"):
                self.im.drop = 5
                result = await self.adapter.send(chat, "Lost receipt", metadata=metadata)
                self.assertFalse(result.success)
                self.assertTrue(result.raw_response["delivery_uncertain"])
                saved = await entry.standalone_sender_fn(self.adapter.config, chat, "Lost receipt", thread_id=thread)
                self.assertEqual(saved.get("delivery"), "uncertain")
                self.assertEqual(len(self.im.messages), 3)
                self.im.drop = 0
            with fire("cron-concurrent"):
                before = len(self.im.messages)
                results = await asyncio.gather(*(self.adapter.send(chat, report, metadata=metadata) for _ in range(2)))
                self.assertTrue(any(r.success for r in results))
                self.assertEqual(len(self.im.messages), before + 1)
            # Use the actual single-chunk limit, not an arbitrary short-report ceiling.
            with fire("cron-long-single"):
                before = len(self.im.messages)
                long_report = "Daily inspection\n" + "\n".join(
                    f"- Item {idx}: healthy service and normal storage" for idx in range(70))
                self.assertGreater(len(long_report), 2000)
                result = await self.adapter.send(chat, long_report, metadata=metadata)
                self.assertTrue(result.success)
                self.assertEqual(len(self.im.messages), before + 1)
                self.assertEqual(self.im.messages[result.message_id].kind, "interactive")
                self.assertIn("Item 69", self.im.messages[result.message_id].content)
            with fire("cron-split"):
                before = len(self.im.messages)
                too_long = "report " * 1500
                result = await self.adapter.send(chat, too_long.strip(), metadata=metadata)
                self.assertTrue(result.success)
                self.assertGreater(len(self.im.messages), before)
                self.assertTrue(all(m.kind != "interactive" for m in list(self.im.messages.values())[before:]))
            # Stock may choose a fallback carrier for an unverified route; HFC must not create a card.
            with fire("cron-wrong"):
                topic.return_value = "om_cron_wrong"
                result = await self.adapter.send(chat, "Foreign anchor", metadata=metadata)
                self.assertTrue(result.success)
                self.assertNotEqual(self.im.messages[result.message_id].kind, "interactive")
            with fire("cron-native"):
                topic.return_value = root
                self.adapter._settings = {"cron": {"enabled": False}}
                result = await self.adapter.send(chat, "Native text", metadata=metadata)
                self.assertTrue(result.success)
                self.assertNotEqual(self.im.messages[result.message_id].kind, "interactive")
            with fire("cron-quiet"):
                self.adapter._settings = {}
                result = await self.adapter.send(chat, "Quiet delivery",
                                                 metadata={**metadata, "notify": False})
                self.assertTrue(result.success)
                self.assertNotEqual(self.im.messages[result.message_id].kind, "interactive")

            with fire("cron-capacity"):
                cron = importlib.import_module(type(self.adapter).__module__.rsplit(".", 1)[0] + ".cron_delivery")
                with patch.object(cron.cron_receipts, "LIMIT", 0), patch.object(cron, "_CAPACITY_WARNED", False):
                    with self.assertLogs(cron._LOGGER, "WARNING") as logs:
                        result = await self.adapter.send(chat, "Capacity fallback", metadata=metadata)
                    self.assertIn("Cron receipt capacity reached", "\n".join(logs.output))
                    self.assertTrue(result.success)
                    self.assertNotEqual(self.im.messages[result.message_id].kind, "interactive")

    async def test_interrupted_preview_is_closed_only_for_its_sender(self):
        from gateway.platforms.event import ProcessingOutcome
        from weakref import ref
        event = event_for()
        self.adapter._inbound.set(ref(event))
        self.adapter._settings = {"card": {"streaming_mode": False}}
        with bound(event):
            frame = self.adapter.send_stream_frame
            route = dict(chat_id=CHAT, turn_id="stream", reply_to=ROOT)
            self.assertTrue(await frame("", **route))
            self.assertTrue(await frame("draft", **route))
            await self.im.wait_count(1)
            await self.adapter.on_processing_complete(event_for("member-b"), ProcessingOutcome.CANCELLED)
            self.assertEqual(self.im.answers(), ["draft"])
            await self.adapter.on_processing_complete(event, ProcessingOutcome.CANCELLED)
            await self.adapter.on_processing_complete(event, ProcessingOutcome.CANCELLED)
            self.assertFalse(await frame("late", **route))
        self.assertEqual(len(self.im.messages), 1)
        card = json.loads(next(iter(self.im.messages.values())).content)
        self.assertEqual(card["config"]["summary"]["content"], "已取消")
        self.assertNotIn("draft", str(card))
        self.assertEqual([k for k, _ in self.im.requests], ["send", "patch"])

    async def test_group_override_and_native_fallback(self):
        from weakref import ref
        event = event_for()
        self.adapter._inbound.set(ref(event))
        self.adapter._settings = {"bindings": {"default_delivery": {"group": "native"}}}
        with bound(event) as key:
            self.assertFalse(await self.adapter.send_stream_frame("", chat_id=CHAT, turn_id="s", reply_to=ROOT))
            result, _ = await self.adapter.send_final_ledgered(
                event, key, "native text", dict(META), reply_to=ROOT)
        self.assertTrue(result.success)
        self.assertEqual(len(self.im.messages), 1)
        self.assertEqual(next(iter(self.im.messages.values())).kind, "text")

    async def test_media_summary_counts_official_callbacks_once(self):
        from types import SimpleNamespace
        from weakref import ref
        event = event_for()
        self.adapter._inbound.set(ref(event))
        self.adapter._settings = {"card": {"attachment_summary": True}}
        path = Path("media-summary.txt").resolve()
        path.write_bytes(b"summary")
        extracted = SimpleNamespace(images=[], media_files=[(str(path), False)], local_files=[],
                                    staging_failed=False, force_document_attachments=True, pre_extract="")
        results = []
        with bound(event):
            await self.adapter._deliver_attachments(event, extracted, dict(META),
                    anything_sent=False, record_delivery=results.append)
        self.assertEqual([r.success for r in results], [True])
        self.assertEqual(self.im.uploads, [b"summary"])
        messages = [json.loads(m.content)["text"] for m in self.im.messages.values() if m.kind == "text"]
        self.assertEqual(messages, ["附件投递回执 · 确认 1 · 未确认 0"])

    async def test_one_animated_card_sdk_and_terminal_close(self):
        from weakref import ref
        event = event_for(incoming="om_animation")
        self.adapter._settings = {"card": {"streaming_mode": True}}
        self.adapter._inbound.set(ref(event))
        with bound(event):
            consumer, task = self.stream()
            consumer.on_delta("begin")
            await self.im.wait_count(1)
            await self.finish(consumer, task, " end")
        self.assertEqual(len(self.im.messages), 1)
        message = next(iter(self.im.messages.values()))
        self.assertEqual(json.loads(message.content), {"type": "card", "data": {"card_id": "test_entity"}})
        self.assertEqual([r[0] for r in self.im.entities], ["POST", "PATCH", "PUT"])
        self.assertEqual([r[2]["sequence"] for r in self.im.entities[1:]], [1, 2])
        self.assertIn("begin end", self.im.entities[-1][2]["card"]["data"])
        self.assertTrue(message.threaded)

    async def test_continuations_are_threaded_and_not_created_twice(self):
        event = event_for(incoming="om_pages")
        self.adapter._settings = {"card": {"over_limit": "segmented", "layout": "mist"}}
        text = "\n\n".join(f"## 标题{i}\n" + "杉树" * 500 for i in range(15))
        for _ in range(2):
            result, _ = await self.adapter.send_final_ledgered(
                event, build_session_key(event.source), text, dict(META), reply_to=ROOT)
            self.assertTrue(result.success)
        self.assertTrue(2 <= len(self.im.messages) <= 5)
        self.assertTrue(all(m.threaded and m.anchor == ROOT for m in self.im.messages.values()))
        self.assertEqual(sum(a.count("杉树") for a in self.im.answers()), 7500)

    async def test_layout_switch_replays_original_bytes_and_destination(self):
        from uuid import uuid4
        from gateway import delivery_ledger as ledger

        adapter = self.adapter
        module = importlib.import_module(type(adapter).__module__)
        facts = importlib.import_module(module.__package__ + ".facts")
        info = facts.Facts((facts.Step("read_file", "success", 34),), "demo", "custom", 5749, 245, 3015, 1000000)
        # Golden payloads rendered from the archived a7 ZIP, with and without tools.
        golden_a7 = {4: "9d55eb5578e4365f97471584a5a3c4466dc42c22eddd5c144acbeab7707c3ec6",
                     5: "7c712815175098d33129eb4359899fb723556802f8810366deafa6a3204fd27d"}
        old = [facts.Facts(steps, "route/demo", "custom", 5749, 245, 3015, 1000000) for steps in (info.tools, ())]
        # Rendered independently from the archived a8 ZIP. Same answer, different
        # inbound messages and layouts: the later PATCH must not change the first card.
        golden_a8 = {8: (False, "ce7fab77527e045fb0206accab6719dce481dabe51f57b301d13f0f39dde36c6"),
                     9: (True, "89325a02af116a7b59568c07223498aa8778f7b05a61bd36841232657b21a375")}
        a8 = [facts.Facts(steps, "route/deepseek-v4.1-flash", "custom", 5749, 245, 3015, 1000000)
              for steps in ((), info.tools)]
        expected_cards = {}
        for index, (seconds, details, edit) in enumerate(((0, None, False), (6, None, True),
                                                          (6, info, False), (0, info, True),
                                                          (6, old[0], False), (0, old[1], True),
                                                          (6, info, True), (0, None, False),
                                                          (0, a8[0], False), (6, a8[1], True))):
            event = event_for(incoming=f"om_layout_{index}")
            key = build_session_key(event.source)
            text = "**layout replay a8**" if index in golden_a8 else f"**layout replay {index}**"
            oid = ledger.compute_obligation_id(key, event.message_id, text)
            profile = adapter._delivery_profile()
            ledger.record_obligation(obligation_id=oid, session_key=key, platform="feishu", chat_id=CHAT,
                                     thread_id=THREAD, adapter_profile=profile, content=text)
            ledger.mark_attempting(oid)
            owner = module.Owner(adapter._app_id, profile, CHAT, THREAD, "member-a", key, event.message_id, ROOT)
            if index in golden_a7:
                body = module.render(text, seconds=seconds, info=details, single_line=True, _replay_a7=True)
                self.assertEqual(module.digest(body).hex(), golden_a7[index])
            elif index in golden_a8:
                mist, expected = golden_a8[index]
                body = module.render(text, seconds=seconds, info=details, single_line=True, mist=mist, _replay_a8=True)
                self.assertEqual(module.digest(body).hex(), expected)
                self.assertNotEqual(body, module.render(text, seconds=seconds, info=details, single_line=True, mist=mist))
            elif index >= 6:
                body = module.render(text, seconds=seconds, info=details, single_line=True, mist=not adapter._mist)
            else:
                body = module.render(text, seconds=seconds, info=details, single_line=not adapter._single_line)
            nonce = str(uuid4())
            initial = await adapter.wire.write(owner, body, "", nonce)
            self.assertEqual(initial.state, "confirmed")
            expected_cards[initial.message_id] = body
            target = initial.message_id if edit else ""
            write = module.Write(owner, target, nonce, module.digest(body), seconds, details)
            self.assertTrue(module.remember(module.get_process_hermes_home(), oid, profile, write))
            # An initial attempt (attempts=0) is not a recovery claim. Let
            # Hermes authorize the retry, without editing its SQLite records.
            ledger.mark_failed(oid, "send_path_degraded")
            [claim] = ledger.sweep_failed_for_runtime("feishu", profile=profile)
            self.assertEqual((claim["obligation_id"], claim["attempts"]), (oid, 1))
            original = claim["marker"] + claim["content"]
            before = len(self.im.requests)
            self.assertIsNone(await adapter._reconcile(CHAT, original, {"thread_id": "wrong"}))
            self.assertIsNone(await adapter._reconcile("wrong", original, {"thread_id": THREAD}))
            self.assertEqual(len(self.im.requests), before)
            result = await adapter._reconcile(CHAT, original, {"thread_id": THREAD})
            self.assertTrue(result.success)
            self.assertEqual(result.message_id, initial.message_id)
            self.assertEqual(self.im.requests[before:], [("patch", target) if edit else ("send", nonce)])
            self.assertEqual({k: m.content for k, m in self.im.messages.items()}, expected_cards)
            self.assertEqual(len(self.im.messages), index + 1)
            ledger.mark_delivered(oid)
            self.assertIsNone(await adapter._reconcile(CHAT, original, {"thread_id": THREAD}))
            self.assertEqual(len(self.im.requests), before + 1)

    def stream(self):
        cfg = StreamConsumerConfig(chat_type="group", cursor="", edit_interval=0.01, buffer_threshold=1)
        consumer = GatewayStreamConsumer(self.adapter, CHAT, cfg, metadata=dict(META), initial_reply_to_id=ROOT)
        task = asyncio.create_task(consumer.run())
        self.addCleanup(task.cancel)
        return consumer, task

    async def finish(self, consumer, task, answer):
        consumer.on_delta(answer)
        consumer.finish()
        await asyncio.wait_for(task, 6)
        self.assertTrue(consumer.final_response_sent)

    async def test_body_and_attachment_track_separate_outcomes(self):
        path = Path("gateway-document.txt").resolve()
        path.write_bytes(b"file contents")
        event = event_for(incoming="om_file")
        results = []
        result, _ = await self.adapter.send_final_ledgered(
            event, build_session_key(event.source), "message body", dict(META), reply_to=ROOT)
        self.assertTrue(result.success)
        for refused in (False, True):
            self.im.reject_upload = refused
            await self.adapter._deliver_media_attachments(
                event, [(str(path), False)], [], force_document_attachments=True, human_delay=0,
                metadata=dict(META), record_delivery=results.append)
        self.assertEqual([r.success for r in results], [True, False])
        self.assertEqual(self.im.uploads, [b"file contents"] * 2)
        self.assertEqual(self.im.answers(), ["message body"])
        self.assertEqual(sum(m.kind == "file" for m in self.im.messages.values()), 1)
        self.assertTrue(all(m.threaded for m in self.im.messages.values()))

    async def test_normal_stream_real_sdk(self):
        with bound(event_for()):
            c, task = self.stream()
            c.on_delta("alpha")
            await self.im.wait_count(1)
            await self.finish(c, task, " beta")
        self.assertEqual(self.im.answers(), ["alpha beta"])
        self.assertEqual([k for k, _ in self.im.requests], ["send", "patch"])

    async def test_parallel_same_topic_different_senders_reversed(self):
        a, b = event_for(), event_for("member-b", "om_lab_b")
        self.assertEqual(build_session_key(a.source), build_session_key(b.source))
        with bound(a):
            ca, ta = self.stream()
            ca.on_delta("first")
            await self.im.wait_count(1)
        with bound(b):
            cb, tb = self.stream()
            cb.on_delta("second")
            await self.im.wait_count(2)
        await self.finish(cb, tb, "-B")
        await self.finish(ca, ta, "-A")
        self.assertEqual(self.im.answers(), ["first-A", "second-B"])
        self.assertTrue(all(m.anchor == ROOT and m.threaded for m in self.im.messages.values()))

    async def test_official_topic_admission_and_next_question(self):
        received = []

        async def answer(event):
            received.append(event)
            return "answer " + event.text

        self.adapter.set_message_handler(answer)
        self.addAsyncCleanup(self.adapter.cancel_background_tasks)
        for index, who in enumerate(["outsider", "member-a", "member-b", "member-a"]):
            msg = SimpleNamespace(message_id=f"om_topic_{index}", chat_id="lab_group", chat_type="group",
                                  message_type="text", content=json.dumps({"text": str(index)}), mentions=[],
                                  thread_id=THREAD, root_id=ROOT, parent_id=ROOT)
            sender = SimpleNamespace(sender_type="user", sender_id=SimpleNamespace(open_id=who))
            await self.adapter._handle_message_event_data(
                SimpleNamespace(event=SimpleNamespace(sender=sender, message=msg)))
            if not index:
                self.assertFalse(self.adapter._pending_text_batches)
                continue
            await self.im.wait_count(index)
            await asyncio.wait_for(asyncio.gather(*self.adapter._background_tasks), 5)
        self.assertEqual([e.sender_id() for e in received], ["member-a", "member-b", "member-a"])
        self.assertEqual([e.reply_to_message_id for e in received], [ROOT, ROOT, None])
        self.assertEqual(self.im.answers(), ["answer 1", "answer 2", "answer 3"])
        self.assertEqual([m.anchor for m in self.im.messages.values()], [ROOT, ROOT, "om_topic_3"])
        self.assertTrue(all(m.threaded for m in self.im.messages.values()))

    async def test_cannot_bind_without_task_identity(self):
        os.environ["HERMES_SESSION_MESSAGE_ID"] = "om_lab_a"
        try:
            self.assertFalse(await self.adapter.send_stream_frame("", chat_id=CHAT, turn_id="x", reply_to=ROOT))
        finally:
            del os.environ["HERMES_SESSION_MESSAGE_ID"]
        self.assertFalse(self.im.requests)

    async def test_second_close_and_native_reentry(self):
        with bound(event_for()):
            frame = self.adapter.send_stream_frame
            route = dict(chat_id=CHAT, turn_id="stream", reply_to=ROOT)
            self.assertTrue(await frame("", **route))
            self.assertTrue(await frame("answer", finalize=True, **route))
            self.assertTrue(await frame("answer", finalize=True, **route))
            self.assertFalse(await frame("late", **route))
            with_result = await self.adapter.send(CHAT, "answer", ROOT, {**META, "notify": True})
            self.assertTrue(with_result.success)
        self.assertEqual(self.im.answers(), ["answer"])
        self.assertEqual(len(self.im.requests), 1)

    async def test_ack_lost_after_create(self):
        self.im.drop = 1
        with bound(event_for()):
            await self.finish(*self.stream(), "committed before disconnect")
        self.assertEqual(len(self.im.messages), 1)
        self.assertEqual(self.im.answers(), ["committed before disconnect"])
        self.assertEqual(len(self.im.requests), 2)
        self.assertEqual(self.im.requests[0], self.im.requests[1])

    async def test_disconnect_before_first_write(self):
        self.im.drop_before = 1
        with bound(event_for()):
            await self.finish(*self.stream(), "not committed at first")
        self.assertEqual(self.im.answers(), ["not committed at first"])
        self.assertEqual(len(self.im.requests), 2)
        self.assertEqual(self.im.requests[0], self.im.requests[1])

    async def test_ack_lost_after_patch(self):
        self.im.drop_edits = 1
        with bound(event_for()):
            c, task = self.stream()
            c.on_delta("draft")
            await self.im.wait_count(1)
            await self.finish(c, task, " and rest")
        self.assertEqual(len(self.im.messages), 1)
        self.assertEqual(self.im.answers(), ["draft and rest"])
        self.assertEqual([k for k, _ in self.im.requests], ["send", "patch", "patch"])

    async def test_lost_preview_receipt_must_not_create_native_copy(self):
        self.im.drop = 1
        with bound(event_for()):
            c, task = self.stream()
            c.on_delta("preview")
            await self.im.wait_count(1)
            await self.finish(c, task, " plus tail")
        self.assertEqual(len(self.im.messages), 1)
        self.assertEqual(self.im.answers(), ["preview plus tail"])

    async def test_no_ack_at_all_reports_uncertainty(self):
        self.im.drop = 9
        with bound(event_for()):
            c, task = self.stream()
            c.on_delta("unconfirmed")
            c.finish()
            await asyncio.wait_for(task, 6)
            self.assertTrue(c.delivery_uncertain)
        self.assertEqual(len(self.im.messages), 1)
        self.assertEqual(len({nonce for kind, nonce in self.im.requests if kind == "send"}), 1)
        self.assertLessEqual(len(self.im.requests), 4)

    async def test_replay_does_not_swallow_independent_notice(self):
        with bound(event_for()):
            await self.finish(*self.stream(), "same")
            result = await self.adapter.send(CHAT, "same", ROOT, META)
            self.assertTrue(result.success)
        self.assertEqual(len(self.im.messages), 2)
        self.assertEqual(self.im.answers(), ["same"])

    async def test_notification_from_another_task_is_not_a_stream_replay(self):
        with bound(event_for()):
            await self.finish(*self.stream(), "same")
            result = await self.adapter.send(CHAT, "same", ROOT, {**META, "notify": True})
            self.assertTrue(result.success)
        self.assertEqual(len(self.im.messages), 2)
        self.assertEqual(self.im.answers(), ["same"])

    async def test_ledger_after_stream_uses_existing_receipt(self):
        event = event_for(incoming="om_after_stream")
        with bound(event):
            await self.finish(*self.stream(), "same")
        result, _ = await self.adapter.send_final_ledgered(
            event, build_session_key(event.source), "same", dict(META), reply_to=ROOT)
        self.assertTrue(result.success)
        self.assertEqual(len(self.im.requests), 1)
        self.assertEqual(self.im.answers(), ["same"])

    async def test_inbound_alias_reenters_the_original_ledger_receipt(self):
        event = event_for(incoming="om_ledger_alias")
        with bound(event):
            await self.finish(*self.stream(), "same topic")
        for anchor in (event.message_id, None, ROOT):
            result, _ = await self.adapter.send_final_ledgered(
                event, build_session_key(event.source), "same topic", {"thread_id": THREAD}, reply_to=anchor)
            self.assertTrue(result.success, result.error)
        self.assertEqual(len(self.im.messages), 1)
        self.assertEqual(len(self.im.requests), 1)

    async def test_rejected_card_native_receipt_is_also_idempotent(self):
        event = event_for(incoming="om_rejected")
        self.im.reject_next = True
        receipts = []
        for _ in range(2):
            result, _ = await self.adapter.send_final_ledgered(
                event, build_session_key(event.source), "native once", dict(META), reply_to=ROOT)
            self.assertTrue(result.success, result.error)
            receipts.append(result.message_id)
        self.assertEqual(receipts[0], receipts[1])
        self.assertEqual(len(self.im.messages), 1)
        self.assertEqual(len(self.im.requests), 2)

    async def test_foreign_sender_and_profile_cannot_close_other_card(self):
        route = dict(chat_id=CHAT, turn_id="stream", reply_to=ROOT)
        with bound(event_for()):
            self.assertTrue(await self.adapter.send_stream_frame("", **route))
            self.assertTrue(await self.adapter.send_stream_frame("a", **route))
        another = event_for("member-b", "om_lab_b")
        with bound(another):
            self.assertFalse(await self.adapter.send_stream_frame("wrong", finalize=True, **route))
        other_profile = event_for()
        other_profile.source.profile = "foreign"
        with bound(other_profile):
            self.assertFalse(await self.adapter.send_stream_frame("wrong", finalize=True, **route))
        with bound(event_for()):
            second_bot = self.make_adapter("lab-other")
            self.assertFalse(await second_bot.send_stream_frame("wrong", finalize=True, **route))
            self.assertTrue(await self.adapter.send_stream_frame("right", finalize=True, **route))
        self.assertEqual(self.im.answers(), ["right"])

    async def test_two_equal_replies_from_different_messages_are_distinct(self):
        for msg in ("om_first", "om_second"):
            with bound(event_for(incoming=msg)):
                await self.finish(*self.stream(), "identical")
        self.assertEqual(self.im.answers(), ["identical", "identical"])
        self.assertEqual(len(self.im.by_uuid), 2)

    async def test_empty_final_closes_seed_without_waking_a_late_frame(self):
        with bound(event_for()):
            frame = self.adapter.send_stream_frame
            kw = dict(chat_id=CHAT, turn_id="empty", reply_to=ROOT)
            self.assertTrue(await frame("", **kw))
            self.assertTrue(await frame("", finalize=True, **kw))
            self.assertFalse(await frame("late", **kw))
        self.assertFalse(self.im.requests)

    async def test_known_rejection_retains_full_native_reply(self):
        self.im.reject_next = True
        with bound(event_for()):
            await self.finish(*self.stream(), "fallback")
        self.assertEqual(len(self.im.messages), 1)
        msg = next(iter(self.im.messages.values()))
        self.assertEqual((msg.kind, msg.anchor, json.loads(msg.content)["text"]), ("text", ROOT, "fallback"))

    async def prompt(self, kind):
        consumer, task = self.stream()
        consumer.on_delta("before")
        await self.im.wait_count(1)
        ack = consumer.close_for_approval_prompt(reason=kind, reopen=kind == "Clarify")
        self.assertTrue(await asyncio.wait_for(ack[0], 5))
        return consumer, task

    async def approval(self, choice, channel="direct", actor="member-a"):
        from gateway.config import GatewayConfig, StreamingConfig
        from gateway.display_config import resolve_display_setting
        from gateway.run import GatewayRunner
        from gateway.run_turn_runner import TurnRunner, run_turn_stream_consumer
        from gateway.session import SessionContext
        from gateway.turn_context import TurnContext

        event = event_for(actor)
        source = event.source
        key = build_session_key(source)
        runner = GatewayRunner(GatewayConfig(
            sessions_dir=Path(os.environ["HERMES_HOME"]) / "sessions",
            streaming=StreamingConfig(enabled=True, cursor="", buffer_threshold=1, edit_interval=0.01)))
        self.addCleanup(runner.close_all_session_db_handles)
        runner.adapters[source.platform] = self.adapter
        context = SessionContext(source=source, connected_platforms=[source.platform], home_channels={},
                                 actor_user_id=event.user_id, turn_event=event, session_key=key, session_id="lab")
        tokens = runner._set_session_env(context)
        try:
            loop = asyncio.get_running_loop()
            anchor = runner._reply_anchor_for_event(event)
            self.assertEqual(anchor, ROOT)
            _, _, metadata = runner._run_agent_progress_threading(source, anchor, False)
            ctx = TurnContext(source=source, session_key=key, session_id="lab", _status_chat_id=CHAT,
                              _status_thread_metadata=metadata, event_message_id=anchor,
                              inbound_message_id=event.message_id, _status_adapter_pinned=self.adapter,
                              resolve_display_setting=resolve_display_setting, user_config={}, _loop_for_step=loop)
            turn = TurnRunner(runner, ctx)
            consumer, delta, _, _ = turn._setup_stream_consumer("feishu")
            self.assertIsNotNone(consumer)
            self.assertIsNotNone(delta)
            task = asyncio.create_task(run_turn_stream_consumer(ctx.stream_consumer_holder, "lab"))
            self.addCleanup(task.cancel)
            delta("before")
            await self.im.wait_count(1)
            published = loop.create_future()

            def notify(data):
                turn._approval_notify_sync(data)
                loop.call_soon_threadsafe(published.set_result, data["request_id"])

            # The original sync-to-async approval path, no tool execution.
            waiting = asyncio.create_task(asyncio.to_thread(
                gateway_wait._await_gateway_decision, key, notify,
                {"command": "lab display only", "description": "offline", "pattern_key": "example",
                 "allow_permanent": False, "allow_session": False}))
            rid = await asyncio.wait_for(published, 12)
            try:
                btn = self.im.button("hermes_action", choice)
                issued = self.im.messages[btn[0]].content
                self.assertIn("Hermes Agent · 等待审批", issued)
                self.assertIn("完整命令", issued)
                self.assertIn("lab display only", issued)
                self.assertNotIn("hfc_action", issued)
                self.assertEqual({b["value"]["hermes_action"] for b in buttons(json.loads(issued))},
                                 {"approve_once", "deny"})
                # A globally admitted member still cannot answer a prompt in a restricted group.
                from dataclasses import replace
                denied = "member-c"
                self.adapter._group_rules[CHAT] = replace(
                    self.adapter._group_rules["lab_group"], policy="allowlist", allowlist={actor})
                self.adapter._allowed_group_users.update({actor, denied})
                self.assertNotIn(denied, self.adapter._admins)
                self.assertIn(denied, self.adapter._allowed_group_users)
                self.assertFalse(self.adapter._allow_group_message(SimpleNamespace(open_id=denied), CHAT))
                if actor != "member-a":
                    self.assertNotIn(actor, self.adapter._admins)
                    self.assertTrue(self.adapter._allow_group_message(SimpleNamespace(open_id=actor), CHAT))
                ident = btn[1]["approval_id"]
                pending = self.adapter._approval_state[ident]
                self.assertEqual(pending["request_id"], rid)
                # Both the synchronous SDK callback and the actual asynchronous
                # resolver must reject a group-denied actor without consuming the real handle.
                self.assertNotIn("card", click(self.adapter, btn, who=denied))
                await asyncio.sleep(0)
                self.assertFalse(waiting.done())
                self.assertIs(self.adapter._approval_state[ident], pending)
                await self.adapter._resolve_approval(
                    approval_id=ident, choice="once" if choice == "approve_once" else "deny",
                    user_name=denied, open_id=denied, chat_id=CHAT, actor_id=denied)
                self.assertIs(self.adapter._approval_state[ident], pending)
                self.assertEqual(pending["request_id"], rid)
                self.assertEqual([e["request_id"] for e in gate.list_gateway_approval_authority(key)], [rid])
                self.assertFalse(waiting.done())
                self.assertEqual(gate.pending_gateway_approval_count(), 1)
                click(self.adapter, btn, who="not-admitted")
                click(self.adapter, btn, who=actor, chat="other")
                spoof = ("om_another_card", btn[1])
                self.assertNotIn("card", click(self.adapter, spoof, who=actor))
                hidden = (btn[0], {**btn[1], "hermes_action": "approve_always"})
                self.assertNotIn("card", click(self.adapter, hidden, who=actor))
                self.assertFalse(waiting.done())
                if channel == "direct":
                    response = click(self.adapter, btn, who=actor)
                else:
                    from transports import deliver_action
                    response = await deliver_action(self.adapter, btn, CHAT, actor, channel)
                self.assertIn("card", response)
                self.assertIn("选择已记录", str(response["card"]))
                self.assertNotIn("hermes_action", str(response["card"]))
                # The first resolver has been scheduled but cannot have run on
                # this loop yet. A competing click cannot present a second result.
                other = "approve_once" if choice == "deny" else "deny"
                self.assertNotIn("card", click(self.adapter, self.im.button("hermes_action", other), who=actor))
                decision = await asyncio.wait_for(asyncio.shield(waiting), 5)
                self.assertNotIn("card", click(self.adapter, btn, who=actor))
            finally:
                if not waiting.done():
                    gate.withdraw_gateway_approval(key, rid, "session_closed")
                    await asyncio.wait_for(waiting, 4)
            self.assertEqual(decision["choice"], "once" if choice == "approve_once" else "deny")
            self.assertEqual(gate.pending_gateway_approval_count(), 0)
            delta("after " + decision["choice"])
            consumer.finish()
            await asyncio.wait_for(task, 6)
            self.assertTrue(consumer.final_response_sent)
        finally:
            runner._clear_session_env(tokens)
        self.assertEqual(self.im.answers(), ["before", "after " + decision["choice"]])
        self.assertEqual(len(self.im.messages), 3)

    async def test_approval_then_buffered_answer(self):
        await self.approval("approve_once", actor="member-b")

    async def test_signed_http_approval_and_continuation(self):
        await self.approval("approve_once", "webhook")

    async def test_websocket_denial_and_continuation(self):
        await self.approval("deny", "websocket")

    async def test_preprompt_fallback_keeps_uuid_and_topic(self):
        await self.prelude(1, True)

    async def test_preprompt_missing_all_receipts(self):
        await self.prelude(9, False)

    async def prelude(self, drops, delivered):
        self.im.drop = drops
        with bound(event_for()):
            consumer, task = self.stream()
            await asyncio.sleep(0)
            ack, _ = consumer.close_for_approval_prompt(placeholder="prelude")
            self.assertEqual(await asyncio.wait_for(ack, 5), delivered)
            consumer.finish()
            await asyncio.wait_for(task, 5)
        self.assertEqual(len(self.im.messages), 1)
        self.assertEqual(self.im.answers(), ["prelude"])
        self.assertTrue(all(m.anchor == ROOT and m.threaded for m in self.im.messages.values()))

    async def test_concurrent_long_approval_and_deny_only_keep_original_requests(self):
        key = build_session_key(event_for().source)
        waiting = []
        commands = ["visible-" + "x" * 3300 + "-end", "unsafe-fence-" + "y" * 3400 + "`" * 3]
        loop = asyncio.get_running_loop()
        try:
            for command in commands:
                ready = loop.create_future()

                def notify(data, future=ready):
                    loop.call_soon_threadsafe(future.set_result, data["request_id"])

                task = asyncio.create_task(asyncio.to_thread(
                    gateway_wait._await_gateway_decision, key, notify,
                    {"command": command, "description": "lab display only", "pattern_key": "lab",
                     "allow_session": False, "allow_permanent": False}))
                rid = await asyncio.wait_for(ready, 5)
                waiting.append((rid, task))
                result = await self.adapter.send_exec_approval(
                    CHAT, command, key, metadata=META, request_id=rid, allow_permanent=False, allow_session=False)
                self.assertTrue(result.success)
            self.assertNotEqual(waiting[0][0], waiting[1][0])
            self.assertEqual(gate.pending_gateway_approval_count(), 2)
            full, long_card, deny_only = list(self.im.messages.values())
            self.assertIn(commands[0], full.content)
            self.assertIn("approve_once", long_card.content)
            self.assertNotIn("approve_once", deny_only.content)
            mid = list(self.im.messages)[-1]
            values = [button["value"] for button in buttons(json.loads(deny_only.content))]
            self.assertEqual([v["hermes_action"] for v in values], ["deny"])
            denied = (mid, values[0])
            self.assertNotIn("card", click(self.adapter, (mid, {**values[0], "hermes_action": "approve_once"})))
            self.assertIn("card", click(self.adapter, denied))
            self.assertEqual((await asyncio.wait_for(asyncio.shield(waiting[1][1]), 4))["choice"], "deny")
            self.assertNotIn("card", click(self.adapter, denied))
            self.assertFalse(waiting[0][1].done())
            self.assertIn("card", click(self.adapter, self.im.button("hermes_action", "approve_once")))
            self.assertEqual((await asyncio.wait_for(asyncio.shield(waiting[0][1]), 4))["choice"], "once")
            self.assertEqual(gate.pending_gateway_approval_count(), 0)
        finally:
            for rid, task in waiting:
                if not task.done():
                    gate.withdraw_gateway_approval(key, rid, "session_closed")
                    await asyncio.wait_for(task, 4)

    async def test_form_resolves_only_through_original_gateway(self):
        self.adapter._settings = {"card": {"forms": True}}
        with bound(event_for()) as key:
            ident = "form-multi"
            choices = ["red", "blue"]
            clarify_gateway.register(ident, key, "colour", choices, multi_select=True)
            sent = await self.adapter.send_clarify(CHAT, "colour", choices, ident, key, META)
            self.assertTrue(sent.success)
            def pick(body, action):
                return next((sent.message_id, b["value"]) for b in buttons(body["card"]["data"])
                            if b["value"].get("hermes_clarify_action") == action)
            form = dict(hfc_multi=["1"], hfc_other="silver")
            submit = self.im.button("hermes_clarify_action", "submit")
            self.assertNotIn("card", click(self.adapter, submit, chat="foreign", form_value=form))
            paused = click(self.adapter, self.im.button("hermes_clarify_action", "pause"))
            renewed = click(self.adapter, pick(paused, "resume"))
            self.assertNotIn("card", click(self.adapter, submit, form_value=form))
            self.assertTrue(clarify_gateway.has_pending(key))
            current = pick(renewed, "submit")
            self.assertIn("card", click(self.adapter, current, form_value=form))
            self.assertNotIn("card", click(self.adapter, current, form_value=form))
            result = await asyncio.to_thread(clarify_gateway.wait_for_response, ident, 2)
            self.assertEqual(json.loads(result), ["blue", "silver"])
            self.assertFalse(clarify_gateway.has_pending(key))

    async def test_clarify_typed_other_and_multi_select(self):
        with bound(event_for()) as key:
            choices = ["red", "blue", "green"]
            for ident, multi, text in (("custom", False, "silver"), ("several", True, "1 3")):
                entry = clarify_gateway.register(ident, key, "colour", choices, multi_select=multi)
                sent = await self.adapter.send_clarify(CHAT, "colour", choices, ident, key, META)
                self.assertTrue(sent.success)
                if not multi:
                    other = self.im.button("hermes_clarify_action", "other")
                    self.assertIn("card", click(self.adapter, other))
                self.assertTrue(entry.awaiting_text)
                self.assertEqual(clarify_gateway.attempt_text_response(ident, text), "resolved")
                value = await asyncio.to_thread(clarify_gateway.wait_for_response, ident, 2)
                self.assertEqual(json.loads(value) if multi else value, ["red", "green"] if multi else "silver")
                self.assertEqual(clarify_gateway.attempt_text_response(ident, text), "no_pending")
                self.assertFalse(clarify_gateway.has_pending(key))

    async def test_expired_approval_is_not_shown_as_accepted(self):
        with bound(event_for()) as key:
            result = await self.adapter.send_exec_approval(
                CHAT, "lab display only", key, metadata=META, request_id="no-longer-active",
                allow_permanent=False, allow_session=False)
            self.assertTrue(result.success)
            btn = self.im.button("hermes_action", "approve_once")
            self.assertNotIn("card", click(self.adapter, btn))
            self.assertEqual(gate.pending_gateway_approval_count(), 0)

    async def test_denial_then_buffered_explanation(self):
        await self.approval("deny")

    async def test_clarify_reopens_stream(self):
        with bound(event_for()) as key:
            ident = "clarify-lab"
            choices = ["red", "blue"]
            clarify_gateway.register(ident, key, "colour", choices)
            consumer, task = await self.prompt("Clarify")
            preface = next(iter(self.im.messages.values())).content
            self.assertNotIn("已完成", preface)
            self.assertIn("状态更新", preface)
            result = await self.adapter.send_clarify(CHAT, "colour", choices, ident, key, META)
            self.assertTrue(result.success)
            btn = self.im.button("hermes_clarify_action", "1")
            self.assertNotIn("card", click(self.adapter, ("om_other", btn[1])))
            self.assertIn("card", click(self.adapter, btn))
            answer = await asyncio.to_thread(clarify_gateway.wait_for_response, ident, 2)
            self.assertEqual(answer, "blue")
            self.assertNotIn("card", click(self.adapter, btn))
            await self.finish(consumer, task, "after " + answer)
        self.assertEqual(self.im.answers(), ["before", "after blue"])
        self.assertEqual(len(self.im.messages), 3)

    async def test_optional_host_argument_forwarded_once(self):
        from unittest.mock import patch
        base = type(self.adapter).__mro__[1]
        original = base.send_final_ledgered
        calls = []

        async def extended(adapter, *args, trace_id=None, **kwargs):
            calls.append(trace_id)
            return await original(adapter, *args, **kwargs)

        event = event_for(incoming="om_extra_option")
        with patch.object(base, "send_final_ledgered", extended):
            result, _ = await self.adapter.send_final_ledgered(
                event, build_session_key(event.source), "extra option", dict(META),
                reply_to=ROOT, trace_id="test")
        self.assertTrue(result.success)
        self.assertEqual(calls, ["test"])
        self.assertEqual(self.im.answers(), ["extra option"])

    async def test_final_in_joined_task_uses_original_card(self):
        from unittest.mock import patch
        event = event_for(incoming="om_joined_send")
        original = self.adapter._send_with_retry

        async def joined(*args, **kwargs):
            return await asyncio.create_task(original(*args, **kwargs))

        with patch.object(self.adapter, "_send_with_retry", joined):
            for _ in range(2):
                result, _ = await self.adapter.send_final_ledgered(
                    event, build_session_key(event.source), "joined", dict(META), reply_to=ROOT)
                self.assertTrue(result.success)
        self.assertEqual([m.kind for m in self.im.messages.values()], ["interactive"])
        self.assertEqual(self.im.answers(), ["joined"])

    async def test_rebound_ledger_after_book_loss_never_creates_again(self):
        event = event_for(incoming="om_rebound_final")
        for _ in range(2):
            result, _ = await self.adapter.send_final_ledgered(
                event, build_session_key(event.source), "rebound", dict(META), reply_to=ROOT)
            self.assertTrue(result.success)
            self.adapter.book.slots.clear()
        self.assertEqual(len(self.im.requests), 1)
        self.assertEqual(self.im.answers(), ["rebound"])

    async def test_ambiguous_live_retry_uses_original_uuid_after_eviction(self):
        event = event_for(incoming="om_rebound_pending")
        key = build_session_key(event.source)
        self.im.drop = 2
        first, _ = await self.adapter.send_final_ledgered(
            event, key, "unacknowledged", dict(META), reply_to=ROOT)
        self.assertFalse(first.success)
        self.adapter.book.slots.clear()
        retry, _ = await self.adapter.send_final_ledgered(
            event, key, "unacknowledged", dict(META), reply_to=ROOT)
        self.assertTrue(retry.success)
        self.assertEqual(self.im.answers(), ["unacknowledged"])
        self.assertEqual(len(self.im.requests), 3)
        self.assertEqual(self.im.requests[0], self.im.requests[-1])

    async def test_late_joined_send_cannot_repeat_a_closed_delivery(self):
        from unittest.mock import patch
        event = event_for(incoming="om_late_copy")
        original = self.adapter._send_with_retry
        release = asyncio.Event()
        children = []

        async def delayed(*args, **kwargs):
            await release.wait()
            return await original(*args, **kwargs)

        async def joined(*args, **kwargs):
            children.append(asyncio.create_task(delayed(*args, **kwargs)))
            return await original(*args, **kwargs)

        with patch.object(self.adapter, "_send_with_retry", joined):
            result, _ = await self.adapter.send_final_ledgered(
                event, build_session_key(event.source), "done", dict(META), reply_to=ROOT)
        release.set()
        self.assertTrue(result.success)
        late = await asyncio.wait_for(children[0], 3)
        self.assertFalse(late.success)
        self.assertEqual(len(self.im.requests), 1)

    async def test_missing_seed_with_exact_inbound_uses_stream(self):
        from weakref import ref
        event = event_for(incoming="om_missing_seed")
        route = dict(chat_id=CHAT, reply_to=ROOT, turn_id="no-seed")
        with bound(event):
            self.assertFalse(await self.adapter.send_stream_frame("unbound", **route))
            self.adapter._inbound.set(ref(event))
            self.assertTrue(await self.adapter.send_stream_frame("draft", **route))
            self.assertTrue(await self.adapter.send_stream_frame("answer", finalize=True, **route))
        self.assertEqual(self.im.answers(), ["answer"])

    async def test_ledger_receipt_after_context_clear(self):
        event = event_for()
        key = build_session_key(event.source)
        for _ in range(2):
            receipt, adapter = await self.adapter.send_final_ledgered(
                event, key, "non-streaming result", dict(META), reply_to=ROOT)
            self.assertTrue(receipt.success, receipt.error)
            self.assertIs(adapter, self.adapter)
            self.assertIsNone(self.adapter._ledger_owner.get())
        self.assertEqual(len(self.im.messages), 1)
        self.assertEqual(self.im.answers(), ["non-streaming result"])
        from gateway.delivery_ledger import compute_obligation_id
        obligation = compute_obligation_id(key, event.message_id, "non-streaming result")
        connection = sqlite3.connect((Path(os.environ["HERMES_HOME"]) / "state.db").as_uri() + "?mode=ro", uri=True)
        try:
            row = connection.execute(
                "SELECT state, platform, thread_id FROM delivery_obligations WHERE obligation_id=?", (obligation,)
            ).fetchone()
            self.assertEqual(row, ("delivered", "feishu", THREAD))
        finally:
            connection.close()

    async def test_ledger_lost_first_receipt(self):
        event = event_for(incoming="om_ledger_lost")
        self.im.drop = 1
        result, _ = await self.adapter.send_final_ledgered(
            event, build_session_key(event.source), "ledger retry", dict(META), reply_to=ROOT)
        self.assertTrue(result.success)
        self.assertEqual(self.im.answers(), ["ledger retry"])
        self.assertEqual(len(self.im.requests), 2)
        self.assertEqual(self.im.requests[0], self.im.requests[1])

    async def test_merged_turn_has_no_owner(self):
        event = event_for(incoming="om_merged")
        event.user_id = ""
        result, _ = await self.adapter.send_final_ledgered(
            event, build_session_key(event.source), "ambiguous", dict(META), reply_to=ROOT)
        self.assertTrue(result.success)
        self.assertEqual(self.im.messages[result.message_id].kind, "text")
        self.assertFalse(self.adapter.book.slots)


class Restart(Native):
    async def test_boot_does_not_reclaim_delivered_reply(self):
        from gateway.delivery_ledger import sweep_recoverable
        self.assertEqual(sweep_recoverable(deliverable_platforms={"feishu"}), [])
        self.assertFalse(self.adapter.book.slots)
        self.assertFalse(self.im.requests)

    async def test_no_old_approval_or_turn_after_restart(self):
        stale = ("om_old", {"hermes_action": "approve_once", "approval_id": 1})
        self.assertNotIn("card", click(self.adapter, stale))
        self.assertFalse(self.adapter._approval_state)
        self.assertEqual(gate.pending_gateway_approval_count(), 0)
        with bound(event_for()):
            self.assertFalse(await self.adapter.send_stream_frame(
                "old", finalize=True, chat_id=CHAT, reply_to=ROOT, turn_id="old"))
        self.assertFalse(self.im.requests)


if len(sys.argv) > 3 and sys.argv[3] in ("gateway-test", "control-test", "nostream-test", "activity-test", "approval-activity",
                                        "wire-test", "stream-crash", "stream-before", "stream-patch"):
    import gateway_trial
    asyncio.run(gateway_trial.run())
    sys.exit(0)

if len(sys.argv) > 3 and sys.argv[3] == "competitor":
    async def conflict_case():
        from unittest.mock import patch
        test = Native()
        test.im = SimpleNamespace(domain=sys.argv[4])
        other = test.make_adapter("lab-app")
        mod = importlib.import_module(other._prepare_client.__module__)
        try:
            with patch.object(mod, "FEISHU_DOMAIN", test.im.domain):
                if await other.connect():
                    await other.disconnect()
                    raise AssertionError("second receiver acquired live lock")
            assert other.fatal_error_code == "feishu_app_lock"
            print("refused")
        finally:
            test.doCleanups()

    asyncio.run(conflict_case())
    sys.exit(0)

if len(sys.argv) > 3 and sys.argv[3].startswith("crash-"):
    import crash

    async def crash_case():
        if sys.argv[3] == "crash-test":
            await crash.run()
            return
        test = Native()
        test.im = SimpleNamespace(domain=sys.argv[4])
        try:
            await crash.child(test.make_adapter("lab-app"), event_for, bound, META,
                              sys.argv[3].removeprefix("crash-"))
        finally:
            test.doCleanups()

    asyncio.run(crash_case())
    sys.exit(0)


cases = {"enhanced": Enhanced, "restart": Restart}.get(sys.argv[2], Native)
suite = unittest.defaultTestLoader.loadTestsFromTestCase(cases)
if len(sys.argv) == 4 and sys.argv[3].startswith("test_"):
    suite = unittest.TestSuite([cases(sys.argv[3])])
checks = [test.id().split(".")[-1] for test in suite]
result = unittest.TextTestRunner(verbosity=2).run(suite)
key_digest = hashlib.sha256(build_session_key(event_for().source).encode()).hexdigest()
passed = result.wasSuccessful() and not result.skipped
print(json.dumps({"mode": sys.argv[2], "provider": provider, "tests": result.testsRun,
                  "tools": 5, "hooks": hooks, "v5_hooks": v5_hooks, "session_digest": key_digest,
                  "python": sys.version.split()[0], "lark_oapi": version("lark-oapi"), "ok": passed,
                  "checks": checks, "stock_close_retried": Native.stock_close_retried}))
sys.exit(0 if passed else 1)
